/* Refresh selalu kembali ke Dashboard.

   Kenapa perlu: pindah menu memakai URL asli (/kinerja, /status, ...).
   Kalau pengguna menekan F5 di sana, browser memuat ulang URL itu dan tetap
   di halaman tersebut. Keinginan di sini sebaliknya: refresh = mulai ulang
   dari Dashboard.

   Kenapa aman: navigasi yang kita sendiri lakukan (klik sidebar) ditandai
   dengan entry state `saya`. Reload menghasilkan PerformanceNavigationTiming
   type = 'reload' — hanya itu yang dialihkan. Deep link yang dibuka dari
   tab baru / bookmark / URL yang diketik tidak terganggu.

   Kalau JS mati, tidak ada pengalihan — halaman tetap berfungsi. */
(() => {
  // 1) muat ulang halaman -> ke dashboard
  try {
    const nav = performance.getEntriesByType('navigation')[0];
    const reload = nav ? nav.type === 'reload'
                       : (performance.navigation && performance.navigation.type === 1);
    if (reload && location.pathname !== '/dashboard' && location.pathname !== '/') {
      location.replace('/dashboard');
      return;   // jangan pasang apa pun lagi, halaman akan diganti
    }
  } catch (e) { /* tidak fatal */ }

  // 2) ambil alih tombol Refresh browser (F5 / Cmd-R / Ctrl-R)
  document.addEventListener('keydown', (e) => {
    const refresh = (e.key === 'F5') ||
      ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.key.toLowerCase() === 'r');
    if (refresh && location.pathname !== '/dashboard' && location.pathname !== '/') {
      e.preventDefault();
      location.replace('/dashboard');
    }
  });
})();
