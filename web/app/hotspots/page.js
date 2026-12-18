'use client';
import { useEffect, useState } from 'react';
import dynamic from 'next/dynamic';

const HotMap = dynamic(() => import('@/components/HotMap'), { ssr: false });
const OPEN = new Set(['Đã duyệt', 'Đang dọn', 'Chờ xác minh dọn', 'Cần xem lại']);

export default function Hotspots() {
  const [rows, setRows] = useState(null);
  useEffect(() => { fetch('/api/reports').then((r) => r.json()).then((d) => setRows((d.reports || []).filter((x) => OPEN.has(x.status)))).catch(() => setRows([])); }, []);
  return (
    <div className="card">
      <h2>🗺️ Bản đồ điểm nóng</h2>
      <p className="muted">Các điểm rác đang chờ hoặc đang được xử lý. Màu càng đỏ càng khẩn cấp.</p>
      {rows === null ? <p className="muted">Đang tải...</p> : <><HotMap reports={rows} /><p className="muted">Tổng: {rows.length} điểm</p></>}
    </div>
  );
}
