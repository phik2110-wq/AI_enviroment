import { NextResponse } from 'next/server';
import { select, update } from '@/lib/db';
import { verifyPassword, dummyVerify, createSession } from '@/lib/auth';
import { countRecent, hit, clientIp } from '@/lib/guard';

const err = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });

export async function POST(req) {
  const { username = '', password = '' } = await req.json().catch(() => ({}));
  const key = username.trim().toLowerCase();
  if (!key || !password) return err('Vui lòng nhập tên đăng nhập và mật khẩu.');
  const ip = clientIp(req);
  const [byClient, byUser] = await Promise.all([countRecent('web_login_fail', `${ip}|${key}`, 300), countRecent('web_login_fail', key, 600)]);
  if (byClient >= 5 || byUser >= 20) return err('🔒 Đăng nhập sai quá nhiều lần. Thử lại sau vài phút.', 429);
  try {
    const [row] = await select('app_users', { select: '*', username: `eq.${key}`, limit: '1' });
    const ok = row ? verifyPassword(password, row.pw_hash) : (dummyVerify(password), false);
    if (!row || !ok) {
      await Promise.all([hit('web_login_fail', `${ip}|${key}`), hit('web_login_fail', key)]);
      return err('Sai tên đăng nhập hoặc mật khẩu.', 401);
    }
    if (row.is_active === false) return err('Tài khoản này đã bị khóa. Vui lòng liên hệ quản trị viên.', 403);
    try { await update('app_users', { id: row.id }, { last_login_at: new Date().toISOString() }); } catch {}
    await createSession(row.id);
    return NextResponse.json({ ok: true });
  } catch (e) { return err(`Không đăng nhập được: ${e.message}`, 500); }
}
