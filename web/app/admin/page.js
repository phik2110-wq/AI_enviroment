'use client';
import { useCallback, useEffect, useState } from 'react';
import Banner from '@/components/Banner';
import RoleGate from '@/components/RoleGate';
import { api } from '@/lib/client';
import { fmtVN, ROLE_LABELS } from '@/lib/util';

function Feedbacks({ act }) {
  const [d, setD] = useState(null); const [onlyNew, setOnlyNew] = useState(true);
  useEffect(() => { api('/api/manage/feedback').then(setD); }, []);
  async function run(body) { await act(body); setD(await api('/api/manage/feedback')); }
  if (!d) return <p className="muted">Đang tải phản ánh...</p>;
  if (d.missing) return <div className="alert info">Chưa có bảng <code>feedbacks</code>. Hãy chạy file <code>feedbacks_schema.sql</code> trong Supabase SQL Editor.</div>;
  const items = d.items || [], newCount = items.filter((r) => r.status === 'Mới').length;
  const shown = onlyNew ? items.filter((r) => r.status === 'Mới') : items;
  return (
    <>
      <div className="muted">Tổng {items.length} phản ánh gần nhất • {newCount} phản ánh mới.</div>
      <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto', margin: 0 }} checked={onlyNew} onChange={(e) => setOnlyNew(e.target.checked)} /> Chỉ hiện phản ánh mới</label>
      {shown.length === 0 ? <div className="alert ok">Không có phản ánh nào cần xử lý.</div> : shown.map((r) => (
        <div className="cleanup-report-card" key={r.id}>
          <b>{r.category}</b> • {r.status}
          <div className="small">👤 {r.sender_name || 'Ẩn danh'} • 🕒 {fmtVN(r.created_at)}{r.page_name ? ` • 📍 ${r.page_name}` : ''}</div>
          <p style={{ whiteSpace: 'pre-wrap' }}>{r.message}</p>
          {r.contact && <div className="small">📞 Liên hệ: {r.contact}</div>}
          {r.image_path && <img className="preview" src={r.image_url} alt="Ảnh đính kèm" />}
          <div className="cols2">
            {r.status === 'Mới' ? <button className="btn primary" onClick={() => run({ action: 'fb_done', id: r.id })}>✅ Đã xử lý</button> : <span />}
            <button className="btn ghost" onClick={() => confirm('Xóa phản ánh này?') && run({ action: 'fb_delete', id: r.id })}>🗑️ Xóa</button>
          </div>
        </div>
      ))}
    </>
  );
}

const ICONS = { user: '👤', cleaner: '🧹', staff: '🛡️', admin: '👑' };

function Page() {
  const [d, setD] = useState(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [role, setRole] = useState({ username: '', role: 'cleaner' });
  const [acc, setAcc] = useState({ username: '', password: '' }); const [reset, setReset] = useState('');
  const load = useCallback(async () => setD(await api('/api/manage/admin')), []);
  useEffect(() => { load(); }, [load]);
  async function act(body) { setBusy(true); const r = await api('/api/manage/action', body); setMsg(r.message || ''); await load(); setBusy(false); return r; }
  if (!d) return <p>Đang tải...</p>;
  if (d.message) return <div className="alert err">{d.message}</div>;

  return (
    <>
      <div className="alert ok">👑 Bạn đang đăng nhập bằng quyền quản trị viên</div>
      {msg && <div className="alert info">{msg}</div>}{busy && <div className="muted">Đang xử lý...</div>}
      <div className={'alert ' + (d.aiOk ? 'ok' : 'err')}>{d.aiOk ? '🟢 Cloudflare Workers AI đã được cấu hình.' : '🔴 Chưa có CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_AUTH_TOKEN.'}</div>

      <h2>🤖 Model AI Vision</h2>
      <div className="box"><code>Model: @cf/meta/llama-3.2-11b-vision-instruct</code></div>
      <h2>🔐 Xác nhận model Cloudflare</h2>
      <button className="btn ghost" onClick={() => act({ action: 'agree' })}>Tôi đã đọc và đồng ý điều khoản model → gửi agree</button>

      <h2>⏳ Báo cáo đang chờ AI phân tích</h2>
      <div className="muted">{d.waiting.length} báo cáo đang chờ.</div>
      {d.waiting.slice(0, 10).map((r) => <div className="small" key={r.id}>• #{r.code} · gửi {fmtVN(r.created_at)}</div>)}
      {d.waiting.length > 0 && <button className="btn ghost" onClick={() => act({ action: 'retry', from: 'Đang xử lý' })}>🤖 Phân tích ngay các báo cáo đang chờ (tối đa 5)</button>}

      <h2>🔄 Báo cáo lỗi AI</h2>
      {d.errors.length === 0 ? <div className="alert ok">Không có báo cáo lỗi AI.</div> : (
        <>
          <button className="btn ghost" onClick={() => act({ action: 'retry', from: 'Lỗi AI' })}>🤖 Phân tích lại tất cả báo cáo lỗi (tối đa 5)</button>
          {d.errors.map((r) => (
            <div className="box" key={r.id}><div><b>#{r.code}</b></div><div className="alert err">{r.ai_error || 'Lỗi không xác định.'}</div>
              <button className="btn ghost" onClick={() => act({ action: 'retry', id: r.id })}>🤖 Phân tích lại</button></div>
          ))}
        </>
      )}

      <h2>🔑 Phân quyền nhân sự</h2>
      <div className="muted">Cấp vai trò cho từng tài khoản. Người dân chỉ cần có tài khoản, không cần cấp gì thêm.</div>
      {d.staff.length ? d.staff.map((s) => <div className="small" key={s.username}>{ICONS[s.role]} <b>{s.display_name}</b> (@{s.username}) • {ROLE_LABELS[s.role]}</div>) : <div className="small">Chưa có nhân sự nào ngoài người dân.</div>}
      <form className="box" onSubmit={(e) => { e.preventDefault(); act({ action: 'set_role', ...role }); }}>
        <label>Tên đăng nhập cần cấp quyền<input value={role.username} onChange={(e) => setRole({ ...role, username: e.target.value })} /></label>
        <label>Vai trò<select value={role.role} onChange={(e) => setRole({ ...role, role: e.target.value })}>{Object.keys(ICONS).map((k) => <option key={k} value={k}>{ICONS[k]} {ROLE_LABELS[k]}</option>)}</select></label>
        <button className="btn primary">💾 Lưu vai trò</button>
      </form>
      <div className="muted">Đội dọn dẹp: nhận và hoàn thành nhiệm vụ, xem thống kê. Nhân viên kiểm duyệt: thêm xử lý báo cáo Spam/xem lại. Quản trị viên: toàn quyền.</div>

      <h2>👥 Quản lý tài khoản</h2>
      <div className="muted">{d.accounts.length} tài khoản gần nhất. Người quên mật khẩu sẽ nhờ quản trị viên đặt lại ở đây.</div>
      {d.accounts.slice(0, 15).map((a) => <div className="small" key={a.username}>👤 {a.display_name} (@{a.username}) • tạo {fmtVN(a.created_at)}{a.is_active === false ? ' 🔒 đã khóa' : ''}</div>)}
      <div className="box">
        <label>Tên đăng nhập cần xử lý<input value={acc.username} onChange={(e) => setAcc({ ...acc, username: e.target.value })} /></label>
        <label>Mật khẩu tạm thời mới (để đặt lại)<input type="password" value={acc.password} onChange={(e) => setAcc({ ...acc, password: e.target.value })} /></label>
        <div className="cols3">
          <button className="btn primary" onClick={() => act({ action: 'reset_password', ...acc })}>🔑 Đặt lại</button>
          <button className="btn ghost" onClick={() => act({ action: 'set_active', username: acc.username, active: false })}>🔒 Khóa</button>
          <button className="btn ghost" onClick={() => act({ action: 'set_active', username: acc.username, active: true })}>🔓 Mở khóa</button>
        </div>
      </div>

      <h2>📜 Nhật ký thao tác</h2>
      {d.audit.length === 0 ? <div className="small">Chưa có thao tác nào được ghi lại.</div> : d.audit.map((r) => (
        <div className="small" key={r.id}>🕒 {fmtVN(r.created_at)} • 👤 {r.actor} • <b>{r.action}</b> {r.target || ''} {r.detail || ''}</div>
      ))}

      <h2>📨 Phản ánh & báo lỗi từ người dùng</h2>
      <Feedbacks act={act} />

      <h2>📊 Thống kê</h2><div>Tổng số bản ghi: <b>{d.total}</b></div>

      <h2>⚠️ Reset database</h2>
      <div className="muted">Thao tác này xóa toàn bộ báo cáo, ảnh và điểm thưởng, không thể khôi phục.</div>
      <label>Gõ chữ RESET để xác nhận<input value={reset} onChange={(e) => setReset(e.target.value)} /></label>
      <button className="btn danger" disabled={reset.trim() !== 'RESET'} onClick={async () => { const r = await act({ action: 'reset_db', confirm: reset.trim() }); if (r.ok) setReset(''); }}>🗑️ RESET TOÀN BỘ DATABASE</button>
    </>
  );
}
export default function AdminPage() {
  return (<><Banner icon="⚙️" title="Reset & Cài đặt AI" sub="Quản trị hệ thống, phân quyền và nhật ký" /><RoleGate min="admin" area="quản trị"><Page /></RoleGate></>);
}
