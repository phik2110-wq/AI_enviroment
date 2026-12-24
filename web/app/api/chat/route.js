import { NextResponse } from 'next/server';
import { currentUser } from '@/lib/auth';
import { countRecent, hit } from '@/lib/guard';
import { aiConfigured } from '@/lib/ai';
import { chatGuard, smalltalk, chatWithAI, outputLeaks, REFUSAL, LOCKED_MSG, MAX_INPUT, MAX_PER_HOUR, MAX_VIOLATIONS } from '@/lib/chat';

export const maxDuration = 60;
const reply = (text, extra = {}) => NextResponse.json({ ok: true, reply: text, ...extra });
const fail = (message, extra = {}, status = 400) => NextResponse.json({ ok: false, message, ...extra }, { status });

export async function POST(req) {
  const user = await currentUser();
  if (!user) return fail('Bạn cần đăng nhập để chat.', {}, 401);
  if (!aiConfigured()) return fail('🔴 Chưa cấu hình Cloudflare Workers AI nên chưa thể chat.');
  const { text = '', history = [] } = await req.json().catch(() => ({}));
  const q = String(text).trim();
  if (!q) return fail('Hãy nhập câu hỏi.');
  if (q.length > MAX_INPUT) return fail(`Câu hỏi quá dài (tối đa ${MAX_INPUT} ký tự). Bạn hãy hỏi ngắn gọn hơn nhé.`);

  const u = user.username;
  const [violations, hour, recent] = await Promise.all([countRecent('web_chat_bad', u, 3600), countRecent('web_chat', u, 3600), countRecent('web_chat', u, 2)]);
  if (violations >= MAX_VIOLATIONS) return fail(LOCKED_MSG, { locked: true }, 429);
  if (recent >= 1) return fail('Bạn gửi hơi nhanh, vui lòng chờ một chút rồi hỏi tiếp.', {}, 429);
  if (hour >= MAX_PER_HOUR) return fail(`Bạn đã hỏi tối đa ${MAX_PER_HOUR} câu trong 1 giờ. Hãy thử lại sau nhé.`, {}, 429);

  if (!chatGuard(q)) { await hit('web_chat_bad', u); return reply(REFUSAL, { blocked: true }); }
  const small = smalltalk(q);
  if (small) return reply(small);
  await hit('web_chat', u);

  const clean = (Array.isArray(history) ? history : []).filter((m) => m && ['user', 'assistant'].includes(m.role) && typeof m.content === 'string');
  try {
    let answer = await chatWithAI([...clean, { role: 'user', content: q }]);
    if (answer.toUpperCase().includes('NGOAI_CHU_DE')) return reply(REFUSAL, { blocked: true });
    if (outputLeaks(answer)) { await hit('web_chat_bad', u); return reply(REFUSAL, { blocked: true }); }
    return reply(answer);
  } catch { return reply('⚠️ Xin lỗi, mình chưa trả lời được lúc này. Bạn thử lại sau ít phút nhé.', { blocked: true }); }
}
