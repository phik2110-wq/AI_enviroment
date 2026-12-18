import { NextResponse } from 'next/server';
import { select } from '@/lib/db';

export const revalidate = 30;
export async function GET() {
  try {
    const rows = await select('reports', { select: 'status', limit: '10000' });
    const c = (s) => rows.filter((r) => r.status === s).length;
    return NextResponse.json({ total: rows.length, approved: c('Đã duyệt'), pending: c('Đang xử lý'), cleaned: c('Đã dọn') });
  } catch { return NextResponse.json({ total: 0, approved: 0, pending: 0, cleaned: 0 }); }
}
