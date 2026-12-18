import { NextResponse } from 'next/server';
import crypto from 'node:crypto';
import { currentUser } from '@/lib/auth';
import { update, logAction } from '@/lib/db';
import { countRecent, hit, clientIp } from '@/lib/guard';

export async function POST(req) {
  const user = await currentUser();
  if (!user) return NextResponse.json({ ok: false, message: 'Chưa đăng nhập.' }, { status: 401 });
  const { code = '' } = await req.json().catch(() => ({}));
  const expected = (process.env.ADMIN_PIN || '').trim();
  const bad = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });
  if (expected.length < 8) return bad('Chưa đặt ADMIN_PIN (tối thiểu 8 ký tự) trong biến môi trường Vercel.');
  const ip = clientIp(req);
  if ((await countRecent('web_claim_fail', ip, 600)) >= 5) return bad('🔒 Nhập sai quá nhiều lần. Thử lại sau ít phút.', 429);
  const a = Buffer.from(code), b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) { await hit('web_claim_fail', ip); return bad('Mã không đúng.'); }
  await update('app_users', { id: user.id }, { role: 'admin' });
  await logAction(`${user.display_name} (@${user.username})`, 'kích hoạt quản trị', user.username);
  return NextResponse.json({ ok: true, message: 'Đã kích hoạt quyền quản trị.' });
}
