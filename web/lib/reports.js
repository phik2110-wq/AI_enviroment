import { select, update, downloadImage } from './db';
import { analyzeImage, prepareImage, aiConfigured } from './ai';
import { reportCode } from './util';

export async function notifyTelegram(text) {
  const t = process.env.TELEGRAM_BOT_TOKEN, c = process.env.TELEGRAM_CHAT_ID;
  if (!t || !c) return;
  try { await fetch(`https://api.telegram.org/bot${t}/sendMessage`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat_id: c, text }) }); } catch {}
}

export async function processReportAI(reportId, prepared) {
  try {
    if (!aiConfigured()) { await update('reports', { id: reportId }, { status: 'Lỗi AI', ai_analyzed: false, ai_error: 'Chưa cấu hình Cloudflare Workers AI.' }); return 'Lỗi AI'; }
    if (!prepared) {
      const [row] = await select('reports', { select: 'image_path', id: `eq.${reportId}`, limit: '1' });
      if (!row) return null;
      prepared = await prepareImage(await downloadImage(row.image_path));
    }
    const p = await analyzeImage(prepared);
    const valid = p.contains_waste && p.is_waste_amount_sufficient;
    const status = p.needs_review ? 'Cần xem lại' : valid ? 'Đã duyệt' : 'Spam/Từ chối';
    await update('reports', { id: reportId }, {
      status, ai_result: p.natural_report, ai_raw_json: JSON.stringify(p, null, 2), ai_analyzed: true, ai_error: null,
      waste_category: p.waste_category || null, urgency: p.urgency || null,
      waste_volume: p.volume_level || null, equipment: p.needed_equipment || null,
    });
    if (status === 'Đã duyệt') await notifyTelegram(`🆕 Báo cáo mới #${reportCode(reportId)} đã duyệt, đang chờ đội dọn dẹp.`);
    return status;
  } catch (e) {
    try { await update('reports', { id: reportId }, { status: 'Lỗi AI', ai_analyzed: false, ai_error: String(e.message || e) }); } catch {}
    return 'Lỗi AI';
  }
}
