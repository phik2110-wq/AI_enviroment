'use client';
import { useEffect, useMemo, useState } from 'react';
import Banner from '@/components/Banner';
import RoleGate from '@/components/RoleGate';
import { api } from '@/lib/client';

const DAY = 864e5;
const vnDay = (s) => new Date(new Date(s).getTime() + 7 * 3600e3).toISOString().slice(0, 10);

function Bars({ title, data }) {
  const max = Math.max(1, ...data.map((d) => d[1]));
  return (
    <div className="profile-card">
      <div className="profile-card-title">{title}</div>
      {data.map(([k, v]) => (
        <div className="bar-row" key={k}><span className="bar-k">{k}</span><div className="bar-track"><div className="bar-fill" style={{ width: (v / max) * 100 + '%' }} /></div><b>{v}</b></div>
      ))}
    </div>
  );
}
const count = (arr, f) => { const m = {}; arr.forEach((r) => { const k = f(r); m[k] = (m[k] || 0) + 1; }); return Object.entries(m); };

function Page() {
  const [all, setAll] = useState(null); const [period, setPeriod] = useState('30');
  useEffect(() => { api('/api/manage/stats').then((d) => setAll(d.reports || [])); }, []);
  const rows = useMemo(() => (all || []).filter((r) => period === 'all' || Date.now() - new Date(r.created_at).getTime() <= Number(period) * DAY), [all, period]);
  if (all === null) return <p>Đang tải...</p>;
  if (!all.length) return <div className="alert info">Chưa có dữ liệu.</div>;

  const done = rows.filter((r) => r.status === 'Đã dọn' && r.cleaned_at);
  const avg = done.length ? done.reduce((s, r) => s + (new Date(r.cleaned_at) - new Date(r.created_at)), 0) / done.length / 3600e3 : null;
  const fb = rows.filter((r) => r.ai_feedback);
  const aiOk = fb.length ? Math.round((fb.filter((r) => r.ai_feedback === 'dung').length / fb.length) * 100) + '%' : '—';
  const byDay = count(rows, (r) => vnDay(r.created_at)).sort((a, b) => (a[0] < b[0] ? -1 : 1)).slice(-14);
  const cards = [['📋', rows.length, 'Tổng báo cáo'], ['🧹', rows.filter((r) => r.status === 'Đã dọn').length, 'Đã dọn'], ['⏱️', avg == null ? '—' : avg.toFixed(1) + ' giờ', 'TB thời gian xử lý'], ['🤖', aiOk, fb.length ? 'AI đúng (nhân viên kiểm)' : 'AI đúng (chưa có dữ liệu)']];

  function exportCsv() {
    const cols = [['code', 'Mã'], ['created_at', 'Gửi lúc'], ['reporter_name', 'Người gửi'], ['location', 'Vị trí'], ['status', 'Trạng thái'], ['waste_category', 'Loại rác'], ['urgency', 'Khẩn cấp'], ['assigned_team', 'Đội'], ['cleaned_at', 'Dọn xong lúc'], ['description', 'Mô tả']];
    const esc = (v) => '"' + String(v ?? '').replace(/"/g, '""') + '"';
    const csv = '\uFEFF' + [cols.map((c) => esc(c[1])).join(','), ...rows.map((r) => cols.map((c) => esc(r[c[0]])).join(','))].join('\r\n');
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' })); a.download = 'bao_cao_greeneye.csv'; a.click();
  }
  return (
    <>
      <label>Khoảng thời gian<select value={period} onChange={(e) => setPeriod(e.target.value)}><option value="7">7 ngày</option><option value="30">30 ngày</option><option value="all">Tất cả</option></select></label>
      <div className="profile-stats">{cards.map(([i, n, l]) => <div className="p-stat" key={l}><div className="p-stat-icon">{i}</div><div className="p-stat-num">{n}</div><div className="p-stat-label">{l}</div></div>)}</div>
      {rows.length === 0 ? <div className="alert info">Không có báo cáo trong khoảng này.</div> : (
        <>
          <Bars title="Báo cáo theo ngày" data={byDay} />
          <Bars title="Theo loại rác" data={count(rows, (r) => r.waste_category || 'Chưa phân loại')} />
          <Bars title="Theo trạng thái" data={count(rows, (r) => r.status)} />
          <button className="btn primary" onClick={exportCsv}>⬇️ Tải bảng dữ liệu (mở được bằng Excel)</button>
        </>
      )}
    </>
  );
}
export default function StatsPage() {
  return (<><Banner icon="📈" title="Thống kê & xuất báo cáo" sub="Số liệu tổng hợp, biểu đồ và tải bảng dữ liệu" /><RoleGate min="cleaner" area="thống kê"><Page /></RoleGate></>);
}
