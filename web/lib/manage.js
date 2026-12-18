import { select, update, remove, storageDelete, publicUrl, insert } from './db';
import { notifyTelegram } from './reports';
import { cfRequest, extractJson, bool, aiConfigured } from './ai';
import { parseJson } from './util';

export const actorOf = (u) => `${u.display_name} (@${u.username})`;

export function withUrls(r) {
  return { ...r, image_url: publicUrl(r.image_path), cleanup_image_url: publicUrl(r.cleanup_image_path) };
}
export async function deleteReport(id) {
  const [row] = await select('reports', { select: 'id,image_path,cleanup_image_path', id: `eq.${id}`, limit: '1' });
  if (!row) return;
  for (const p of [row.image_path, row.cleanup_image_path]) if (p) { try { await storageDelete(p); } catch {} }
  await remove('reports', { id });
}
export async function addTeamPoints(name, points) {
  name = (name || '').trim();
  if (!name) return;
  try {
    const ex = await select('team_points', { select: 'name,points', name: `eq.${name}`, limit: '1' });
    if (ex.length) await update('team_points', { name }, { points: Number(ex[0].points || 0) + points });
    else await insert('team_points', { name, points });
  } catch {}
}
export { notifyTelegram };

const CLEANUP_PROMPT = `Bạn là AI kiểm tra kết quả dọn dẹp rác thải đô thị.
Ảnh này được chụp SAU KHI đội dọn dẹp báo là đã dọn xong.
Mô tả bằng chữ của ảnh gốc TRƯỚC khi dọn: __BEFORE__

Hãy nhìn trực tiếp vào ảnh và trả lời: khu vực đã sạch rác chưa, và cảnh có vẻ cùng một khu vực như mô tả không.
Chỉ trả lời is_clean=true khi nhìn thấy rõ khu vực không còn rác đáng kể.
Nếu không chắc chắn thì is_clean=false và confidence là "thấp".
Không suy đoán vật thể không nhìn thấy.

QUAN TRỌNG: Phản hồi phải là MỘT JSON OBJECT DUY NHẤT, dùng dấu ngoặc kép chuẩn JSON,
không markdown, ký tự đầu là { và ký tự cuối là }. Dùng đúng 5 khóa:

{
  "is_clean": false,
  "remaining_waste": "Rác còn lại nhìn thấy trong ảnh, nếu sạch thì chuỗi rỗng.",
  "same_place_likely": true,
  "confidence": "cao",
  "note": "Nhận xét ngắn bằng tiếng Việt."
}

confidence chỉ nhận một trong: "cao", "trung bình", "thấp".`;

export async function verifyCleanup(afterBuf, row) {
  if (!aiConfigured()) return { error: 'chưa cấu hình AI' };
  const ai = parseJson(row.ai_raw_json);
  const before = [ai.visual_evidence, ai.waste_type, row.description].filter(Boolean).map((x) => String(x).trim()).join('; ').slice(0, 600) || 'không có mô tả';
  try {
    const d = extractJson(await cfRequest(CLEANUP_PROMPT.replace('__BEFORE__', before), afterBuf, 2, 400));
    const conf = String(d.confidence || '').trim().toLowerCase();
    return {
      is_clean: bool(d.is_clean), remaining_waste: String(d.remaining_waste || '').trim(),
      same_place_likely: d.same_place_likely === undefined ? true : bool(d.same_place_likely),
      confidence: ['cao', 'trung bình', 'thấp'].includes(conf) ? conf : 'thấp', note: String(d.note || '').trim(),
    };
  } catch (e) { return { error: String(e.message || e).slice(0, 300) }; }
}
export function decideCleanup(ai, flags = []) {
  const reasons = [...flags];
  if (!ai || ai.error) reasons.push('AI chưa kiểm tra được ảnh sau dọn');
  else {
    if (!ai.is_clean) reasons.push('AI thấy khu vực có thể còn rác' + (ai.remaining_waste ? ` (${ai.remaining_waste})` : ''));
    if (!ai.same_place_likely) reasons.push('AI nghi ảnh không cùng khu vực với ảnh gốc');
    if (ai.confidence === 'thấp') reasons.push('AI không chắc chắn');
  }
  return reasons.length ? ['Chờ xác minh dọn', 'cho_xac_minh', reasons] : ['Đã dọn', 'tu_dong_dat', []];
}
