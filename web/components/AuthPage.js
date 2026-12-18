'use client';
import { useState } from 'react';

export default function AuthPage() {
  const [mode, setMode] = useState('login');
  const [f, setF] = useState({ username: '', password: '', confirm: '' });
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault(); setBusy(true); setMsg('');
    const res = await fetch(`/api/${mode}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(f) });
    const d = await res.json().catch(() => ({}));
    if (d.ok) location.href = '/report'; else { setMsg(d.message || 'Có lỗi xảy ra.'); setBusy(false); }
  }
  return (
    <>
      <div className="auth-hero">
        <div className="auth-hero-icon">🌍</div>
        <div className="auth-hero-title">Chào mừng đến Urban GreenEye</div>
        <div className="auth-hero-sub">Cùng nhau giữ thành phố sạch đẹp. Đăng nhập để gửi báo cáo, tích điểm và lên bảng xếp hạng.</div>
        <div className="feature-row">
          <div className="feature"><span>📷</span>Gửi báo cáo</div>
          <div className="feature"><span>⭐</span>Tích điểm</div>
          <div className="feature"><span>🏆</span>Xếp hạng</div>
        </div>
      </div>
      <div className="tabs">
        <button type="button" className={mode === 'login' ? 'on' : ''} onClick={() => setMode('login')}>🔑 Đăng nhập</button>
        <button type="button" className={mode === 'register' ? 'on' : ''} onClick={() => setMode('register')}>📝 Đăng ký</button>
      </div>
      <form className="box" onSubmit={submit}>
        <label>Tên đăng nhập<input value={f.username} onChange={set('username')} autoComplete="username" required /></label>
        <label>Mật khẩu<input type="password" value={f.password} onChange={set('password')} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required /></label>
        {mode === 'register' && <label>Nhập lại mật khẩu<input type="password" value={f.confirm} onChange={set('confirm')} autoComplete="new-password" required /></label>}
        {msg && <div className="alert err">{msg}</div>}
        <button className="btn primary" disabled={busy}>{busy ? 'Đang xử lý...' : mode === 'login' ? 'Đăng nhập' : 'Tạo tài khoản'}</button>
      </form>
    </>
  );
}
