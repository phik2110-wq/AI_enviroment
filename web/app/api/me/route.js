import { NextResponse } from 'next/server';
import { currentUser } from '@/lib/auth';
import { select } from '@/lib/db';
import { userScores, badgeFor } from '@/lib/util';

export async function GET() {
  const user = await currentUser();
  if (!user) return NextResponse.json({ user: null });
  let reports = [], points = 0;
  try {
    reports = await select('reports', { select: 'id,code,status,created_at,location,reporter_name,reporter_username', reporter_username: `eq.${user.username}`, order: 'created_at.desc', limit: '200' });
    points = userScores(reports)[user.username]?.points || 0;
  } catch {}
  return NextResponse.json({ user, reports, points, badge: badgeFor(points) });
}
