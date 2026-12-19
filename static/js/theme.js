// Light/dark theme: applied immediately to avoid a flash; toggle buttons use [data-theme-toggle].
(function () {
  const KEY = 'wanderly-theme';
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  const preferred = saved || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  document.documentElement.setAttribute('data-theme', preferred);

  window.toggleTheme = function () {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem(KEY, next); } catch (e) {}
    document.querySelectorAll('[data-theme-toggle]').forEach(b => b.textContent = next === 'dark' ? '☀️ Light' : '🌙 Dark');
  };
  document.addEventListener('DOMContentLoaded', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    document.querySelectorAll('[data-theme-toggle]').forEach(b => {
      b.textContent = cur === 'dark' ? '☀️ Light' : '🌙 Dark';
      b.addEventListener('click', window.toggleTheme);
    });
  });
})();
