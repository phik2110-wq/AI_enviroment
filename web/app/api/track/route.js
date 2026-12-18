import { NextResponse } from 'next/server';
import { select, publicUrl } from '@/lib/db';
import { countRecent, hit, clientIp } from '@/lib/guard';
import { reportCode } from '@/lib/util';

export async function GET(req) {
  const code = (new URL(req.url).searchParams.get('code') || '').trim().toUpperCase();
  if (!/^QL-[0-9A-F]{6}$/.test(code)) return NextResponse.json({ ok: false, message: 'Mã không đúng định dạng (ví dụ QL-A1B2C3).' }, { status: 400 });
  const ip = clientIp(req);
  if ((await countRecent('web_track', ip, 600)) >= 15) return NextResponse.json({ ok: false, message: 'Tra cứu quá nhanh, thử lại sau vài phút.' }, { status: 429 });
  await hit('web_track', ip);
  const cols = 'id,status,location,created_at,cleaned_at,cleanup_image_path';
  let rows = await select('reports', { select: cols, code: `eq.${code}`, limit: '1' }).catch(() => []);
  if (!rows.length) rows = (await select('reports', { select: cols, limit: '2000' })).filter((r) => reportCode(r.id) === code).slice(0, 1);
  if (!rows.length) return NextResponse.json({ ok: false, message: 'Không tìm thấy báo cáo với mã này.' }, { status: 404 });
  const r = rows[0];
  return NextResponse.json({ ok: true, code, status: r.status, location: r.location, created_at: r.created_at, cleaned_at: r.cleaned_at, cleanup_image: publicUrl(r.cleanup_image_path) });
}
