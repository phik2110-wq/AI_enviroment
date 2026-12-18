import sharp from 'sharp';
import { AI_WASTE_PROMPT } from './prompt';
import { fold } from './util';

const MODEL = '@cf/meta/llama-3.2-11b-vision-instruct';
const CATS = ['Rác sinh hoạt', 'Nhựa/Nilon', 'Xây dựng', 'Cồng kềnh', 'Nguy hại', 'Hữu cơ', 'Rác nổi trên nước', 'Khác'];
const URG = ['Thấp', 'Trung bình', 'Cao', 'Khẩn cấp'];
const VOL = ['Ít', 'Vừa', 'Nhiều', 'Rất nhiều'];

export const aiConfigured = () => !!(process.env.CLOUDFLARE_ACCOUNT_ID && (process.env.CLOUDFLARE_AUTH_TOKEN || process.env.CLOUDFLARE_API_TOKEN));

export async function prepareImage(buf) {
  return sharp(buf).rotate().resize({ width: 1400, height: 1400, fit: 'inside', withoutEnlargement: true })
    .jpeg({ quality: 84 }).toBuffer();
}
export async function imageDhash(buf) {
  const px = await sharp(buf).grayscale().resize(9, 8, { fit: 'fill' }).raw().toBuffer();
  let bits = 0n;
  for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++)
    bits = (bits << 1n) | (px[r * 9 + c] > px[r * 9 + c + 1] ? 1n : 0n);
  return bits.toString(16).padStart(16, '0');
}

export async function cfRequest(prompt, imageBuf, attempts = 2, maxTokens = 700) {
  const token = process.env.CLOUDFLARE_AUTH_TOKEN || process.env.CLOUDFLARE_API_TOKEN;
  const url = `https://api.cloudflare.com/client/v4/accounts/${process.env.CLOUDFLARE_ACCOUNT_ID}/ai/run/${MODEL}`;
  let last;
  for (let i = 0; i < attempts; i++) {
    try {
      const res = await fetch(url, {
        method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, image: 'data:image/jpeg;base64,' + imageBuf.toString('base64'), max_tokens: maxTokens, temperature: 0 }),
        signal: AbortSignal.timeout(40000),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success) throw Object.assign(new Error(`Cloudflare HTTP ${res.status}: ${JSON.stringify(data).slice(0, 600)}`), { retry: [408, 409, 425, 429, 500, 502, 503, 504].includes(res.status) });
      const r = data.result || {};
      return String(r.response ?? r.text ?? r.output ?? r.generated_text ?? JSON.stringify(r));
    } catch (e) {
      last = e;
      if (i === attempts - 1 || !(e.retry || e.name === 'TimeoutError')) throw e;
      await new Promise((r) => setTimeout(r, 2000 * (i + 1)));
    }
  }
  throw last;
}

export function extractJson(text) {
  const cleaned = String(text || '').replace(/```(?:json|python)?\s*/gi, '').replace(/```/g, '').trim();
  if (!cleaned) throw new Error('AI không trả về nội dung.');
  const cands = [cleaned];
  let depth = 0, start = -1, inStr = false, q = '', esc = false;
  for (let i = 0; i < cleaned.length; i++) {
    const ch = cleaned[i];
    if (inStr) { if (esc) esc = false; else if (ch === '\\') esc = true; else if (ch === q) inStr = false; continue; }
    if (ch === '"' || ch === "'") { inStr = true; q = ch; }
    else if (ch === '{') { if (depth === 0) start = i; depth++; }
    else if (ch === '}' && depth) { depth--; if (depth === 0 && start >= 0) { cands.push(cleaned.slice(start, i + 1)); start = -1; } }
  }
  for (const c of cands) {
    for (const v of [c, c.replace(/'/g, '"').replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false')]) {
      try { const o = JSON.parse(v); if (o && typeof o === 'object' && !Array.isArray(o)) return o; } catch {}
    }
  }
  throw new Error('AI trả về nội dung không đúng JSON: ' + cleaned.slice(0, 300));
}
export const bool = (v) => (typeof v === 'string' ? ['true', '1', 'yes', 'có', 'co', 'đúng'].includes(v.trim().toLowerCase()) : !!v);
const canon = (v, opts, def) => opts.find((o) => o.toLowerCase() === String(v || '').trim().toLowerCase()) || def;

function normalize(p) {
  p.contains_waste = bool(p.contains_waste);
  p.is_waste_amount_sufficient = bool(p.is_waste_amount_sufficient);
  for (const k of ['natural_report', 'waste_type', 'severity', 'visual_evidence', 'spam_reason', 'dispatch_plan', 'waste_category', 'urgency', 'volume_level', 'needed_equipment'])
    p[k] = String(p[k] ?? '').trim();
  const c = p.contains_waste;
  p.waste_category = c ? canon(p.waste_category, CATS, 'Khác') : '';
  p.urgency = c ? canon(p.urgency, URG, 'Trung bình') : '';
  p.volume_level = c ? canon(p.volume_level, VOL, 'Vừa') : '';
  p.needed_equipment = c ? p.needed_equipment.slice(0, 200) : '';
  return p;
}

const UI_RE = /(anh chup man hinh|man hinh dien thoai|man hinh may tinh|giao dien|ung dung|tin nhan|thanh trang thai|nut bam|trinh duyet|screenshot|chatbot|poster|meme|\blogo\b|tai lieu)/;
const WASTE_RE = /(\brac\b|\bchai\b|nilon|ni lon|bao bi|hop xop|\bxop\b|ly nhua|hop com|giay vun|bao tai|tui rac|vo chai|vo lon|\blon (nuoc|bia|nhom|thiec|ngot)|ve chai|phe lieu|gach vun|xa ban|quan ao cu|giay dep cu|bua bai|vat bi vut|thung carton|mieng nhua|tui nhua|chai nhua|dong do)/g;
const STRONG_RE = /((nhieu|dong|dam|bai|lop|ngap|day)\s*(la\s*)?rac|rac\s*(thai\s*)?(troi noi|chat dong|ngap|bua bai|chat day))/;
const NEG_RE = /\bkhong\s*(co|thay|nhin thay|phat hien|ghi nhan)\b.{0,25}\brac/;
const BIN_RE = /\b(thung rac|xe rac|xe thu gom|xe cho rac)\b/g;

function evidence(text) {
  const f = fold(text);
  if (NEG_RE.test(f)) return [0, false];
  const cleaned = f.replace(BIN_RE, ' ');
  return [new Set(cleaned.match(WASTE_RE) || []).size, STRONG_RE.test(cleaned)];
}

function safetyNet(p) {
  const desc = p.visual_evidence + ' ' + p.natural_report;
  const ui = UI_RE.test(fold(desc));
  const [hits, strong] = evidence(desc + ' ' + p.waste_type);
  const { contains, enough } = { contains: p.contains_waste, enough: p.is_waste_amount_sufficient };
  p.needs_review = false;
  let reason = '';
  if (contains && ui && !strong) {
    Object.assign(p, { contains_waste: false, is_waste_amount_sufficient: false, spam_reason: 'Ảnh chụp màn hình/đồ họa, không phải ảnh hiện trường.',
      waste_type: '', severity: '', dispatch_plan: '', waste_category: '', urgency: '', volume_level: '', needed_equipment: '' });
    p.natural_report = p.spam_reason + (p.visual_evidence ? ' ' + p.visual_evidence : '');
  } else if (contains && enough && hits === 0 && !strong) reason = 'AI báo có rác nhưng phần mô tả không nêu vật rác nào';
  else if (contains && !enough && (strong || hits >= 3)) reason = 'AI báo rác quá ít nhưng phần mô tả cho thấy nhiều rác';
  else if (!contains && !ui && (strong || hits >= 3)) reason = 'AI báo không có rác nhưng phần mô tả nhắc tới nhiều rác';
  if (reason) {
    p.needs_review = true; p.contains_waste = true; p.is_waste_amount_sufficient = true;
    p.spam_reason = reason + '.';
    p.natural_report = `⚠️ AI chưa chắc chắn, cần nhân viên xem lại ảnh (${reason}). ` + p.natural_report;
    p.waste_category ||= 'Khác'; p.urgency ||= 'Trung bình';
  }
  return p;
}

export async function analyzeImage(buf) {
  if (!aiConfigured()) throw new Error('Chưa cấu hình CLOUDFLARE_ACCOUNT_ID và CLOUDFLARE_AUTH_TOKEN.');
  const text = await cfRequest(AI_WASTE_PROMPT, buf);
  let parsed;
  try { parsed = normalize(extractJson(text)); }
  catch (e1) {
    const repair = `Hãy phân tích lại chính ảnh này. Chỉ trả về JSON object hợp lệ, không markdown, dùng ngoặc kép chuẩn JSON. Không thấy rác rõ ràng => contains_waste=false. Đúng 12 khóa: contains_waste, is_waste_amount_sufficient, natural_report, waste_type, severity, visual_evidence, spam_reason, dispatch_plan, waste_category, urgency, volume_level, needed_equipment.\nLần trước: ${text.slice(0, 1000)}`;
    try { parsed = normalize(extractJson(await cfRequest(repair, buf))); }
    catch (e2) { throw new Error(`AI không trả JSON hợp lệ sau 2 lần thử. ${e1.message}; ${e2.message}`); }
  }
  return safetyNet(parsed);
}
