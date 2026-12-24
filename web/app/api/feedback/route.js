import { NextResponse } from 'next/server';
import crypto from 'node:crypto';
import { currentUser } from '@/lib/auth';
import { insert, storageUpload, storageDelete } from '@/lib/db';
import { prepareImage } from '@/lib/ai';
import { countRecent, hit } from '@/lib/guard';

const CATS = ['🐞 Báo lỗi trang web', '💡 Góp ý cải thiện', '📢 Phản ánh khác'];
const bad = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });

export async function POST(req) {
  const user = await currentUser();
  if (!user) return bad('Bạn cần đăng nhập.', 401);
  const f = await req.formData();
  const name = String(f.get('name') || '').trim().slice(0, 80), message = String(f.get('message') || '').trim().slice(0, 1500);
  const contact = String(f.get('contact') || '').trim().slice(0, 120), page = String(f.get('page') || '').trim().slice(0, 80);
  const category = CATS.includes(f.get('category')) ? f.get('category') : CATS[2];
  const file = f.get('image');
  const missing = [];
  if (!name) missing.push('Tên của bạn');
  if (message.length < 10) missing.push('Nội dung (ít nhất 10 ký tự)');
  if (missing.length) return bad('⚠️ Vui lòng điền đủ thông tin. Còn thiếu: ' + missing.join('; '));
  if ((await countRecent('web_feedback', user.username, 30)) >= 1) return bad('Bạn vừa gửi phản ánh. Vui lòng chờ khoảng 30 giây rồi gửi tiếp.', 429);

  let imagePath = null;
  try {
    if (file && typeof file !== 'string' && file.size) {
      imagePath = `feedback/${crypto.randomUUID().replace(/-/g, '')}.jpg`;
      await storageUpload(imagePath, await prepareImage(Buffer.from(await file.arrayBuffer())));
    }
    try {
      await insert('feedbacks', { id: crypto.randomUUID(), created_at: new Date().toISOString(), sender_name: name, contact, category, page_name: page === 'Không rõ / toàn trang' ? '' : page, message, image_path: imagePath, status: 'Mới' });
    } catch (e) { if (imagePath) { try { await storageDelete(imagePath); } catch {} } throw e; }
    await hit('web_feedback', user.username);
    return NextResponse.json({ ok: true });
  } catch (e) {
    const t = String(e.message || e);
    if (/feedbacks/.test(t) && /404|PGRST|does not exist/.test(t)) return bad('Chưa có bảng `feedbacks` trên Supabase. Quản trị viên hãy chạy file feedbacks_schema.sql trong SQL Editor rồi thử lại.', 500);
    return bad(`❌ Chưa gửi được phản ánh: ${t.slice(0, 200)}`, 500);
  }
}
