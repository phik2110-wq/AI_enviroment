import { NextResponse } from 'next/server';
import { requireRole, hashPassword } from '@/lib/auth';
import { select, update, remove, storageDelete, logAction } from '@/lib/db';
import { processReportAI } from '@/lib/reports';
import { aiConfigured } from '@/lib/ai';
import { actorOf, deleteReport, addTeamPoints, notifyTelegram } from '@/lib/manage';
import { ROLE_ORDER, ROLE_LABELS, reportCode } from '@/lib/util';

export const maxDuration = 60;
const out = (ok, message, extra = {}) => NextResponse.json({ ok, message, ...extra }, { status: ok ? 200 : 400 });
const COMMON = new Set(['123456', '1234567', '12345678', '123456789', '111111', '000000', 'password', 'matkhau', 'qwerty', 'abc123', '654321', '112233', '123123']);

// action -> vai trò tối thiểu
const MIN = {
  claim: 'cleaner', not_waste: 'cleaner',
  review_ok: 'staff', review_no: 'staff', delete: 'staff', spam_approve: 'staff', spam_delete_all: 'staff', reanalyze: 'staff', verify_ok: 'staff', verify_no: 'staff',
  fb_done: 'admin', fb_delete: 'admin', set_role: 'admin', reset_password: 'admin', set_active: 'admin', retry: 'admin', agree: 'admin', reset_db: 'admin',
};

export async function POST(req) {
  const b = await req.json().catch(() => ({}));
  const min = MIN[b.action];
  if (!min) return out(false, 'Thao tác không hợp lệ.');
  const { user, error } = await requireRole(min);
  if (error) return NextResponse.json({ ok: false, message: error.message }, { status: error.status });
  const actor = actorOf(user);
  const id = b.id;

  try {
    switch (b.action) {
      case 'claim': {
        const team = String(b.team || '').trim();
        if (!team) return out(false, 'Nhập tên đội trước.');
        const rows = await update('reports', { id, status: 'Đã duyệt' }, { assigned_team: team, status: 'Đang dọn', claimed_at: new Date().toISOString() });
        if (!rows.length) return out(false, 'Nhiệm vụ này đã có đội khác nhận.');
        await logAction(actor, 'nhận nhiệm vụ', id, team);
        return out(true, 'Đã nhận nhiệm vụ.');
      }
      case 'not_waste':
        await update('reports', { id }, { status: 'Spam/Từ chối', ai_feedback: 'sai' });
        await logAction(actor, 'loại báo cáo (không phải rác)', id);
        return out(true, 'Đã loại báo cáo.');
      case 'review_ok':
        await update('reports', { id }, { status: 'Đã duyệt', ai_feedback: 'dung' }); await logAction(actor, 'duyệt (cần xem lại)', id); return out(true, 'Đã duyệt.');
      case 'review_no':
        await update('reports', { id }, { status: 'Spam/Từ chối', ai_feedback: 'sai' }); await logAction(actor, 'từ chối (cần xem lại)', id); return out(true, 'Đã từ chối.');
      case 'spam_approve':
        await update('reports', { id }, { status: 'Đã duyệt', ai_feedback: 'sai' }); await logAction(actor, 'duyệt lại từ spam', id); return out(true, 'Đã duyệt lại.');
      case 'delete':
        await deleteReport(id); await logAction(actor, 'xóa báo cáo', id); return out(true, 'Đã xóa báo cáo.');
      case 'spam_delete_all': {
        const rows = await select('reports', { select: 'id', status: 'eq.Spam/Từ chối', limit: '1000' });
        for (const r of rows) await deleteReport(r.id);
        await logAction(actor, 'xóa toàn bộ spam', '', `${rows.length} báo cáo`);
        return out(true, 'Đã xóa toàn bộ Spam.');
      }
      case 'reanalyze': {
        const rows = await select('reports', { select: 'id', status: `eq.${b.from || 'Spam/Từ chối'}`, order: 'created_at.asc', limit: '5' });
        await Promise.all(rows.map((r) => processReportAI(r.id)));
        return out(true, `Đã chạy AI cho ${rows.length} báo cáo.`);
      }
      case 'verify_ok': {
        const [row] = await select('reports', { select: 'id,code,assigned_team', id: `eq.${id}`, limit: '1' });
        await update('reports', { id }, { status: 'Đã dọn', cleanup_check: 'nhan_vien_dat' });
        await addTeamPoints(row?.assigned_team, 10);
        await logAction(actor, 'xác minh dọn: đạt', id);
        await notifyTelegram(`✅ Đã dọn xong #${row?.code || reportCode(id)} bởi ${row?.assigned_team || 'đội dọn dẹp'} (nhân viên xác minh).`);
        return out(true, 'Đã xác nhận dọn xong.');
      }
      case 'verify_no': {
        const [row] = await select('reports', { select: 'cleanup_image_path', id: `eq.${id}`, limit: '1' });
        if (row?.cleanup_image_path) { try { await storageDelete(row.cleanup_image_path); } catch {} }
        const reason = String(b.reason || '').trim();
        await update('reports', { id }, { status: 'Đang dọn', cleanup_image_path: null, cleanup_image_hash: null, cleanup_check: 'tu_choi', cleanup_review_note: reason || 'Chưa sạch hoặc ảnh không rõ' });
        await logAction(actor, 'xác minh dọn: trả về', id, reason);
        return out(true, 'Đã trả về đội dọn dẹp.');
      }
      case 'retry': {
        const rows = id ? [{ id }] : await select('reports', { select: 'id', status: `eq.${b.from || 'Lỗi AI'}`, order: 'created_at.asc', limit: '5' });
        const res = await Promise.all(rows.map((r) => processReportAI(r.id)));
        return out(true, res.some((s) => s === 'Lỗi AI') ? 'Một số báo cáo vẫn lỗi, xem chi tiết sau khi tải lại.' : `Đã phân tích ${rows.length} báo cáo.`);
      }
      case 'agree': {
        if (!aiConfigured()) return out(false, 'Thiếu CLOUDFLARE_ACCOUNT_ID hoặc CLOUDFLARE_AUTH_TOKEN.');
        const res = await fetch(`https://api.cloudflare.com/client/v4/accounts/${process.env.CLOUDFLARE_ACCOUNT_ID}/ai/run/@cf/meta/llama-3.2-11b-vision-instruct`, {
          method: 'POST', headers: { Authorization: `Bearer ${process.env.CLOUDFLARE_AUTH_TOKEN || process.env.CLOUDFLARE_API_TOKEN}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt: 'agree' }),
        });
        const d = await res.json().catch(() => ({}));
        return res.ok && d.success ? out(true, 'Đã gửi xác nhận model thành công.') : out(false, JSON.stringify(d).slice(0, 400));
      }
      case 'fb_done':
        await update('feedbacks', { id }, { status: 'Đã xử lý' }); await logAction(actor, 'đã xử lý phản ánh', id); return out(true, 'Đã đánh dấu đã xử lý.');
      case 'fb_delete': {
        const [row] = await select('feedbacks', { select: 'image_path', id: `eq.${id}`, limit: '1' });
        if (row?.image_path) { try { await storageDelete(row.image_path); } catch {} }
        await remove('feedbacks', { id }); await logAction(actor, 'xóa phản ánh', id); return out(true, 'Đã xóa phản ánh.');
      }
      case 'set_role': {
        const uname = String(b.username || '').trim().toLowerCase();
        if (ROLE_ORDER[b.role] === undefined) return out(false, 'Vai trò không hợp lệ.');
        const [row] = await select('app_users', { select: 'id,username,role', username: `eq.${uname}`, limit: '1' });
        if (!row) return out(false, 'Không tìm thấy tài khoản.');
        if (row.role === 'admin' && b.role !== 'admin') {
          const admins = await select('app_users', { select: 'id', role: 'eq.admin' });
          if (admins.length <= 1) return out(false, 'Không thể hạ quyền quản trị viên cuối cùng.');
        }
        await update('app_users', { id: row.id }, { role: b.role });
        await logAction(actor, 'đổi vai trò', row.username, b.role);
        return out(true, `Đã đặt vai trò ${ROLE_LABELS[b.role]} cho ${row.username}.`);
      }
      case 'reset_password': {
        const uname = String(b.username || '').trim().toLowerCase(), pw = String(b.password || '');
        if (pw.length < 6 || pw.length > 64) return out(false, 'Mật khẩu cần từ 6 đến 64 ký tự.');
        if (COMMON.has(pw.toLowerCase()) || pw.toLowerCase() === uname) return out(false, 'Mật khẩu quá dễ đoán.');
        const [row] = await select('app_users', { select: 'id,username', username: `eq.${uname}`, limit: '1' });
        if (!row) return out(false, 'Không tìm thấy tài khoản.');
        await update('app_users', { id: row.id }, { pw_hash: hashPassword(pw) });
        try { await remove('login_sessions', { user_id: row.id }); } catch {}
        await logAction(actor, 'đặt lại mật khẩu', row.username);
        return out(true, `Đã đặt lại mật khẩu cho ${row.username}.`);
      }
      case 'set_active': {
        const uname = String(b.username || '').trim().toLowerCase();
        const [row] = await select('app_users', { select: 'id,username', username: `eq.${uname}`, limit: '1' });
        if (!row) return out(false, 'Không tìm thấy tài khoản.');
        if (row.id === user.id && !b.active) return out(false, 'Bạn không thể tự khóa tài khoản của mình.');
        await update('app_users', { id: row.id }, { is_active: !!b.active });
        if (!b.active) { try { await remove('login_sessions', { user_id: row.id }); } catch {} }
        await logAction(actor, b.active ? 'mở khóa tài khoản' : 'khóa tài khoản', row.username);
        return out(true, b.active ? `Đã mở khóa ${row.username}.` : `Đã khóa ${row.username}.`);
      }
      case 'reset_db': {
        if (b.confirm !== 'RESET') return out(false, 'Gõ đúng chữ RESET để xác nhận.');
        const rows = await select('reports', { select: 'id,image_path,cleanup_image_path', limit: '10000' });
        for (const r of rows) for (const p of [r.image_path, r.cleanup_image_path]) if (p) { try { await storageDelete(p); } catch {} }
        for (const r of rows) await remove('reports', { id: r.id });
        for (const t of ['user_points', 'team_points']) { try { for (const r of await select(t, { select: 'name' })) await remove(t, { name: r.name }); } catch {} }
        await logAction(actor, 'RESET database', '', `${rows.length} báo cáo`);
        return out(true, 'Đã reset database và Storage.');
      }
    }
  } catch (e) { return out(false, `Lỗi: ${e.message}`); }
  return out(false, 'Thao tác không hợp lệ.');
}
