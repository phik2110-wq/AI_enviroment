import { SYSTEM_PROMPT, REFUSAL, FEWSHOT, BLOCK_PATTERNS, HELLO_REPLY, THANKS_REPLY, INTRO_REPLY, INTRO_MARKERS } from './chat-data';
import { fold } from './util';
import { aiConfigured } from './ai';

export { REFUSAL, LOCKED_MSG } from './chat-data';
export const MAX_INPUT = 400, MAX_HISTORY = 6, MAX_PER_HOUR = 40, MAX_VIOLATIONS = 3;

const PROMPT = SYSTEM_PROMPT + (process.env.LOCAL_WASTE_INFO?.trim()
  ? '\nTHÔNG TIN ĐỊA PHƯƠNG (chỉ dùng đúng nội dung này khi trả lời về điểm/lịch thu gom; việc nào không có ở đây thì nói chưa có thông tin):\n' + process.env.LOCAL_WASTE_INFO.trim() + '\n' : '');
const BLOCK_RE = BLOCK_PATTERNS.map((p) => new RegExp(p));

export function chatGuard(text) {
  const f = fold(text);
  if (BLOCK_RE.some((r) => r.test(f))) return false;
  if (text.length > 40) {
    const weird = [...text].filter((c) => !(/[\p{L}\p{N}\s]/u.test(c) || '.,;:!?()-+/%"\'“”‘’…'.includes(c))).length;
    if (weird / text.length > 0.3) return false;
  }
  return true;
}
export function smalltalk(text) {
  const f = fold(text);
  if (!f || f.length > 120) return null;
  if (/^(xin )?(chao|hello|hi|hey|alo)( ban| bot| tro ly| ai| nhe| a| ad| moi nguoi)?[ !.]*$/.test(f)) return HELLO_REPLY;
  if (f.length < 60 && /\b(cam on|camon|thanks|thank you)\b/.test(f)) return THANKS_REPLY;
  if (INTRO_MARKERS.some((m) => f.includes(m)) && !/\b(rac|thung|phan loai|tai che|pin|chai|nhua)\b/.test(f)) return INTRO_REPLY;
  return null;
}
const wrap = (t) => `<cau_hoi_nguoi_dan>${String(t || '').replace(/</g, '‹').replace(/>/g, '›').trim().slice(0, MAX_INPUT)}</cau_hoi_nguoi_dan>`;
const PROMPT_LINES = PROMPT.split('\n').map(fold).filter((l) => l.length >= 25);
export function outputLeaks(answer) {
  const f = fold(answer);
  if (['cau_hoi_nguoi_dan', 'ngoai_chu_de', 'system prompt', 'quy tac bao mat', 'pham vi duy nhat', 'cach tra loi:'].some((m) => f.includes(m))) return true;
  for (const line of PROMPT_LINES) {
    if (f.includes(line)) return true;
    for (let i = 0; i < Math.max(1, line.length - 40); i += 20) if (f.includes(line.slice(i, i + 40))) return true;
  }
  return false;
}
export async function chatWithAI(history) {
  if (!aiConfigured()) throw new Error('Chưa cấu hình Cloudflare Workers AI.');
  const messages = [{ role: 'system', content: PROMPT }, ...FEWSHOT];
  for (const m of history.slice(-MAX_HISTORY * 2)) {
    if (m.role === 'user') messages.push({ role: 'user', content: wrap(m.content) });
    else if (m.role === 'assistant') messages.push({ role: 'assistant', content: String(m.content || '').slice(0, 1500) });
  }
  const token = process.env.CLOUDFLARE_AUTH_TOKEN || process.env.CLOUDFLARE_API_TOKEN;
  const res = await fetch(`https://api.cloudflare.com/client/v4/accounts/${process.env.CLOUDFLARE_ACCOUNT_ID}/ai/run/@cf/meta/llama-3.2-11b-vision-instruct`, {
    method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, max_tokens: 400, temperature: 0.3 }), signal: AbortSignal.timeout(45000),
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok || !d.success) throw new Error(`Cloudflare HTTP ${res.status}: ${JSON.stringify(d).slice(0, 400)}`);
  const r = d.result || {};
  const text = String(r.response ?? r.text ?? '').trim();
  if (!text) throw new Error('AI không trả về nội dung.');
  return text;
}
