import crypto from 'node:crypto';
import { cookies } from 'next/headers';
import { select, insert, remove, update } from './db';
import { ROLE_ORDER } from './util';

const COOKIE = 'ge_session';
const REMEMBER_DAYS = 30;
const ITER = 200000;

// Tương thích 100% với hash của bản Streamlit: pbkdf2_sha256$iter$saltHex$hashHex
export function hashPassword(pw) {
  const salt = crypto.randomBytes(16);
  const dk = crypto.pbkdf2Sync(pw, salt, ITER, 32, 'sha256');
  return `pbkdf2_sha256$${ITER}$${salt.toString('hex')}$${dk.toString('hex')}`;
}
export function verifyPassword(pw, stored) {
  try {
    const [scheme, it, saltHex, hashHex] = String(stored).split('$');
    if (scheme !== 'pbkdf2_sha256') return false;
    const dk = crypto.pbkdf2Sync(pw, Buffer.from(saltHex, 'hex'), Number(it), 32, 'sha256');
    const want = Buffer.from(hashHex, 'hex');
    return dk.length === want.length && crypto.timingSafeEqual(dk, want);
  } catch { return false; }
}
const DUMMY = hashPassword('mat-khau-gia-de-can-bang-thoi-gian');
export const dummyVerify = (pw) => verifyPassword(pw, DUMMY);

export const sha256 = (s) => crypto.createHash('sha256').update(s).digest('hex');

export async function createSession(userId) {
  const token = crypto.randomBytes(32).toString('base64url');
  const expires = new Date(Date.now() + REMEMBER_DAYS * 864e5);
  await insert('login_sessions', { user_id: userId, token_hash: sha256(token), expires_at: expires.toISOString() });
  const jar = await cookies();
  jar.set(COOKIE, token, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: REMEMBER_DAYS * 86400 });
}
export async function destroySession() {
  const jar = await cookies();
  const token = jar.get(COOKIE)?.value;
  if (token) { try { await remove('login_sessions', { token_hash: sha256(token) }); } catch {} }
  jar.set(COOKIE, '', { maxAge: 0, path: '/' });
}
export async function currentUser() {
  const jar = await cookies();
  const token = jar.get(COOKIE)?.value;
  if (!token || !/^[A-Za-z0-9_-]{30,64}$/.test(token)) return null;
  try {
    const [s] = await select('login_sessions', { select: 'user_id,expires_at', token_hash: `eq.${sha256(token)}`, limit: '1' });
    if (!s || new Date(s.expires_at) < new Date()) return null;
    const [u] = await select('app_users', { select: 'id,username,display_name,role,is_active', id: `eq.${s.user_id}`, limit: '1' });
    if (!u || u.is_active === false) return null;
    return { id: u.id, username: u.username, display_name: u.display_name || u.username, role: ROLE_ORDER[u.role] !== undefined ? u.role : 'user' };
  } catch { return null; }
}
export const hasRole = (user, min) => !!user && ROLE_ORDER[user.role] >= ROLE_ORDER[min];
export { update };

export async function requireRole(min) {
  const user = await currentUser();
  if (!user) return { error: { status: 401, message: 'Bạn cần đăng nhập.' } };
  if (!hasRole(user, min)) return { error: { status: 403, message: 'Bạn không đủ quyền cho khu vực này.' } };
  return { user };
}
