// 全站登录态探测：调用后端 /api/me，已登录则右上角切换为「我的账户」，未登录保留「登录」。
// 会话由后端 HttpOnly 签名 Cookie 维护，本站不保存令牌。
(function () {
  var GW = 'https://alternative-reptile-d5bvc935ec21-1551440739.ap-shanghai.app.tcloudbase.com/wxauth';
  var login = document.getElementById('authLogin');
  var acc = document.getElementById('authAccount');
  fetch(GW + '/api/me', { credentials: 'include', cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (j) {
      if (j && j.ok) {
        if (login) login.hidden = true;
        if (acc) {
          acc.hidden = false;
          acc.textContent = j.nickname || j.username || '我的账户';
        }
      }
    })
    .catch(function () {});
})();
