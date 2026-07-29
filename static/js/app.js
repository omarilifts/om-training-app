// Service Worker Registration
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js')
    .then(() => console.log('[PWA] Service worker registered'))
    .catch(err => console.error('[PWA] SW registration failed:', err));
}

// Auto-dismiss flash messages
document.addEventListener('DOMContentLoaded', () => {
  const flashes = document.querySelectorAll('.flash');
  flashes.forEach(f => {
    setTimeout(() => {
      f.style.opacity = '0';
      f.style.transition = 'opacity 0.3s ease';
      setTimeout(() => f.remove(), 300);
    }, 3500);
  });
});
