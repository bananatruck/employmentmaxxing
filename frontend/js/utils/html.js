const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);

/** Links come from other people's lists, so only web addresses are let through. */
export const link = (url) => (/^https?:\/\//i.test(url ?? '') ? esc(url) : '');

export const LEVELS = { intern: 'Internship', 'co-op': 'Co-op', new_grad: 'New grad', full_time: 'Full-time, 0 to 2 years' };

/** "2026-12-02" is a day, not a moment: reading it as UTC would show the day before in the US. */
export function day(iso) {
  if (!iso) return 'date not given';
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

let timer;
export function toast(text) {
  const box = document.getElementById('toast');
  box.textContent = text;
  box.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => { box.hidden = true; }, 5000);
}
