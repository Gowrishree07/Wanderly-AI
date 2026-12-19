// Small fetch wrapper + session helpers.
const TOKEN_KEY = 'wanderly-token';
const API = {
  token() { try { return localStorage.getItem(TOKEN_KEY); } catch (e) { return null; } },
  setSession(token) { localStorage.setItem(TOKEN_KEY, token); },
  clear() { try { localStorage.removeItem(TOKEN_KEY); } catch (e) {} },
  logout() { API.clear(); location.replace('/login.html'); },

  headers(auth, json = true) {
    const h = {};
    if (json) h['Content-Type'] = 'application/json';
    if (auth && API.token()) h['Authorization'] = 'Bearer ' + API.token();
    return h;
  },

  async request(path, { method = 'GET', body, auth = true } = {}) {
    let res;
    try {
      res = await fetch('/api' + path, {
        method, headers: API.headers(auth, body !== undefined),
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (e) { throw new Error('Cannot reach the server. Is it running?'); }
    let data = {};
    try { data = await res.json(); } catch (e) {}
    if (res.status === 401 && auth) { API.logout(); throw new Error('Session expired. Please sign in again.'); }
    if (!res.ok) throw new Error(data.error || 'Something went wrong (' + res.status + ')');
    return data;
  },
};
