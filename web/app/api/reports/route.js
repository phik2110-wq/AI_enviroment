import { NextResponse, after } from 'next/server';
import crypto from 'node:crypto';
import { currentUser } from '@/lib/auth';
import { select, insert, storageUpload, storageDelete } from '@/lib/db';
import { prepareImage, imageDhash } from '@/lib/ai';
import { processReportAI } from '@/lib/reports';
import { countRecent, hit } from '@/lib/guard';
import { reportCode, inServiceArea, lookGibberish, hashDistance, haversineM } from '@/lib/util';

export const maxDuration = 60;
const bad = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });

// Danh sách báo cáo công khai cho bản đồ & xếp hạng (không trả thông tin cá nhân nhạy cảm)
export async function GET() {
  const rows = await select('reports', { select: 'id,code,status,latitude,longitude,location,waste_category,urgency,waste_volume,created_at', order: 'created_at.desc', limit: '1000' });
  return NextResponse.json({ reports: rows });
}

export async function POST(req) {
  const user = await currentUser();
  if (!user) return bad('Bạn cần đăng nhập để gửi báo cáo.', 401);
  const form = await req.formData();
  const file = form.get('image');
  const description = String(form.get('description') || '').trim();
  const location = String(form.get('location') || '').trim();
  const lat = parseFloat(form.get('latitude')), lng = parseFloat(form.get('longitude'));

  const missing = [];
  if (!file || typeof file === 'string') missing.push('Ảnh hiện trường');
  if (description.length < 10 || lookGibberish(description, 8)) missing.push('Mô tả rõ ràng (ít nhất 10 ký tự)');
  if (Number.isNaN(lat) || Number.isNaN(lng)) missing.push('Vị trí trên bản đồ');
  if (lookGibberish(location, 5)) missing.push('Địa chỉ / ghi chú vị trí');
  if (missing.length) return bad('Còn thiếu: ' + missing.join('; '));
  if (!inServiceArea(lat, lng)) return bad('📍 Vị trí nằm ngoài khu vực Biên Hòa / Đồng Nai.');
  if ((await countRecent('web_report', user.username, 3600)) >= 5) return bad('⏳ Bạn đã gửi tối đa 5 báo cáo/giờ. Hãy thử lại sau.', 429);

  try {
    const prepared = await prepareImage(Buffer.from(await file.arrayBuffer()));
    const hash = await imageDhash(prepared);

    const dupRows = await select('reports', { select: 'id,code,image_hash', image_hash: 'not.is.null', order: 'created_at.desc', limit: '500' });
    const dup = dupRows.find((r) => { try { return hashDistance(hash, r.image_hash) <= 4; } catch { return false; } });
    if (dup) return bad(`♻️ Ảnh này đã được gửi trước đó (báo cáo #${dup.code || reportCode(dup.id)}).`, 409);

    const open = await select('reports', { select: 'id,code,latitude,longitude', status: 'in.(Đang xử lý,Đã duyệt,Đang dọn,Cần xem lại)', limit: '500' });
    const near = open.find((r) => { const a = parseFloat(r.latitude), b = parseFloat(r.longitude); return !Number.isNaN(a) && !Number.isNaN(b) && haversineM(lat, lng, a, b) <= 30; });
    if (near) return bad(`📌 Đã có báo cáo chưa xử lý xong trong vòng 30 m (#${near.code || reportCode(near.id)}). Xem tiến độ ở mục Tra cứu.`, 409);

    const id = crypto.randomUUID();
    const imagePath = `reports/${crypto.randomUUID()}.jpg`;
    await storageUpload(imagePath, prepared);
    try {
      await insert('reports', {
        id, code: reportCode(id), reporter_name: user.display_name, user_id: user.id, reporter_username: user.username,
        image_path: imagePath, description, location, latitude: lat, longitude: lng, status: 'Đang xử lý',
        image_hash: hash, created_at: new Date().toISOString(),
      });
    } catch (e) {
      try { await storageDelete(imagePath); } catch {}
      throw e;
    }
    await hit('web_report', user.username);
    after(() => processReportAI(id, prepared)); // AI chạy sau khi đã trả lời cho người dùng
    return NextResponse.json({ ok: true, code: reportCode(id) });
  } catch (e) { return bad(`❌ Không thể lưu báo cáo: ${e.message}`, 500); }
}
