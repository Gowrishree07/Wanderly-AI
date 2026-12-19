// Chat page: conversation sidebar, streaming replies (SSE over fetch), profile modal.
(function () {
  if (!API.token()) { location.replace('/login.html'); return; }

  const $ = (id) => document.getElementById(id);
  const inner = $('messages-inner'), scroller = $('messages'), input = $('composer-input'),
        sendBtn = $('send-btn'), list = $('convo-list'), titleEl = $('chat-title'), sidebar = $('sidebar');

  const SUGGESTIONS = [
    'Best places to visit in Paris?',
    'Plan a 5-day itinerary for Kerala',
    'Budget tips for backpacking Thailand',
    'Best time to visit Japan for cherry blossoms?',
    'Is Istanbul safe for solo travellers?',
    'Must-try street food in Mexico City',
  ];

  let currentId = null, conversations = [], busy = false;

  // ---------- rendering helpers ----------
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  function inline(s) {
    return esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>');
  }
  // Minimal, safe markdown: paragraphs, bullet/numbered lists, headings, bold, italics, code. Input is escaped first.
  function renderMarkdown(text) {
    const out = []; let listType = null;
    const close = () => { if (listType) { out.push('</' + listType + '>'); listType = null; } };
    for (const line of text.split('\n')) {
      let m;
      if ((m = line.match(/^\s*[-*•]\s+(.*)/))) { if (listType !== 'ul') { close(); out.push('<ul>'); listType = 'ul'; } out.push('<li>' + inline(m[1]) + '</li>'); }
      else if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { if (listType !== 'ol') { close(); out.push('<ol>'); listType = 'ol'; } out.push('<li>' + inline(m[1]) + '</li>'); }
      else if ((m = line.match(/^#{1,6}\s+(.*)/))) { close(); out.push('<p><strong>' + inline(m[1]) + '</strong></p>'); }
      else if (line.trim() === '') { close(); }
      else { close(); out.push('<p>' + inline(line) + '</p>'); }
    }
    close(); return out.join('');
  }

  function scrollDown() { scroller.scrollTop = scroller.scrollHeight; }
  function addMessage(role, content) {
    const wrap = document.createElement('div'); wrap.className = 'msg ' + role;
    const b = document.createElement('div'); b.className = 'bubble';
    if (role === 'user') b.textContent = content; else b.innerHTML = renderMarkdown(content);
    wrap.appendChild(b); inner.appendChild(wrap); scrollDown(); return b;
  }
  function showWelcome() {
    inner.innerHTML = '';
    const w = document.createElement('div'); w.className = 'welcome';
    w.innerHTML = '<h1>Where to next? 🌍</h1><p>Ask me about attractions, food, budgets, the best season, itineraries or safety.</p>';
    const chips = document.createElement('div'); chips.className = 'chips';
    SUGGESTIONS.forEach((s) => {
      const c = document.createElement('button'); c.type = 'button'; c.className = 'chip'; c.textContent = s;
      c.addEventListener('click', () => send(s)); chips.appendChild(c);
    });
    w.appendChild(chips); inner.appendChild(w);
  }

  // ---------- sidebar ----------
  function renderList() {
    list.innerHTML = '';
    if (!conversations.length) { list.innerHTML = '<div class="empty-list">No conversations yet.</div>'; return; }
    conversations.forEach((c) => {
      const row = document.createElement('div'); row.className = 'convo' + (c.id === currentId ? ' active' : '');
      const t = document.createElement('button'); t.className = 'convo-title'; t.textContent = c.title; t.title = c.title;
      t.addEventListener('click', () => openConversation(c.id));
      const d = document.createElement('button'); d.className = 'icon-btn convo-del'; d.textContent = '🗑'; d.title = 'Delete chat'; d.setAttribute('aria-label', 'Delete chat');
      d.addEventListener('click', () => removeConversation(c.id));
      row.append(t, d); list.appendChild(row);
    });
  }
  async function loadList() {
    const d = await API.request('/chat/conversations'); conversations = d.conversations; renderList();
  }
  function closeMenu() { sidebar.classList.remove('open'); const s = document.querySelector('.scrim'); if (s) s.remove(); }
  function openMenu() {
    sidebar.classList.add('open');
    const s = document.createElement('div'); s.className = 'scrim'; s.addEventListener('click', closeMenu); document.body.appendChild(s);
  }
  $('menu-btn').addEventListener('click', openMenu);

  function newChat() {
    if (busy) return;
    currentId = null; titleEl.textContent = 'New chat'; showWelcome(); renderList(); closeMenu(); input.focus();
  }
  async function openConversation(id) {
    if (busy) return;
    try {
      const d = await API.request('/chat/conversations/' + id);
      currentId = id; titleEl.textContent = d.conversation.title; inner.innerHTML = '';
      d.conversation.messages.forEach((m) => addMessage(m.role, m.content));
      renderList(); closeMenu(); scrollDown();
    } catch (e) { alert(e.message); }
  }
  async function removeConversation(id) {
    if (busy || !confirm('Delete this conversation?')) return;
    try {
      await API.request('/chat/conversations/' + id, { method: 'DELETE' });
      conversations = conversations.filter((c) => c.id !== id);
      if (currentId === id) newChat(); else renderList();
    } catch (e) { alert(e.message); }
  }

  // ---------- sending / streaming ----------
  function setBusy(v) { busy = v; sendBtn.disabled = v; input.disabled = v; if (!v) input.focus(); }

  async function send(text) {
    text = (text || '').trim();
    if (!text || busy) return;
    setBusy(true);
    if (!currentId && inner.querySelector('.welcome')) inner.innerHTML = '';
    addMessage('user', text);
    input.value = ''; autosize();
    const bubble = addMessage('assistant', ''); bubble.classList.add('cursor');
    let acc = '', convId = currentId, title = null, failed = false;

    try {
      const res = await fetch('/api/chat/stream', {
        method: 'POST', headers: API.headers(true),
        body: JSON.stringify({ message: text, conversationId: currentId }),
      });
      if (res.status === 401) { API.logout(); return; }
      if (!res.ok) { let e = {}; try { e = await res.json(); } catch (_) {} throw new Error(e.error || 'Request failed (' + res.status + ')'); }

      const reader = res.body.getReader(), dec = new TextDecoder(); let buf = '';
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf('\n\n')) !== -1) {
          const chunk = buf.slice(0, idx); buf = buf.slice(idx + 2);
          if (!chunk.startsWith('data:')) continue;
          let ev; try { ev = JSON.parse(chunk.slice(5).trim()); } catch (_) { continue; }
          if (ev.type === 'meta') { convId = ev.conversationId; title = ev.title; }
          else if (ev.type === 'delta') { acc += ev.content; bubble.innerHTML = renderMarkdown(acc); scrollDown(); }
          else if (ev.type === 'error') { throw new Error(ev.error); }
        }
      }
    } catch (e) {
      failed = true; bubble.classList.add('error'); bubble.textContent = '⚠️ ' + e.message;
    } finally {
      bubble.classList.remove('cursor'); setBusy(false);
    }
    if (!failed && convId) {
      currentId = convId; titleEl.textContent = title || titleEl.textContent;
      try { await loadList(); } catch (_) {}
    }
  }

  function autosize() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 160) + 'px'; }
  input.addEventListener('input', autosize);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); } });
  $('composer').addEventListener('submit', (e) => { e.preventDefault(); send(input.value); });
  $('new-chat').addEventListener('click', newChat);
  $('logout-btn').addEventListener('click', () => API.logout());

  // ---------- profile modal ----------
  const modal = $('profile-modal'), pwMsg = $('pw-msg');
  function pwShow(t, type) { pwMsg.textContent = t; pwMsg.className = 'form-msg ' + type; pwMsg.hidden = false; }
  $('profile-btn').addEventListener('click', async () => {
    modal.hidden = false; pwMsg.hidden = true; $('pw-form').reset();
    try {
      const { profile: p } = await API.request('/profile');
      const joined = p.createdAt ? new Date(p.createdAt).toLocaleDateString() : '—';
      $('profile-info').innerHTML = '';
      [['Email', p.email], ['Joined', joined], ['Conversations', String(p.totalConversations)]].forEach(([k, v]) => {
        const r = document.createElement('div'); r.className = 'profile-row';
        const a = document.createElement('span'); a.textContent = k; const b = document.createElement('span'); b.textContent = v;
        r.append(a, b); $('profile-info').appendChild(r);
      });
    } catch (e) { $('profile-info').textContent = e.message; }
  });
  const closeModal = () => { modal.hidden = true; };
  $('profile-close').addEventListener('click', closeModal);
  modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });
  $('pw-form').addEventListener('submit', async (e) => {
    e.preventDefault(); pwMsg.hidden = true;
    const cur = $('cur-pw').value, nw = $('new-pw').value;
    if (!cur) return pwShow('Enter your current password', 'error');
    if (nw.length < 6) return pwShow('New password must be at least 6 characters', 'error');
    try {
      const d = await API.request('/profile/change-password', { method: 'POST', body: { currentPassword: cur, newPassword: nw } });
      pwShow(d.message, 'success'); $('pw-form').reset();
    } catch (err) { pwShow(err.message, 'error'); }
  });

  // ---------- init ----------
  (async function init() {
    showWelcome();
    try {
      const me = await API.request('/auth/me'); $('user-email').textContent = me.user.email;
      await loadList();
    } catch (e) { /* API.request already redirects on 401 */ }
  })();
})();
