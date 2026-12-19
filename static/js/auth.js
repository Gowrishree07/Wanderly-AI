// Login / register / forgot-password / reset-password pages.
(function () {
  const page = document.body.dataset.page;
  const msg = document.getElementById('form-msg');

  function show(text, type) { msg.textContent = text; msg.className = 'form-msg ' + type; msg.hidden = false; }
  function hide() { msg.hidden = true; }
  function val(id) { return document.getElementById(id).value; }
  function emailOk(e) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e); }

  async function submit(form, fn) {
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault(); hide();
      const btn = form.querySelector('button[type=submit]');
      const label = btn.textContent; btn.disabled = true; btn.textContent = 'Please wait…';
      try { await fn(); } catch (e) { show(e.message, 'error'); }
      finally { btn.disabled = false; btn.textContent = label; }
    });
  }

  if ((page === 'login' || page === 'register') && API.token()) location.replace('/chat.html');

  if (page === 'login') {
    submit(document.getElementById('login-form'), async () => {
      const email = val('email').trim(), password = val('password');
      if (!emailOk(email)) throw new Error('Please enter a valid email address');
      if (!password) throw new Error('Please enter your password');
      const d = await API.request('/auth/login', { method: 'POST', auth: false, body: { email, password } });
      API.setSession(d.token); location.replace('/chat.html');
    });
  }

  if (page === 'register') {
    submit(document.getElementById('register-form'), async () => {
      const email = val('email').trim(), password = val('password');
      if (!emailOk(email)) throw new Error('Please enter a valid email address');
      if (password.length < 6) throw new Error('Password must be at least 6 characters');
      if (password !== val('confirm')) throw new Error('Passwords do not match');
      const d = await API.request('/auth/register', { method: 'POST', auth: false, body: { email, password } });
      API.setSession(d.token); location.replace('/chat.html');
    });
  }

  if (page === 'forgot') {
    submit(document.getElementById('forgot-form'), async () => {
      const email = val('email').trim();
      if (!emailOk(email)) throw new Error('Please enter a valid email address');
      const d = await API.request('/auth/forgot-password', { method: 'POST', auth: false, body: { email } });
      show(d.message, 'success');
    });
  }

  if (page === 'reset') {
    const token = new URLSearchParams(location.search).get('token');
    const form = document.getElementById('reset-form');
    if (!token) { show('This reset link is missing its token. Please request a new one.', 'error'); form.hidden = true; }
    else submit(form, async () => {
      const password = val('password');
      if (password.length < 6) throw new Error('Password must be at least 6 characters');
      if (password !== val('confirm')) throw new Error('Passwords do not match');
      const d = await API.request('/auth/reset-password', { method: 'POST', auth: false, body: { token, password } });
      show(d.message + ' Redirecting to sign in…', 'success'); form.hidden = true;
      setTimeout(() => location.replace('/login.html'), 1800);
    });
  }
})();
