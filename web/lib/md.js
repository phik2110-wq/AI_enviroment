// Hiển thị markdown rất nhẹ (đậm, nghiêng, gạch đầu dòng). Escape HTML trước nên an toàn.
export function miniMd(text) {
  const esc = String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|[\s(])\*(?!\s)(.+?)\*(?=[\s).,!?]|$)/g, '$1<i>$2</i>');
  const out = []; let list = false;
  for (const line of esc.split('\n')) {
    const m = line.match(/^\s*[-•*]\s+(.*)$/);
    if (m) { if (!list) { out.push('<ul>'); list = true; } out.push('<li>' + inline(m[1]) + '</li>'); }
    else { if (list) { out.push('</ul>'); list = false; } out.push(line.trim() ? '<p>' + inline(line) + '</p>' : ''); }
  }
  if (list) out.push('</ul>');
  return out.join('');
}
