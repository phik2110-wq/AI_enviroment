'use client';
import { useCallback, useEffect, useState } from 'react';
import { api } from '@/lib/client';

export default function useReports(status) {
  const [rows, setRows] = useState(null); const [err, setErr] = useState('');
  const load = useCallback(async () => {
    const d = await api('/api/manage/reports?status=' + encodeURIComponent(status));
    if (d.reports) { setRows(d.reports); setErr(''); } else { setRows([]); setErr(d.message || 'Không tải được dữ liệu.'); }
  }, [status]);
  useEffect(() => { load(); }, [load]);
  return [rows, load, err];
}
