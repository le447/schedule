// Service Worker 注册
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' })
      .then(reg => {
        console.log('[SW] Registered:', reg.scope);

        // 检查更新
        reg.addEventListener('updatefound', () => {
          const newWorker = reg.installing;
          newWorker.addEventListener('statechange', () => {
            if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
              console.log('[SW] New version available');
              showUpdateBanner();
            }
          });
        });
      })
      .catch(err => console.log('[SW] Registration failed:', err));
  });
}

function showUpdateBanner() {
  const banner = document.createElement('div');
  banner.className = 'update-banner';
  banner.innerHTML = '有新版本可用 <button id="update-btn">更新</button>';
  document.body.appendChild(banner);
  document.getElementById('update-btn').addEventListener('click', () => {
    navigator.serviceWorker.ready.then(reg => {
      reg.waiting.postMessage({ type: 'SKIP_WAITING' });
    });
    window.location.reload();
  });
}
