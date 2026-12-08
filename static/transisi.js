/* Transisi antar halaman: halaman memudar keluar, lalu halaman baru
   memudar masuk. Tujuannya supaya perpindahan menu di rail terasa
   mengalir, bukan "kedip putih".

   Dipercepat (180ms keluar) karena ini navigasi — pengguna tidak boleh
   dibuat menunggu. Kalau JS mati, link tetap jalan normal (tidak ada
   halaman yang tertahan), karena kelas .keluar hanya ditambahkan di
   event click yang bisa dicegah. */
(() => {
  const kurangGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (kurangGerak) return;

  document.documentElement.classList.add('js-transisi');

  // keluar: hanya untuk link internal, bukan anchor/hash/link luar
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a');
    if (!a) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;

    const href = a.getAttribute('href') || '';
    if (!href || href.startsWith('#') || href.startsWith('http') ||
        href.startsWith('mailto:') || a.target === '_blank' ||
        a.hasAttribute('download') ||
        // Unduhan (Content-Disposition: attachment) TIDAK memindahkan halaman.
        // Kalau dicegat, .utama tetap opacity 0 dan halaman jadi kosong
        // permanen sampai ada navigasi lain. Jangan pernah dicegat.
        href.startsWith('/export/')) return;

    e.preventDefault();
    // hanya ISI yang memudar; sidebar tetap navy (dulu body utuh -> kedip putih)
    document.documentElement.classList.add('pindah');
    // JARING PENGAMAN: kalau navigasi tidak benar-benar terjadi (mis. server
    // membalas attachment untuk rute yang tidak terdaftar di atas), buang
    // kelasnya supaya halaman tidak tertinggal kosong selamanya.
    const jaring = setTimeout(() => {
      document.documentElement.classList.remove('pindah');
    }, 1200);
    window.addEventListener('pagehide', () => clearTimeout(jaring), { once: true });
    setTimeout(() => { window.location.href = href; }, 160);
  });

  // kembali lewat tombol back: browser bisa memulihkan halaman dalam
  // keadaan memudar -> paksa tampil lagi
  window.addEventListener('pageshow', () => {
    document.documentElement.classList.remove('pindah');
  });

  // halaman di-cache (bfcache) lalu dibuka lagi: pastikan tidak transparan
  window.addEventListener('pagehide', () => {
    document.documentElement.classList.remove('pindah');
  });
})();
