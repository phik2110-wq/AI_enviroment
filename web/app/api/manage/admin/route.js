import { NextResponse } from 'next/server';
import { requireRole } from '@/lib/auth';
import { select } from '@/lib/db';
import { aiConfigured } from '@/lib/ai';

export async function GET() {
  const { error } = await requireRole('admin');
  if (error) return NextResponse.json({ message: error.message }, { status: error.status });
  const safe = (p) => p.catch(() => []);
  const [staff, accounts, audit, waiting, errors, all] = await Promise.all([
    safe(select('app_users', { select: 'username,display_name,role', role: 'in.(cleaner,staff,admin)', order: 'role.desc,username.asc', limit: '100' })),
    safe(select('app_users', { select: 'username,display_name,created_at,is_active', order: 'created_at.desc', limit: '50' })),
    safe(select('audit_logs', { select: '*', action: 'not.like.web_*', order: 'created_at.desc', limit: '50' })),
    safe(select('reports', { select: 'id,code,created_at', status: 'eq.Đang xử lý', order: 'created_at.asc', limit: '50' })),
    safe(select('reports', { select: 'id,code,ai_error', status: 'eq.Lỗi AI', order: 'created_at.asc', limit: '50' })),
    safe(select('reports', { select: 'id', limit: '20000' })),
  ]);
  return NextResponse.json({ aiOk: aiConfigured(), staff, accounts, audit, waiting, errors, total: all.length });
}
