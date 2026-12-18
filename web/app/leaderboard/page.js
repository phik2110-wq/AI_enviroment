'use client';
import { useEffect, useState } from 'react';

export default function Leaderboard() {
  const [rows, setRows] = useState(null);
  useEffect(() => { fetch('/api/leaderboard').then((r) => r.json()).then((d) => setRows(d.leaders || [])).catch(() => setRows([])); }, []);
  const medal = ['🥇', '🥈', '🥉'];
  return (
    <div className="card">
      <h2>🏆 Bảng xếp hạng tích điểm</h2>
      <p className="muted">Mỗi báo cáo hợp lệ +5 điểm (tối đa 10 báo cáo được tính mỗi ngày).</p>
      {rows === null ? <p className="muted">Đang tải...</p> : rows.length === 0 ? <p className="info">Chưa có dữ liệu điểm.</p> : rows.map((r, i) => (
        <div className="rank" key={i}><span className="n">{medal[i] || i + 1}</span><span className="nm">{r.name}<small>{r.badge}</small></span><b>{r.points} điểm</b></div>
      ))}
    </div>
  );
}
