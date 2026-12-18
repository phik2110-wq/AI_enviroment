'use client';
import { useState } from 'react';
import useMe from '@/components/useMe';
import Banner from '@/components/Banner';
import { BADGES, badgeProgress } from '@/lib/util';

const ROLE_ICONS = { user: '👤', cleaner: '🧹', staff: '🛡️', admin: '👑' };
const ROLE_LABELS = { user: 'Người dân', cleaner: 'Đội dọn dẹp', staff: 'Nhân viên kiểm duyệt', admin: 'Quản trị viên' };
const PILL = { 'Đã dọn': ['pill-ok', '✅'], 'Đã duyệt': ['pill-work', '🤖'], 'Đang dọn': ['pill-work', '🚧'], 'Chờ xác minh dọn': ['pill-work', '🕵️'], 'Spam/Từ chối': ['pill-bad', '❌'], 'Đang xử lý': ['pill-wait', '⏳'], 'Cần xem lại': ['pill-wait', '🔎'], 'Lỗi AI': ['pill-bad', '⚠️'] };
const fmt = (s) => (s ? new Date(s).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : 'Chưa rõ');

export default function Profile() {
  const me = useMe(); const [code, setCode] = useState(''); const [msg, setMsg] = useState('');
  if (!me) return null;
  const { user, points, reports } = me;
  const [pct, missing, next] = badgeProgress(points);
  const valid = reports.filter((r) => ['Đã duyệt', 'Đang dọn', 'Chờ xác minh dọn', 'Đã dọn'].includes(r.status)).length;
  async function claim(e) {
    e.preventDefault();
    const d = await fetch('/api/claim-admin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) }).then((r) => r.json());
    setMsg(d.message); if (d.ok) setTimeout(() => location.reload(), 800);
  }
  return (
    <>
      <Banner icon="🏅" title="Tài khoản & điểm của tôi" />
      <div className="profile-hero">
        <div className="profile-avatar">{(user.display_name[0] || '?').toUpperCase()}</div>
        <div>
          <div className="profile-name">{user.display_name}</div>
          <div className="profile-user">@{user.username}</div>
          <span className="profile-badge">{me.badge}</span>
          {user.role !== 'user' && <> <span className="profile-badge profile-role">{ROLE_ICONS[user.role]} {ROLE_LABELS[user.role]}</span></>}
        </div>
      </div>
      <div className="profile-stats">
        {[['⭐', points.toLocaleString('vi-VN'), 'Tổng điểm'], ['✅', valid, 'Báo cáo hợp lệ'], ['📋', reports.length, 'Tổng đã gửi']].map(([i, n, l]) => (
          <div className="p-stat" key={l}><div className="p-stat-icon">{i}</div><div className="p-stat-num">{n}</div><div className="p-stat-label">{l}</div></div>
        ))}
      </div>
      <div className="profile-card">
        <div className="profile-card-title">🎯 Tiến độ danh hiệu</div>
        <div className="profile-progress-bar"><div className="profile-progress-fill" style={{ width: pct + '%' }} /></div>
        <div className="profile-progress-text">{next ? <>Còn <b>{missing}</b> điểm để đạt <b>{next}</b></> : 'Bạn đã đạt danh hiệu cao nhất 💎'}</div>
        <div className="badge-row">{BADGES.map(([need, icon, label]) => (
          <div key={label} className={'badge-chip' + (points >= need ? ' done' : '')}><span className="badge-chip-icon">{icon}</span>{label}<br />{need}+ điểm</div>
        ))}</div>
      </div>
      <div className="profile-card">
        <div className="profile-card-title">📖 Cách tính điểm</div>
        <ul className="rule-list"><li>Mỗi báo cáo hợp lệ được duyệt: <b>+5 điểm</b></li><li>Tối đa <b>10 báo cáo</b> được tính điểm mỗi ngày</li></ul>
      </div>
      <div className="profile-card">
        <div className="profile-card-title">📋 Báo cáo của tôi ({reports.length})</div>
        {reports.length === 0 ? <div className="alert info">Bạn chưa gửi báo cáo nào.</div> : reports.slice(0, 30).map((r) => {
          const [css, icon] = PILL[r.status] || ['pill-wait', '•'];
          return (
            <div className="report-item" key={r.id}>
              <div className="report-item-main"><div className="report-item-code">📋 #{r.code}</div>
                <div className="report-item-meta">🕒 {fmt(r.created_at)} • 📍 {r.location || 'Chưa có vị trí'}</div></div>
              <span className={'pill ' + css}>{icon} {r.status}</span>
            </div>
          );
        })}
      </div>
      {user.role !== 'admin' && (
        <form className="box" onSubmit={claim}>
          <h3>🔐 Dành cho chủ hệ thống</h3>
          <label>Mã kích hoạt quản trị<input type="password" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          {msg && <div className="alert info">{msg}</div>}
          <button className="btn primary">Kích hoạt</button>
        </form>
      )}
    </>
  );
}
