// Kali lab controls. External file because the site's CSP is script-src 'self'
// (inline <script> blocks are blocked).
(() => {
  const root = document.getElementById('lab');
  if (!root) return;

  const csrf = root.dataset.csrf;
  const frame = document.getElementById('vm-frame');
  const statusEl = document.getElementById('vm-status');
  const btn = {
    launch: document.getElementById('vm-launch'),
    leave: document.getElementById('vm-leave'),
    reset: document.getElementById('vm-reset'),
    full: document.getElementById('vm-full'),
  };
  const LABELS = { none: 'Not created yet', running: 'Running', stopped: 'Saved (stopped)' };
  let state = 'none';
  let heartbeat = null;

  async function api(path, method = 'POST') {
    const res = await fetch(path, {
      method,
      credentials: 'same-origin',
      headers: { 'X-CSRF-Token': csrf },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function setState(s, msg) {
    state = s;
    statusEl.textContent = msg || LABELS[s] || s;
    btn.launch.disabled = s === 'running';
    btn.launch.textContent = s === 'stopped' ? 'Resume Kali' : 'Launch Kali';
    btn.leave.disabled = s !== 'running';
    btn.reset.disabled = s === 'none';
    btn.full.hidden = s !== 'running';
    btn.full.disabled = s !== 'running';
  }

  function busy(msg) {
    Object.values(btn).forEach(b => { b.disabled = true; });
    statusEl.textContent = msg;
  }

  // The gateway answers 502 until noVNC inside the container is up.
  async function waitUntilReady(url, tries = 60) {
    for (let i = 0; i < tries; i++) {
      const r = await fetch(url, { method: 'HEAD', credentials: 'same-origin' }).catch(() => null);
      if (r && r.ok) return;
      await new Promise(ok => setTimeout(ok, 1000));
    }
    throw new Error('The lab took too long to start.');
  }

  function showDesktop(url) {
    frame.src = url;
    frame.hidden = false;
    frame.focus();
    clearInterval(heartbeat);
    heartbeat = setInterval(() => api('/api/vm/heartbeat').catch(() => {}), 60_000);
  }

  function hideDesktop() {
    clearInterval(heartbeat);
    frame.src = 'about:blank';
    frame.hidden = true;
  }

  async function run(work, waitingMsg) {
    busy(waitingMsg);
    try {
      await work();
    } catch (err) {
      setState(state, `Error: ${err.message}`);
    }
  }

  btn.launch.addEventListener('click', () => run(async () => {
    const d = await api('/api/vm/start');
    await waitUntilReady(d.url);
    showDesktop(d.url);
    setState('running');
  }, 'Starting Kali… (first launch can take ~30 seconds)'));

  btn.leave.addEventListener('click', () => run(async () => {
    hideDesktop();
    const d = await api('/api/vm/stop');
    setState(d.state, 'Saved. You can resume any time.');
  }, 'Saving your machine…'));

  btn.reset.addEventListener('click', () => {
    const ok = window.confirm(
      'Reset to fresh?\n\nEverything you changed inside Kali (files, installed tools, history) ' +
      'will be permanently deleted and the machine will start from a clean install.'
    );
    if (!ok) return;
    run(async () => {
      hideDesktop();
      const d = await api('/api/vm/reset');
      await waitUntilReady(d.url);
      showDesktop(d.url);
      setState('running', 'Running (fresh install)');
    }, 'Resetting to fresh state…');
  });

  btn.full.addEventListener('click', () => frame.requestFullscreen?.());

  // Auto-save when the user leaves the page (tab close, navigate away, logout).
  // sendBeacon can't set headers, so the CSRF token travels as a form field.
  window.addEventListener('pagehide', () => {
    if (state !== 'running') return;
    const fd = new FormData();
    fd.append('csrf_token', csrf);
    navigator.sendBeacon('/api/vm/stop', fd);
  });

  // Initial state
  api('/api/vm/status', 'GET')
    .then(d => {
      setState(d.state);
      if (d.state === 'running') showDesktop(d.url);
    })
    .catch(err => setState('none', `Error: ${err.message}`));
})();
