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
      /* Canvas watermark layer - harder to remove */\
      #moocs-canvas-watermark {\
        position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:2147483645;pointer-events:none;\
        opacity:0.15;\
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
    
    // Add canvas-based watermark (harder to screenshot cleanly)
    injectCanvasWatermark();
  }
  
  function injectCanvasWatermark() {
    var canvas = document.createElement('canvas');
    canvas.id = 'moocs-canvas-watermark';
    canvas.style.cssText = 'position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:2147483645;pointer-events:none;opacity:0.1;';
    document.body.appendChild(canvas);
    
    var ctx = canvas.getContext('2d');
    function resize() {
      canvas.width = window.innerWidth * window.devicePixelRatio;
      canvas.height = window.innerHeight * window.devicePixelRatio;
      canvas.style.width = '100vw';
      canvas.style.height = '100vh';
      drawWatermark();
    }
    function drawWatermark() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.font = 'bold ' + Math.max(24, Math.min(canvas.width, canvas.height) / 20) + 'px Manrope, sans-serif';
      ctx.fillStyle = 'rgba(216,59,80,0.12)';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      
      var spacingX = canvas.width / 3;
      var spacingY = canvas.height / 4;
      
      for (var y = spacingY / 2; y < canvas.height; y += spacingY) {
        for (var x = spacingX / 2; x < canvas.width; x += spacingX) {
          ctx.save();
          ctx.translate(x, y);
          ctx.rotate(-Math.PI / 6);
          ctx.fillText('MOOCS — SECURE EXAM', 0, 0);
          ctx.restore();
        }
      }
    }
    resize();
    window.addEventListener('resize', resize);
  }
  
  // Enhanced PrintScreen detection using multiple approaches
  function setupPrintScreenDetection() {
    // Method 1: keydown event (limited effectiveness)
    document.addEventListener('keydown', function(event){
      var key = event.key.toLocaleLowerCase();
      var modifier = event.ctrlKey || event.metaKey;
      var alt = event.altKey;
      
      // Direct PrintScreen key
      if(CONFIG.blockKeys.includes(event.key) ||
         key==='printscreen' || key==='print' || key==='snapshot'){
        stop(event);
        showWarning();
        blurContent();
        return;
      }
      
      // Alt+PrintScreen (active window capture)
      if(alt && (key==='printscreen' || key==='print')){
        stop(event);
        showWarning();
        blurContent();
        return;
      }
      
      // Ctrl+key shortcuts
      if(modifier && CONFIG.blockModKeys.includes(key)){
        stop(event);
        showWarning();
        return;
      }
      
      // Function keys
      if(CONFIG.blockFunctionKeys.includes(event.key)){
        stop(event);
        showWarning();
        return;
      }
      
      // DevTools shortcuts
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
    
    // Method 2: Detect focus loss (common when screenshot tools activate)
    var focusLost = false;
    window.addEventListener('blur', function() {
      focusLost = true;
      setTimeout(function() { focusLost = false; }, 100);
    });
    
    // Method 3: Periodic check for screenshot indicators
    setInterval(function() {
      if (focusLost) {
        // Page lost focus - possible screenshot attempt
        console.warn('[MOOCS] Focus lost - possible screen capture');
      }
    }, 500);
    
    // Method 4: Beforeprint event
    window.addEventListener('beforeprint', function(event){
      stop(event);
      showWarning();
      blurContent();
    });
    
    // Method 5: Visibility change (tab switch during capture)
    document.addEventListener('visibilitychange', function(){
      if(document.hidden){
        console.warn('[MOOCS] Page hidden - possible screen capture context');
        // Could add additional protection here
      }
    });
  }
  
  function blurContent() {
    // Add blur effect to make screenshot less useful
    document.body.style.filter = 'blur(8px)';
    document.body.style.transition = 'filter 0.3s';
    setTimeout(function() {
      document.body.style.filter = 'none';
    }, 3000);
  }

  document.addEventListener('DOMContentLoaded', injectStyles);
  document.addEventListener('contextmenu', stop, {capture:true});
  ['copy','cut','paste','dragstart','selectstart','drop'].forEach(function(type){
    document.addEventListener(type, stop, {capture:true});
  });
  
  setupPrintScreenDetection();
  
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
