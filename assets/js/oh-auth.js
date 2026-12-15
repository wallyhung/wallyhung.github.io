// 全站公共脚本：手机端汉堡菜单开关；登录态探测（调用后端 /api/me，已登录则右上角切换为「我的账户」，未登录保留「登录」）。
// 会话由后端 HttpOnly 签名 Cookie 维护，本站不保存令牌。
(function () {
  var GW = 'https://alternative-reptile-d5bvc935ec21-1551440739.ap-shanghai.app.tcloudbase.com/wxauth';

  var burger = document.getElementById('navBurger');
  var panel = document.getElementById('navPanel');
  var header = burger ? burger.closest('.public-header') : null;

  function closeMenu() {
    if (!burger) return;
    burger.setAttribute('aria-expanded', 'false');
    if (header) header.classList.remove('nav-open');
  }
  if (burger && panel && header) {
    burger.addEventListener('click', function () {
      var open = burger.getAttribute('aria-expanded') === 'true';
      burger.setAttribute('aria-expanded', String(!open));
      header.classList.toggle('nav-open', !open);
    });
    panel.addEventListener('click', function (e) {
      if (e.target.closest ? e.target.closest('a') : e.target.tagName === 'A') closeMenu();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });
  }

  var logins = document.querySelectorAll('.auth-login');
  var accs = document.querySelectorAll('.auth-account');
  fetch(GW + '/api/me', { credentials: 'include', cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (j) {
      if (j && j.ok) {
        logins.forEach(function (l) { l.hidden = true; });
        var label = j.nickname || j.username || '我的账户';
        accs.forEach(function (a) {
          a.hidden = false;
          a.textContent = label;
        });
      }
    })
    .catch(function () {});
})();
