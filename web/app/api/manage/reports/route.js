import { NextResponse } from 'next/server';
import { requireRole } from '@/lib/auth';
import { select } from '@/lib/db';
import { withUrls } from '@/lib/manage';
import { MANAGE_ROLE } from '@/lib/util';

export async function GET(req) {
  const status = new URL(req.url).searchParams.get('status') || '';
  const min = MANAGE_ROLE[status];
  if (!min) return NextResponse.json({ message: 'Trạng thái không hợp lệ.' }, { status: 400 });
  const { error } = await requireRole(min);
  if (error) return NextResponse.json({ message: error.message }, { status: error.status });
  const rows = await select('reports', { select: '*', status: `eq.${status}`, order: 'created_at.desc', limit: '300' });
  return NextResponse.json({ reports: rows.map(withUrls) });
}
