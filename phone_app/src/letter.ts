// An email Baxi wrote, found inside a chat message.
export type Letter = { to: string; subject: string; body: string; address: string; sources: { url: string; title: string }[]; blanks: string[] };

/** An email draft in a chat, as letter() in pi/baxi/phone_app.py writes it, or null for ordinary words. */
export function letterOf(text: string): Letter | null {
  const m = /^✉ (.*)\n(.*)\n\n([\s\S]+)$/.exec(text);
  if (!m) return null;
  const lines = m[3].split('\n'), sources: Letter['sources'] = [];
  let address = '';
  for (;;) {
    const last = /^(📮|🔗) (\S+) ?(.*)$/u.exec(lines[lines.length - 1] ?? '');
    if (!last) break;
    if (last[1] === '📮') address = last[2];
    else if (/^https?:\/\//.test(last[2])) sources.unshift({ url: last[2], title: last[3] || last[2] });
    lines.pop();
  }
  const body = lines.join('\n').trim();
  const blanks = [...new Set((`${m[2]}\n${body}`.match(/\[[^\]\n]+\]/g) ?? []).map((x) => x.slice(1, -1).trim()))];
  return { to: m[1], subject: m[2], body, address, sources, blanks };
}

/** Opens a new email with the draft in it. Nothing is sent until the person presses Send there. */
export const mailto = (l: Letter) =>
  `mailto:${encodeURIComponent(l.address).replace('%40', '@')}?subject=${encodeURIComponent(l.subject)}&body=${encodeURIComponent(l.body.replace(/\r?\n/g, '\r\n'))}`;
