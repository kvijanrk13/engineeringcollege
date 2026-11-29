/* ================================================================
   MOOCS SCREENSHOT & SCREEN CAPTURE PROTECTION
   IMPORTANT: Print Screen is handled by the OS, outside the browser.
   No website can fully block it. This adds deterrents and obstacles.
   ================================================================ */
(function(){
  'use strict';
  var CONFIG = {
    watermarkText: 'MOOCS — Secure Examination\nAnurag Engineering College\nDo not screenshot or share',
    warningMsg: 'Screen capture / screenshot is disabled on this examination page.',
    blockKeys: ['PrintScreen'],
    blockModKeys: ['c','x','s','p','u','a'],
    blockFunctionKeys: ['F12','F5','F11'],
  };
  var warningShown = false;
  function stop(event){
    event.preventDefault();
    event.stopPropagation();
    return false;
  }
  function showWarning(){
    if(warningShown) return;
    warningShown = true;
    var banner = document.createElement('div');
    banner.id = 'moocs-screenshot-warning';
    banner.setAttribute('role','alert');
    banner.setAttribute('aria-live','assertive');
    banner.style.cssText =
      'position:fixed;top:0;left:0;right:0;z-index:2147483647;'+
      'background:#d83b50;color:#fff;padding:12px 20px;font-family:Manrope,sans-serif;'+
      'font-weight:700;font-size:14px;text-align:center;box-shadow:0 4px 12px rgba(0,0,0,.3);'+
      'animation:moocsWarnPulse 1.5s infinite;';
    banner.textContent = CONFIG.warningMsg;
    document.body.insertBefore(banner, document.body.firstChild);
    setTimeout(function(){
      if(banner.parentNode) banner.parentNode.removeChild(banner);
      warningShown = false;
    }, 5000);
  }
  function injectStyles(){
    if(document.getElementById('moocs-screenshot-styles')) return;
    var style = document.createElement('style');
    style.id = 'moocs-screenshot-styles';
    style.textContent = '\
      @keyframes moocsWarnPulse {\
        0%,100%{opacity:1}\
        50%{opacity:0.7}\
      }\
      #moocs-watermark {\
        position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:2147483646;pointer-events:none;\
        display:grid;place-items:center;font-family:Manrope,sans-serif;color:rgba(216,59,80,0.08);\
        font-weight:800;font-size:64px;transform:rotate(-30deg);white-space:pre;\
        line-height:1.5;opacity:0.6;\
      }\
      .moocs-screenshot-overlay {\
        position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:2147483647;pointer-events:none;\
        background:rgba(216,59,80,0.03);\
      }\
    ';
    document.head.appendChild(style);
    var wm = document.createElement('div');
    wm.id = 'moocs-watermark';
    wm.textContent = CONFIG.watermarkText;
    document.body.appendChild(wm);
    var ov = document.createElement('div');
    ov.className = 'moocs-screenshot-overlay';
    document.body.appendChild(ov);
  }

  document.addEventListener('DOMContentLoaded', injectStyles);
  document.addEventListener('contextmenu', stop, {capture:true});
  ['copy','cut','paste','dragstart','selectstart','drop'].forEach(function(type){
    document.addEventListener(type, stop, {capture:true});
  });
  document.addEventListener('keydown', function(event){
    var key = event.key.toLocaleLowerCase();
    var modifier = event.ctrlKey || event.metaKey;
    var alt = event.altKey;
    if(CONFIG.blockKeys.includes(event.key) ||
       key==='printscreen' || key==='print' || key==='snapshot'){
      stop(event);
      showWarning();
      return;
    }
    if(alt && (key==='printscreen' || key==='print')){
      stop(event);
      showWarning();
      return;
    }
    if(modifier && CONFIG.blockModKeys.includes(key)){
      stop(event);
      showWarning();
      return;
    }
    if(CONFIG.blockFunctionKeys.includes(event.key)){
      stop(event);
      showWarning();
      return;
    }
    if(modifier && event.shiftKey && ['i','j','c'].includes(key)){
      stop(event);
      showWarning();
      return;
    }
    if(modifier && key==='u'){
      stop(event);
      showWarning();
      return;
    }
  }, {capture:true});
  document.addEventListener('visibilitychange', function(){
    if(document.hidden){
      console.warn('[MOOCS] Page hidden - possible screen capture context');
    }
  });
  window.addEventListener('beforeprint', function(event){
    stop(event);
    showWarning();
  });
  document.querySelectorAll('img').forEach(function(img){
    img.setAttribute('draggable','false');
  });
  if(window.MutationObserver){
    new MutationObserver(function(mutations){
      mutations.forEach(function(mutation){
        mutation.addedNodes.forEach(function(node){
          if(node.tagName === 'IMG'){
            node.setAttribute('draggable','false');
          }
        });
      });
    }).observe(document.documentElement, {childList:true, subtree:true});
  }
})();
