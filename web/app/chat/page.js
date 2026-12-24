'use client';
import { useEffect, useRef, useState } from 'react';
import Banner from '@/components/Banner';
import { api } from '@/lib/client';
import { miniMd } from '@/lib/md';

const GREETING = 'Xin chào! 👋 Mình là **Trợ lý Mắt Xanh**. Bạn có thể hỏi mình về cách phân loại và xử lý các loại rác như nhựa, giấy, pin, rác điện tử, rác hữu cơ...';
const SUGGEST = ['Pin cũ bỏ ở đâu?', 'Hộp xốp đựng đồ ăn có tái chế được không?', 'Cách phân loại rác tại nhà?', 'Dầu ăn thừa xử lý thế nào?'];

export default function ChatPage() {
  const [msgs, setMsgs] = useState([]); const [text, setText] = useState('');
  const [busy, setBusy] = useState(false); const [warn, setWarn] = useState(''); const [locked, setLocked] = useState('');
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [msgs, busy]);

  async function send(q) {
    q = (q ?? text).trim();
    if (!q || busy) return;
    setWarn(''); setBusy(true); setText('');
    const history = msgs.filter((m) => !m.blocked).map(({ role, content }) => ({ role, content }));
    setMsgs((m) => [...m, { role: 'user', content: q }]);
    const d = await api('/api/chat', { text: q, history });
    if (d.locked) setLocked(d.message);
    else if (!d.ok) { setWarn(d.message || 'Có lỗi xảy ra.'); setMsgs((m) => m.slice(0, -1)); setText(q); }
    else setMsgs((m) => {
      const mm = m.slice();
      if (d.blocked) mm[mm.length - 1] = { role: 'user', content: '⚠️ (Tin nhắn không phù hợp hoặc ngoài chủ đề)', blocked: true };
      return [...mm, { role: 'assistant', content: d.reply, blocked: !!d.blocked }];
    });
    setBusy(false);
  }
  return (
    <>
      <Banner icon="💬" title="Chat với AI về các loại rác" sub="Hỏi nhanh về cách phân loại, xử lý và tái chế rác thải. Trợ lý chỉ trả lời về chủ đề rác thải" />
      {locked ? <div className="alert err">{locked}</div> : (
        <div className="box">
          <div style={{ textAlign: 'right' }}>{msgs.length > 0 && <button className="btn ghost" style={{ width: 'auto', display: 'inline-block', margin: 0, padding: '8px 14px' }} onClick={() => setMsgs([])}>🧹 Xóa chat</button>}</div>
          {msgs.length === 0 && (<><b>Gợi ý nhanh:</b><div className="chips">{SUGGEST.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div></>)}
          <div className="chat-list">
            <div className="chat-row bot"><span className="chat-av">🌱</span><div className="bubble" dangerouslySetInnerHTML={{ __html: miniMd(GREETING) }} /></div>
            {msgs.map((m, i) => (
              <div key={i} className={'chat-row ' + (m.role === 'user' ? 'me' : 'bot')}>
                <span className="chat-av">{m.role === 'user' ? '🧑' : '🌱'}</span>
                <div className="bubble" dangerouslySetInnerHTML={{ __html: miniMd(m.content) }} />
              </div>
            ))}
            {busy && <div className="chat-row bot"><span className="chat-av">🌱</span><div className="bubble muted">AI đang trả lời...</div></div>}
            <div ref={end} />
          </div>
          {warn && <div className="alert err">{warn}</div>}
          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(); }}>
            <input value={text} onChange={(e) => setText(e.target.value)} maxLength={400} placeholder="Nhập câu hỏi về rác thải..." />
            <button className="btn primary" disabled={busy || !text.trim()}>Gửi</button>
          </form>
        </div>
      )}
    </>
  );
}
