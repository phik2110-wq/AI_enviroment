'use client';
import { useState } from 'react';
import Link from 'next/link';
import useMe from '@/components/useMe';
import { ROLE_LABELS } from '@/lib/util';

export default function Profile() {
  const me = useMe(); const [code, setCode] = useState(''); const [msg, setMsg] = useState('');
  if (me === undefined) return <p className="muted">Đang tải...</p>;
  if (!me) return <div className="card"><p>Bạn chưa đăng nhập.</p><Link className="btn" href="/login">Đăng nhập / Đăng ký</Link></div>;
  async function claim(e) {
    e.preventDefault();
    const d = await fetch('/api/claim-admin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) }).then((r) => r.json());
    setMsg(d.message); if (d.ok) setTimeout(() => location.reload(), 800);
  }
  async function logout() { await fetch('/api/logout', { method: 'POST' }); location.href = '/login'; }
  return (
    <>
      <div className="card">
        <h2>🏅 {me.user.display_name}</h2>
        <div className="row"><span>Vai trò</span><b>{ROLE_LABELS[me.user.role]}</b></div>
        <div className="row"><span>Điểm</span><b>{me.points} · {me.badge}</b></div>
        <button className="btn ghost" onClick={logout}>Đăng xuất</button>
      </div>
      <div className="card">
        <h3>📋 Báo cáo của tôi ({me.reports.length})</h3>
        {me.reports.length === 0 ? <p className="muted">Bạn chưa gửi báo cáo nào.</p> : me.reports.map((r) => (
          <div className="row" key={r.id}><span>#{r.code}</span><b>{r.status}</b></div>
        ))}
      </div>
      {me.user.role !== 'admin' && (
        <form className="card" onSubmit={claim}>
          <h3>Dành cho chủ hệ thống</h3>
          <label>Mã kích hoạt quản trị<input type="password" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          {msg && <p className="info">{msg}</p>}
          <button className="btn ghost">Kích hoạt</button>
        </form>
      )}
    </>
  );
}
