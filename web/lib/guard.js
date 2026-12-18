import { select, insert } from './db';
// Giới hạn tần suất / khóa tạm bằng bảng audit_logs (Vercel serverless không giữ bộ nhớ giữa các lần gọi).
export async function countRecent(action, target, seconds) {
  const since = new Date(Date.now() - seconds * 1000).toISOString();
  try {
    const rows = await select('audit_logs', { select: 'id', action: `eq.${action}`, target: `eq.${target}`, created_at: `gt.${since}`, limit: '100' });
    return rows.length;
  } catch { return 0; }
}
export async function hit(action, target) {
  try { await insert('audit_logs', { actor: 'web', action, target: String(target), detail: '' }); } catch {}
}
export const clientIp = (req) => (req.headers.get('x-forwarded-for') || '').split(',')[0].trim() || 'unknown';
