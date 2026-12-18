import { NextResponse } from 'next/server';
import crypto from 'node:crypto';
import { select, insert, logAction } from '@/lib/db';
import { hashPassword, createSession } from '@/lib/auth';
import { countRecent, hit, clientIp } from '@/lib/guard';

const COMMON = new Set(['123456', '1234567', '12345678', '123456789', '111111', '000000', 'password', 'matkhau', 'qwerty', 'abc123', '654321', '112233', '123123']);
const err = (m, s = 400) => NextResponse.json({ ok: false, message: m }, { status: s });

export async function POST(req) {
  const { username = '', password = '', confirm = '' } = await req.json().catch(() => ({}));
  const u = username.trim();
  if (!/^[A-Za-z0-9_.]{3,20}$/.test(u)) return err('Tên đăng nhập gồm 3 đến 20 ký tự: chữ không dấu, số, dấu _ hoặc dấu chấm.');
  if (password.length < 6) return err('Mật khẩu cần ít nhất 6 ký tự.');
  if (password.length > 64) return err('Mật khẩu tối đa 64 ký tự.');
  if (COMMON.has(password.toLowerCase()) || password.toLowerCase() === u.toLowerCase()) return err('Mật khẩu quá dễ đoán, hãy chọn mật khẩu khác.');
  if (password !== confirm) return err('Mật khẩu nhập lại không khớp.');

  const ip = clientIp(req);
  if ((await countRecent('web_register', ip, 3600)) >= 3) return err('Bạn đã tạo quá nhiều tài khoản. Thử lại sau ít phút.', 429);
  try {
    const key = u.toLowerCase();
    const exists = await select('app_users', { select: 'id', username: `eq.${key}`, limit: '1' });
    if (exists.length) return err('Tên đăng nhập này đã có người dùng, hãy chọn tên khác.');
    const id = crypto.randomUUID();
    await insert('app_users', { id, username: key, display_name: u, pw_hash: hashPassword(password), created_at: new Date().toISOString() });
    await hit('web_register', ip);
    await createSession(id);
    await logAction(`${u} (@${key})`, 'đăng ký tài khoản', key);
    return NextResponse.json({ ok: true });
  } catch (e) {
    return err(/23505|duplicate/i.test(e.message) ? 'Tên đăng nhập này đã có người dùng.' : `Không tạo được tài khoản: ${e.message}`, 500);
  }
}
