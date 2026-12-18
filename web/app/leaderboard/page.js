'use client';
import { useEffect, useState } from 'react';
import Banner from '@/components/Banner';

function Podium({ rows }) {
  const layout = [[1, '🥈', 'p2'], [0, '🥇', 'p1'], [2, '🥉', 'p3']];
  return (
    <div className="podium">
      {layout.map(([idx, medal, css]) => rows[idx] ? (
        <div className="podium-col" key={idx}>
          <div className="podium-medal">{medal}</div>
          <div className="podium-name">{rows[idx].name || 'Không tên'}</div>
          <div className="podium-points">{rows[idx].points.toLocaleString('vi-VN')} điểm</div>
          <div className={'podium-block ' + css}>{idx + 1}</div>
        </div>
      ) : <div className="podium-col" key={idx} />)}
    </div>
  );
}

export default function Leaderboard() {
  const [rows, setRows] = useState(null);
  useEffect(() => { fetch('/api/leaderboard').then((r) => r.json()).then((d) => setRows(d.leaders || [])).catch(() => setRows([])); }, []);
  return (
    <>
      <Banner icon="🏆" title="Bảng xếp hạng tích điểm" sub="Vinh danh những người giữ thành phố sạch đẹp" />
      <div className="muted">Điểm tính theo tài khoản: mỗi báo cáo hợp lệ +5 điểm, tối đa 10 báo cáo được tính mỗi ngày.</div>
      {rows === null ? <p className="muted">Đang tải...</p> : (
        <div className="ranking-panel">
          <div className="ranking-panel-title">👤 Người dân</div>
          <div className="ranking-panel-sub">Top {Math.min(rows.length, 10)} thành tích cao nhất</div>
          {rows.length === 0 ? <div className="alert info">Chưa có dữ liệu điểm.</div> : <>
            <Podium rows={rows} />
            {rows.slice(3).map((r, i) => (
              <div className="ranking-row" key={i}>
                <div className="ranking-rank"><span className="rank-number">{i + 4}</span></div>
                <div className="ranking-name">{r.name}<br /><small>{r.badge}</small></div>
                <div className="ranking-points">{r.points.toLocaleString('vi-VN')} <small>điểm</small></div>
              </div>
            ))}
          </>}
        </div>
      )}
    </>
  );
}
