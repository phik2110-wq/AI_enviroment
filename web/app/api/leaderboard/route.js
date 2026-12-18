import { NextResponse } from 'next/server';
import { select } from '@/lib/db';
import { userScores, badgeFor } from '@/lib/util';

export const revalidate = 30;
export async function GET() {
  const rows = await select('reports', { select: 'status,created_at,reporter_name,reporter_username', order: 'created_at.desc', limit: '5000' });
  const list = Object.values(userScores(rows)).sort((a, b) => b.points - a.points).slice(0, 10)
    .map((s) => ({ name: s.name, reports: s.reports, points: s.points, badge: badgeFor(s.points) }));
  return NextResponse.json({ leaders: list });
}
