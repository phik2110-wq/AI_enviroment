import { NextResponse } from 'next/server';
import { requireRole } from '@/lib/auth';
import { select } from '@/lib/db';

export async function GET() {
  const { error } = await requireRole('cleaner');
  if (error) return NextResponse.json({ message: error.message }, { status: error.status });
  const rows = await select('reports', { select: 'code,created_at,reporter_name,location,status,waste_category,urgency,assigned_team,cleaned_at,description,ai_feedback', order: 'created_at.desc', limit: '20000' });
  return NextResponse.json({ reports: rows });
}
