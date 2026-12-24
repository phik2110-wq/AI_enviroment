'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { MeContext } from './useMe';
import AuthPage from './AuthPage';
import { badgeProgress } from '@/lib/util';

const ROLE_ICONS = { user: '👤', cleaner: '🧹', staff: '🛡️', admin: '👑' };
const ROLE_LABELS = { user: 'Người dân', cleaner: 'Đội dọn dẹp', staff: 'Nhân viên kiểm duyệt', admin: 'Quản trị viên' };
const ORDER = { user: 0, cleaner: 1, staff: 2, admin: 3 };
// [href, nhãn, vai trò tối thiểu]
const GROUPS = [
  ['👤 Người dân', 'Gửi báo cáo, hỏi AI, góp ý', 'green', [['/report', '📷  Gửi báo cáo', 'user'], ['/track', '🔎  Tra cứu báo cáo', 'user'], ['/chat', '💬  Chat với AI về các loại rác', 'user'], ['/feedback', '📝  Phản ánh & báo lỗi', 'user'], ['/profile', '🏅  Tài khoản & điểm của tôi', 'user']]],
  ['🧹 Đội dọn dẹp', 'Nhận và hoàn thành nhiệm vụ', 'amber', [['/cleanup', '🧹  Đội dọn dẹp nhận nhiệm vụ', 'cleaner'], ['/completed', '✅  Danh sách đã dọn', 'cleaner']]],
  ['📊 Theo dõi', 'Bản đồ, xếp hạng, số liệu', 'blue', [['/hotspots', '🗺️  Bản đồ điểm nóng', 'user'], ['/leaderboard', '🏆  Bảng xếp hạng tích điểm', 'user'], ['/stats', '📈  Thống kê & xuất Excel', 'cleaner']]],
  ['🛡️ Nhân viên', 'Kiểm duyệt và quản trị', 'gray', [['/spam', '🛡️  Báo cáo Spam & Xóa', 'staff'], ['/admin', '⚙️  Reset & Cài đặt AI', 'admin']]],
];

export default function Shell({ children }) {
  const path = usePathname();
  const [me, setMe] = useState(undefined);
  const [stats, setStats] = useState(null);
  const [open, setOpen] = useState(null); // null = chưa xác định (đang chọn theo cỡ màn hình)
  useEffect(() => {
    fetch('/api/me').then((r) => r.json()).then((d) => setMe(d.user ? d : null)).catch(() => setMe(null));
    fetch('/api/stats').then((r) => r.json()).then(setStats).catch(() => {});
  }, []);
  const isDesktop = () => window.matchMedia('(min-width: 901px)').matches;
  useEffect(() => { // máy tính: mặc định mở (nhớ lựa chọn); điện thoại: mặc định đóng
    if (isDesktop()) { let v = true; try { v = localStorage.getItem('ge_menu') !== 'closed'; } catch {} setOpen(v); } else setOpen(false);
  }, []);
  useEffect(() => { if (!isDesktop()) setOpen(false); }, [path]); // điện thoại: chọn mục xong tự đóng menu
  function toggle() {
    const next = !open; setOpen(next);
    if (isDesktop()) { try { localStorage.setItem('ge_menu', next ? 'open' : 'closed'); } catch {} }
  }

  const user = me?.user;
  const [pct, missing, next] = badgeProgress(me?.points || 0);
  async function logout() { await fetch('/api/logout', { method: 'POST' }); location.href = '/'; }

  return (
    <MeContext.Provider value={me}>
      <button className="menu-toggle" onClick={toggle} aria-label={open ? 'Đóng menu' : 'Mở menu'} title={open ? 'Đóng menu' : 'Mở menu'}>{open ? '‹' : '›'}</button>
      {open && <div className="overlay" onClick={() => setOpen(false)} />}
      <div className={'shell' + (open === false ? ' collapsed' : '')}>
        <aside className={'sidebar' + (open ? ' open' : '')}>
          <div className="sidebar-brand">
            <div className="sidebar-brand-row">
              <img className="sidebar-logo-img" src="/logo.png" alt="Urban GreenEye AI" onError={(e) => { const t = e.currentTarget; if (!t.dataset.fb) { t.dataset.fb = '1'; t.src = 'https://raw.githubusercontent.com/phik2110-wq/AI_enviroment/main/logo.png'; } else { const d = document.createElement('div'); d.className = 'sidebar-logo'; d.textContent = 'UG'; t.replaceWith(d); } }} />
              <div><div className="sidebar-brand-title">Urban GreenEye AI</div><div className="sidebar-brand-sub">Mắt Xanh Đô Thị</div></div>
            </div>
          </div>
          <div className="sidebar-live"><span className="sidebar-live-dot" />Hệ thống AI đang hoạt động</div>
          {user ? (
            <>
              <div className="sidebar-user-card">
                <div className="sidebar-user-name">👤 {user.display_name}</div>
                <div className="sidebar-user-meta">⭐ {(me.points || 0).toLocaleString('vi-VN')} điểm • {me.badge}</div>
                {user.role !== 'user' && <div className="sidebar-user-role">{ROLE_ICONS[user.role]} {ROLE_LABELS[user.role]}</div>}
                <div className="mini-bar"><div className="mini-bar-fill" style={{ width: pct + '%' }} /></div>
                <div className="mini-bar-text">{next ? `Còn ${missing} điểm → ${next}` : 'Đã đạt danh hiệu cao nhất'}</div>
              </div>
              <button className="nav-btn" onClick={logout}>🚪 Đăng xuất</button>
              {GROUPS.map(([title, sub, accent, all]) => { const items = all.filter(([, , m]) => ORDER[user.role] >= ORDER[m]); return items.length === 0 ? null : (
                <div className="nav-group" key={title}>
                  <div className={`grp-head grp-${accent}`}>{title}</div>
                  <div className="sidebar-group-sub">{sub}</div>
                  {items.map(([href, label]) => (
                    <Link key={href} href={href} className={'nav-btn' + (path === href ? ' active' : '')}>{label}</Link>
                  ))}
                </div>
              ); })}
            </>
          ) : me === null ? <div className="alert info">Đăng nhập hoặc đăng ký để sử dụng các chức năng.</div> : null}
          <div className="sidebar-footer">
            <div className="sidebar-footer-title">🌱 Urban GreenEye AI</div>
            <div className="sidebar-footer-ver">Phiên bản web 1.0 • Vercel</div>
            <div className="sidebar-footer-line" />
            <div>© 2026 Urban GreenEye AI. Bảo lưu mọi quyền.</div>
            <div className="sidebar-footer-tag">Clean City • Green Future</div>
          </div>
        </aside>
        <div className="main">
          <div className="hero">
            <h1>🌱 Urban GreenEye AI</h1>
            <p>Clean City • Green Future — AI tự động phát hiện và xử lý phản ánh rác thải.</p>
          </div>
          {stats && (
            <div className="stats-grid">
              {[['📋', stats.total, 'Tổng báo cáo'], ['🤖', stats.approved, 'AI xác nhận'], ['⏳', stats.pending, 'Đang xử lý'], ['🧹', stats.cleaned, 'Đã dọn']].map(([i, n, l]) => (
                <div className="stat-card" key={l}><div className="stat-icon">{i}</div><div className="stat-number">{n}</div><div className="stat-label">{l}</div></div>
              ))}
            </div>
          )}
          {me === undefined ? <p>Đang tải...</p> : me ? children : <AuthPage />}
        </div>
      </div>
    </MeContext.Provider>
  );
}
