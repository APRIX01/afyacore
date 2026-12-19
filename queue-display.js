// AFYACORE waiting-room display. Shows queue numbers and rooms only, never patient names.
// The display token is kept in the URL fragment (never sent in requests as a URL) and passed in a header.
(() => {
  const $ = id => document.getElementById(id);
  const fromHash = new URLSearchParams(location.hash.slice(1)).get('t');
  if (fromHash) {
    try { sessionStorage.setItem('afycore-queue-token', fromHash); } catch {}
    history.replaceState(null, '', location.pathname);
  }
  let token = fromHash;
  if (!token) { try { token = sessionStorage.getItem('afycore-queue-token'); } catch {} }
  const status = text => { $('qdStatus').textContent = text; };
  const clock = () => { $('qdClock').textContent = new Intl.DateTimeFormat('en-KE', { hour: '2-digit', minute: '2-digit' }).format(new Date()); };
  const tile = (cls, number, sub) => {
    const el = document.createElement('div');
    el.className = cls;
    const strong = document.createElement('strong');
    strong.textContent = String(number);
    el.append(strong);
    if (sub) { const small = document.createElement('small'); small.textContent = sub; el.append(small); }
    return el;
  };
  let lastTop = null;
  async function load() {
    if (!token) { status('This display needs a link from an administrator (Settings → Waiting-room display).'); return; }
    try {
      const res = await fetch('/api/public/queue', { headers: { 'X-Queue-Token': token, Accept: 'application/json' }, cache: 'no-store', credentials: 'omit' });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { status(data.error || 'The queue could not be loaded.'); return; }
      $('qdFacility').textContent = data.facility || 'Waiting room';
      const serving = $('qdServing'), waiting = $('qdWaiting');
      serving.replaceChildren(...(data.nowServing || []).map((s, i) => tile('qd-now' + (i === 0 ? ' latest' : ''), s.number, s.room ? 'Go to ' + s.room : '')));
      if (!serving.children.length) serving.append(tile('qd-now empty', '—', 'No one called yet'));
      waiting.replaceChildren(...(data.waiting || []).slice(0, 24).map(n => tile('qd-next', n)));
      if (!waiting.children.length) { const p = document.createElement('p'); p.className = 'qd-empty'; p.textContent = 'No one is waiting.'; waiting.append(p); }
      const top = data.nowServing && data.nowServing[0] ? data.nowServing[0].number + '|' + data.nowServing[0].room : null;
      if (lastTop !== null && top !== lastTop) { serving.classList.remove('flash'); void serving.offsetWidth; serving.classList.add('flash'); }
      lastTop = top;
      status('Updated ' + (data.updated || ''));
    } catch {
      status('Connection lost. Retrying…');
    }
  }
  clock(); setInterval(clock, 15000);
  load(); setInterval(load, 10000);
})();
