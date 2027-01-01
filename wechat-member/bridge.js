'use strict';
(() => {
  // The existing public member gateway; keep this in sync with the approved deployment gateway.
  const gateway='https://alternative-reptile-d5bvc935ec21-1551440739.ap-shanghai.app.tcloudbase.com/wxauth';
  const status=document.getElementById('status'), back=document.getElementById('returnLink');
  const defaultBack=gateway+'/wx/home';
  const setBack=(href=defaultBack)=>{try{const u=new URL(href);if(u.origin!==new URL(gateway).origin||u.pathname!==new URL(gateway).pathname+'/wx/order')href=defaultBack;}catch{href=defaultBack;}back.href=href;back.hidden=false;return href;};
  const fail=(msg,href)=>{status.textContent=msg;setBack(href);};
  if(document.body.dataset.view==='entry'){
    const q=new URL(location.href).searchParams, code=q.get('code'),state=q.get('state');
    if(q.has('error')||q.has('errcode')||code==='authdeny'){fail('微信授权未完成，请重新进入会员中心。');return;}
    if(q.has('code')||q.has('state')){
      if(!code||code.length>512||!state||!(/^[a-fA-F0-9-]{36}$/).test(state)||q.getAll('code').length!==1||q.getAll('state').length!==1){fail('微信授权未完成，请重新进入会员中心。');return;}
      const dest=gateway+'/wx/entry?'+new URLSearchParams({code,state});
      history.replaceState(null,'',location.pathname);location.replace(dest);return;
    }
    location.replace(gateway+'/wx/entry'+(q.get('go')==='account'?'?go=account':''));return;
  }
  if(document.body.dataset.view!=='pay')return;
  const ticket=location.hash.slice(1), btn=document.getElementById('payBtn');
  history.replaceState(null,'',location.pathname);
  if(!ticket||ticket.length>2048||!(/^[A-Za-z0-9_-]+$/).test(ticket)){fail('支付链接已失效，请返回订单重新确认。');return;}
  (async()=>{
    try{
      const r=await fetch(gateway+'/wx/bridge/pay',{method:'POST',credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',body:new URLSearchParams({ticket})});
      const j=await r.json(), href=setBack(j.href);
      if(!r.ok||!j.ok||!j.pay){fail('订单状态已变化或支付链接已过期，请返回订单。',href);return;}
      if(!['appId','timeStamp','nonceStr','package','signType','paySign'].every(k=>typeof j.pay[k]==='string')||!j.pay.package.startsWith('prepay_id=')){fail('支付参数不完整，请返回订单。',href);return;}
      status.textContent='请核对微信收银台显示的金额和商户，再确认付款。';btn.hidden=false;
      btn.addEventListener('click',()=>{
        if(typeof WeixinJSBridge==='undefined'){fail('请在微信内打开此页面并返回订单重试。',href);return;}
        btn.disabled=true;
        try{WeixinJSBridge.invoke('getBrandWCPayRequest',j.pay,()=>location.replace(href));}
        catch{btn.disabled=false;fail('未能调起微信收银台，请返回订单重试。',href);}
      });
    }catch{fail('连接支付服务失败，请返回订单重试。');}
  })();
})();
