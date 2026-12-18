export const SERVICE_BOUNDS = [10.80, 11.10, 106.70, 107.10];
export const DEFAULT_CENTER = [10.9570, 106.8427];
export const POINTS_PER_REPORT = 5;
export const DAILY_SCORING_CAP = 10;
export const SCORING_STATUSES = new Set(['Đã duyệt', 'Đang dọn', 'Chờ xác minh dọn', 'Đã dọn']);
export const ROLE_ORDER = { user: 0, cleaner: 1, staff: 2, admin: 3 };
export const ROLE_LABELS = { user: 'Người dân', cleaner: 'Đội dọn dẹp', staff: 'Nhân viên kiểm duyệt', admin: 'Quản trị viên' };

export function fold(text) {
  return String(text || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd').replace(/\s+/g, ' ').trim();
}
export function reportCode(id) {
  const raw = String(id || '').replace(/[^A-Fa-f0-9]/g, '').toUpperCase();
  return raw ? `QL-${raw.slice(0, 6)}` : 'QL-000000';
}
export function haversineM(lat1, lng1, lat2, lng2) {
  const r = (d) => (d * Math.PI) / 180;
  const a = Math.sin((r(lat2) - r(lat1)) / 2) ** 2 +
    Math.cos(r(lat1)) * Math.cos(r(lat2)) * Math.sin(r(lng2 - lng1) / 2) ** 2;
  return 6371000 * 2 * Math.asin(Math.sqrt(a));
}
export function inServiceArea(lat, lng) {
  const [a, b, c, d] = SERVICE_BOUNDS;
  return lat >= a && lat <= b && lng >= c && lng <= d;
}
export function lookGibberish(text, min = 6) {
  const collapsed = fold(text).replace(/(.)\1{2,}/g, '$1');
  const alnum = collapsed.replace(/[^a-z0-9]/g, '');
  return alnum.length < min || new Set(alnum).size <= 2;
}
export function hashDistance(a, b) {
  let x = BigInt('0x' + a) ^ BigInt('0x' + b), n = 0;
  while (x) { n += Number(x & 1n); x >>= 1n; }
  return n;
}
export function userScores(rows) {
  const perDay = new Map(), display = {};
  for (const r of rows) {
    const u = String(r.reporter_username || '').trim().toLowerCase();
    if (!u || !SCORING_STATUSES.has(r.status)) continue;
    const day = new Date(new Date(r.created_at).getTime() + 7 * 3600e3).toISOString().slice(0, 10);
    const k = u + '|' + day;
    perDay.set(k, (perDay.get(k) || 0) + 1);
    display[u] = r.reporter_name || u;
  }
  const scores = {};
  for (const [k, count] of perDay) {
    const u = k.split('|')[0];
    const counted = Math.min(count, DAILY_SCORING_CAP);
    scores[u] ||= { username: u, name: display[u], reports: 0, points: 0 };
    scores[u].reports += counted;
    scores[u].points += counted * POINTS_PER_REPORT;
  }
  return scores;
}
export function badgeFor(points) {
  const B = [[0, '🌱 Người mới'], [20, '🌿 Người giữ sạch'], [50, '🥇 Công dân tích cực'], [100, '💎 Chiến binh xanh']];
  let out = B[0][1];
  for (const [need, label] of B) if (points >= need) out = label;
  return out;
}
export const BADGES = [[0, '🌱', 'Người mới'], [20, '🌿', 'Người giữ sạch'], [50, '🥇', 'Công dân tích cực'], [100, '💎', 'Chiến binh xanh']];
export function badgeProgress(points) {
  for (const [need, , label] of BADGES) if (points < need) return [Math.floor((points / need) * 100), need - points, label];
  return [100, 0, null];
}

export const MANAGE_ROLE = { 'Đã duyệt': 'cleaner', 'Đang dọn': 'cleaner', 'Đã dọn': 'cleaner', 'Chờ xác minh dọn': 'cleaner', 'Cần xem lại': 'staff', 'Spam/Từ chối': 'staff', 'Đang xử lý': 'admin', 'Lỗi AI': 'admin' };
export const parseJson = (t) => { try { return JSON.parse(t || '{}') || {}; } catch { return {}; } };
export const fmtVN = (s) => (s ? new Date(s).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : 'Chưa rõ');
export const mapsLink = (r) => (r.latitude == null || r.longitude == null ? '' : `https://www.google.com/maps/dir/?api=1&destination=${r.latitude},${r.longitude}`);
export function waitLabel(r) {
  const t = new Date(r.claimed_at || r.created_at).getTime();
  if (!t) return '';
  const m = Math.floor((Date.now() - t) / 60000);
  if (m < 1) return '⏱️ Vừa gửi';
  if (m < 60) return `⏱️ Đã chờ ${m} phút`;
  const h = Math.floor(m / 60);
  if (h < 24) return `⏱️ Đã chờ ${h} giờ` + (m % 60 ? ` ${m % 60} phút` : '');
  return `⏱️ Đã chờ ${Math.floor(h / 24)} ngày ${h % 24} giờ`;
}
const SEV = { 'khẩn cấp': 0, cao: 1, 'trung bình': 2, thấp: 3 }, VOLS = { 'rất nhiều': 0, nhiều: 1, vừa: 2, ít: 3 };
export function taskSort(a, b) {
  const k = (r) => { const ai = parseJson(r.ai_raw_json); const lv = String(r.urgency || ai.urgency || ai.severity || '').trim().toLowerCase(); const vo = String(r.waste_volume || ai.volume_level || '').trim().toLowerCase(); return [SEV[lv] ?? 2, VOLS[vo] ?? 2, String(r.created_at || '')]; };
  const x = k(a), y = k(b);
  return x[0] - y[0] || x[1] - y[1] || (x[2] < y[2] ? -1 : x[2] > y[2] ? 1 : 0);
}
