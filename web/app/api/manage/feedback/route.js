import { NextResponse } from 'next/server';
import { requireRole } from '@/lib/auth';
import { select, publicUrl } from '@/lib/db';

export async function GET() {
  const { error } = await requireRole('admin');
  if (error) return NextResponse.json({ message: error.message }, { status: error.status });
  try {
    const rows = await select('feedbacks', { select: '*', order: 'created_at.desc', limit: '100' });
    return NextResponse.json({ items: rows.map((r) => ({ ...r, image_url: publicUrl(r.image_path) })) });
  } catch (e) {
    const t = String(e.message || e);
    return NextResponse.json({ items: [], missing: /feedbacks/.test(t), message: t.slice(0, 200) });
  }
}
