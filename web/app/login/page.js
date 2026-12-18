'use client';
import { useState } from 'react';

export default function LoginPage() {
  const [mode, setMode] = useState('login');
  const [f, setF] = useState({ username: '', password: '', confirm: '' });
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault(); setBusy(true); setMsg('');
    const res = await fetch(`/api/${mode === 'login' ? 'login' : 'register'}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(f) });
    const d = await res.json().catch(() => ({}));
    if (d.ok) location.href = '/report'; else { setMsg(d.message || 'Có lỗi xảy ra.'); setBusy(false); }
  }
  return (
    <div className="card narrow">
      <h2>{mode === 'login' ? '🔐 Đăng nhập' : '✨ Tạo tài khoản'}</h2>
      <div className="tabs">
        <button className={mode === 'login' ? 'on' : ''} onClick={() => setMode('login')} type="button">Đăng nhập</button>
        <button className={mode === 'register' ? 'on' : ''} onClick={() => setMode('register')} type="button">Đăng ký</button>
      </div>
      <form onSubmit={submit}>
        <label>Tên đăng nhập<input value={f.username} onChange={set('username')} autoComplete="username" required /></label>
        <label>Mật khẩu<input type="password" value={f.password} onChange={set('password')} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required /></label>
        {mode === 'register' && <label>Nhập lại mật khẩu<input type="password" value={f.confirm} onChange={set('confirm')} autoComplete="new-password" required /></label>}
        {msg && <p className="err">{msg}</p>}
        <button className="btn" disabled={busy}>{busy ? 'Đang xử lý...' : mode === 'login' ? 'Đăng nhập' : 'Tạo tài khoản'}</button>
      </form>
    </div>
  );
}
