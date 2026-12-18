'use client';
import { useState } from 'react';
import dynamic from 'next/dynamic';
import useMe from '@/components/useMe';
import RoleGate from '@/components/RoleGate';
import Banner from '@/components/Banner';
import useReports from '@/components/useReports';
import { api, shrink } from '@/lib/client';
import { fmtVN, mapsLink, waitLabel, taskSort, parseJson } from '@/lib/util';

const TaskMap = dynamic(() => import('@/components/TaskMap'), { ssr: false });

function Detail({ r }) {
  const ai = parseJson(r.ai_raw_json);
  if (!r.ai_raw_json) return null;
  const vol = r.waste_volume || ai.volume_level, eq = r.equipment || ai.needed_equipment;
  return (
    <div>
      <div>🗑️ <b>Loại rác:</b> {ai.waste_type || 'Chưa xác định'}</div>
      <div>⚠️ <b>Mức độ:</b> {ai.severity || 'Chưa xác định'}</div>
      {ai.urgency && <div>🚨 <b>Khẩn cấp:</b> {ai.urgency}</div>}
      {vol && <div>📦 <b>Khối lượng (AI ước lượng):</b> {vol}</div>}
      {eq && <div>🧰 <b>Nên mang theo:</b> {eq}</div>}
      <div>🚚 <b>Phương án:</b> {ai.dispatch_plan || 'AI chưa đề xuất'}</div>
    </div>
  );
}

function Active({ r, team, onDone, flash }) {
  const [file, setFile] = useState(null); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  async function finish() {
    if (!file) return setErr('Cần tải ảnh sau khi dọn.');
    setBusy(true); setErr('');
    try {
      const fd = new FormData(); fd.set('id', r.id); fd.set('note', note); fd.set('image', await shrink(file), 'after.jpg');
      const d = await fetch('/api/manage/cleanup', { method: 'POST', body: fd }).then((x) => x.json());
      if (d.ok) { flash({ k: d.kind, t: d.message }); onDone(); } else setErr(d.message);
    } catch { setErr('Không xử lý được ảnh này, hãy thử ảnh khác.'); }
    setBusy(false);
  }
  return (
    <div className="cleanup-report-card">
      <div className="cleanup-report-head"><span>🧹 BÁO CÁO #{r.code}</span><span className="cleanup-status-pill active">ĐANG DỌN</span></div>
      <div className="muted">🕒 Gửi lúc {fmtVN(r.created_at)} • 👷 Đội phụ trách: {r.assigned_team || 'Chưa xác định'} • 📍 {r.location || 'Chưa có vị trí'}</div>
      {r.cleanup_review_note && <div className="alert err">❌ Nhân viên trả về: {r.cleanup_review_note}. Hãy dọn lại và chụp ảnh mới.</div>}
      <div className="alert info">{waitLabel(r)} • Hãy dọn nhanh nhất có thể.</div>
      {mapsLink(r) && <a className="btn ghost" href={mapsLink(r)} target="_blank" rel="noreferrer">🧭 Chỉ đường (Google Maps)</a>}
      <div className="cols2">
        <div><b>📷 Ảnh hiện trường</b><img className="preview" src={r.image_url} alt="Ảnh trước khi dọn" /></div>
        <div>
          <b>📤 Ảnh sau khi dọn</b>
          <input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          <label>📝 Ghi chú hoàn thành<textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ví dụ: Đã thu gom toàn bộ rác và vệ sinh khu vực." /></label>
          {err && <div className="alert err">{err}</div>}
          <button className="btn primary" disabled={busy} onClick={finish}>{busy ? 'AI đang kiểm tra ảnh sau dọn...' : '✅ Xác nhận đã dọn xong'}</button>
        </div>
      </div>
      <h4>📍 Vị trí nhiệm vụ</h4><TaskMap lat={r.latitude} lng={r.longitude} />
    </div>
  );
}

function Page() {
  const me = useMe();
  const [team, setTeam] = useState(me.user.display_name);
  const [flash, setFlash] = useState(null); const [msg, setMsg] = useState('');
  const [approved, loadA] = useReports('Đã duyệt'), [active, loadD] = useReports('Đang dọn'), [pending, loadP] = useReports('Chờ xác minh dọn');
  const reload = () => { loadA(); loadD(); loadP(); };
  async function act(body) { const d = await api('/api/manage/action', body); setMsg(d.message || ''); reload(); }
  const tasks = (approved || []).slice().sort(taskSort);
  const mine = (active || []).slice().sort(taskSort);
  return (
    <>
      <Banner icon="🧹" title="Đội dọn dẹp nhận nhiệm vụ" sub="Nhận nhiệm vụ, dọn xong chụp ảnh để AI xác minh" />
      {flash && <div className={'alert ' + (flash.k === 'success' ? 'ok' : 'info')}>{flash.t}</div>}
      {msg && <div className="alert info">{msg}</div>}
      <div className="box"><label>Tên đội / thành viên<input value={team} onChange={(e) => setTeam(e.target.value)} placeholder="Ví dụ: Đội Môi Trường A3" /></label></div>

      <h2>📌 Nhiệm vụ chờ nhận</h2>
      <div className="muted">{tasks.length} nhiệm vụ đang chờ đội dọn dẹp nhận (xếp theo mức khẩn cấp và khối lượng).</div>
      {approved === null ? <p>Đang tải...</p> : tasks.length === 0 ? <div className="alert info">Hiện chưa có nhiệm vụ mới đang chờ nhận.</div> : tasks.map((r) => (
        <div className="cleanup-report-card" key={r.id}>
          <div className="cleanup-report-head"><span>📋 BÁO CÁO #{r.code}</span><span className="cleanup-status-pill">CHỜ NHẬN</span></div>
          <div className="cols2">
            <div>
              <div>🕒 <b>Gửi lúc</b><br />{fmtVN(r.created_at)}</div>
              <div className="muted">{waitLabel(r)} • Nhận sớm, dọn nhanh nhất có thể.</div>
              <div>📍 <b>Địa điểm</b><br />{r.location || 'Chưa có địa chỉ'}</div>
              <div>📝 <b>Nội dung</b><br />{r.description || 'Không có mô tả'}</div>
              <Detail r={r} />
              {mapsLink(r) && <a className="btn ghost" href={mapsLink(r)} target="_blank" rel="noreferrer">🧭 Chỉ đường (Google Maps)</a>}
              <button className="btn primary" onClick={() => act({ action: 'claim', id: r.id, team })}>📌 Nhận nhiệm vụ</button>
              <button className="btn ghost" onClick={() => act({ action: 'not_waste', id: r.id })}>🚫 Không phải rác (AI nhận nhầm)</button>
            </div>
            <div><img className="preview" src={r.image_url} alt="Ảnh hiện trường" /></div>
          </div>
          <h4>📍 Vị trí trên bản đồ</h4><TaskMap lat={r.latitude} lng={r.longitude} />
        </div>
      ))}

      {pending && pending.length > 0 && (
        <>
          <h2>🧐 Đã gửi, chờ nhân viên xác minh</h2>
          <div className="muted">Các nhiệm vụ này chỉ được tính hoàn thành sau khi nhân viên xác nhận.</div>
          {pending.map((r) => <div className="muted" key={r.id}>📋 #{r.code} • 👷 {r.assigned_team || 'Chưa rõ'} • 📍 {r.location || ''}</div>)}
        </>
      )}

      <h2>🧹 Báo cáo sau dọn dẹp</h2>
      <div className="muted">Chụp ảnh khu vực SAU khi dọn. AI sẽ so với ảnh ban đầu; ảnh rõ ràng, đúng nơi thì được duyệt ngay.</div>
      {active === null ? <p>Đang tải...</p> : mine.length === 0 ? <div className="alert info">Chưa có nhiệm vụ đang dọn. Hãy bấm &apos;Nhận nhiệm vụ&apos; ở phía trên.</div> : (
        <>
          <div className="alert ok">Bạn đang có {mine.length} nhiệm vụ cần hoàn thành.</div>
          {mine.map((r) => <Active key={r.id} r={r} team={team} onDone={reload} flash={setFlash} />)}
        </>
      )}
    </>
  );
}
export default function CleanupPage() { return <RoleGate min="cleaner" area="đội dọn dẹp"><Page /></RoleGate>; }
