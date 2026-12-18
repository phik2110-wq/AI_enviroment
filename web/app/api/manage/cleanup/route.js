import { NextResponse } from 'next/server';
import crypto from 'node:crypto';
import { requireRole } from '@/lib/auth';
import { select, update, storageUpload, storageDelete, logAction } from '@/lib/db';
import { prepareImage, imageDhash } from '@/lib/ai';
import { verifyCleanup, decideCleanup, actorOf, addTeamPoints, notifyTelegram } from '@/lib/manage';
import { hashDistance, reportCode } from '@/lib/util';

export const maxDuration = 60;
const bad = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });

export async function POST(req) {
  const { user, error } = await requireRole('cleaner');
  if (error) return bad(error.message, error.status);
  const form = await req.formData();
  const id = String(form.get('id') || ''), note = String(form.get('note') || '').trim(), file = form.get('image');
  if (!id || !file || typeof file === 'string') return bad('Cần tải ảnh sau khi dọn.');
  try {
    const [row] = await select('reports', { select: '*', id: `eq.${id}`, limit: '1' });
    if (!row || row.status !== 'Đang dọn') return bad('Nhiệm vụ này không còn ở trạng thái đang dọn.', 409);
    const prepared = await prepareImage(Buffer.from(await file.arrayBuffer()));
    const ahash = await imageDhash(prepared);
    if (row.image_hash && hashDistance(ahash, row.image_hash) <= 3) return bad('Ảnh sau dọn giống hệt ảnh trước khi dọn. Hãy chụp lại khu vực sau khi đã dọn xong.');
    const dups = await select('reports', { select: 'id,code,cleanup_image_hash', cleanup_image_hash: 'not.is.null', limit: '500' });
    const dup = dups.find((r) => { try { return r.id !== id && hashDistance(ahash, r.cleanup_image_hash) <= 4; } catch { return false; } });
    if (dup) return bad(`Ảnh này đã được dùng cho nhiệm vụ #${dup.code || ''} trước đó. Hãy chụp ảnh mới.`);

    const ai = await verifyCleanup(prepared, row);
    const [status, check, reasons] = decideCleanup(ai, []);
    const path = `cleanup/${id}_${crypto.randomUUID().replace(/-/g, '')}.jpg`;
    await storageUpload(path, prepared);
    const upd = await update('reports', { id }, {
      status, cleanup_image_path: path, cleanup_note: note, cleaned_at: new Date().toISOString(), cleanup_image_hash: ahash,
      cleanup_ai_json: JSON.stringify({ ai, flags: [], reasons, privacy: '' }), cleanup_check: check, cleanup_review_note: null,
    });
    if (!upd.length) { try { await storageDelete(path); } catch {} return bad('Không cập nhật được trạng thái báo cáo.', 500); }
    const code = row.code || reportCode(id), team = row.assigned_team || user.display_name;
    if (status === 'Đã dọn') {
      await addTeamPoints(team, 10);
      await logAction(actorOf(user), 'hoàn thành dọn (AI xác nhận)', id, team);
      await notifyTelegram(`✅ Đã dọn xong #${code} bởi ${team} (AI xác nhận).`);
      return NextResponse.json({ ok: true, kind: 'success', message: `Đã hoàn thành báo cáo #${code}. AI xác nhận khu vực đã sạch.` });
    }
    await logAction(actorOf(user), 'gửi dọn dẹp chờ xác minh', id, reasons.join('; '));
    await notifyTelegram(`🧐 Cần xác minh dọn #${code} (${team}): ${reasons.join('; ')}`);
    return NextResponse.json({ ok: true, kind: 'info', message: `Đã gửi báo cáo #${code}. Nhân viên sẽ xác minh trước khi tính hoàn thành. Lý do: ${reasons.join('; ')}` });
  } catch (e) { return bad(`Lỗi: ${e.message}`, 500); }
}
