const base = () => (process.env.SUPABASE_URL || '').trim().replace(/\/$/, '');
const key = () => (process.env.SUPABASE_SERVICE_ROLE_KEY || process.env.SUPABASE_SECRET_KEY || '').trim();
const bucket = () => (process.env.SUPABASE_BUCKET || 'urban-greeneye').trim();

function headers(extra = {}) {
  if (!base() || !key()) throw new Error('Chưa cấu hình SUPABASE_URL và SUPABASE_SERVICE_ROLE_KEY.');
  return { apikey: key(), Authorization: `Bearer ${key()}`, 'Content-Type': 'application/json', ...extra };
}
async function rest(method, table, { params, body, prefer } = {}) {
  const qs = params ? '?' + new URLSearchParams(params).toString() : '';
  const res = await fetch(`${base()}/rest/v1/${table}${qs}`, {
    method, headers: headers(prefer ? { Prefer: prefer } : {}),
    body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store',
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`Supabase HTTP ${res.status}: ${text.slice(0, 500)}`);
  return text ? JSON.parse(text) : null;
}
const eq = (f) => Object.fromEntries(Object.entries(f).map(([k, v]) => [k, `eq.${v}`]));

export const select = (t, params = { select: '*' }) => rest('GET', t, { params }).then((r) => r || []);
export const insert = (t, body, rows = false) =>
  rest('POST', t, { body, prefer: rows ? 'return=representation' : 'return=minimal' });
export const update = (t, filters, body) =>
  rest('PATCH', t, { params: { ...eq(filters), select: '*' }, body, prefer: 'return=representation' });
export const remove = (t, filters) => rest('DELETE', t, { params: eq(filters), prefer: 'return=minimal' });

export async function storageUpload(path, buffer) {
  const res = await fetch(`${base()}/storage/v1/object/${bucket()}/${path}`, {
    method: 'POST',
    headers: { apikey: key(), Authorization: `Bearer ${key()}`, 'Content-Type': 'image/jpeg', 'x-upsert': 'false' },
    body: buffer,
  });
  if (!res.ok) throw new Error(`Storage HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
  return path;
}
export function publicUrl(path) {
  if (!path) return '';
  if (/^https?:\/\//.test(path)) return path;
  return `${base()}/storage/v1/object/public/${bucket()}/${String(path).split('/').map(encodeURIComponent).join('/')}`;
}
export async function downloadImage(path) {
  const res = await fetch(publicUrl(path));
  if (!res.ok) throw new Error('Không tải được ảnh từ Storage.');
  return Buffer.from(await res.arrayBuffer());
}
export async function logAction(actor, action, target = '', detail = '') {
  try { await insert('audit_logs', { actor: actor || 'không rõ', action, target: String(target), detail: String(detail).slice(0, 500) }); } catch {}
}
export async function storageDelete(path) {
  await fetch(`${base()}/storage/v1/object/${bucket()}/${path}`, { method: 'DELETE', headers: { apikey: key(), Authorization: `Bearer ${key()}` } });
}
