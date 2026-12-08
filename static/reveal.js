/* Reveal saat scroll: elemen .reveal muncul sekali ketika masuk viewport.
   Pakai IntersectionObserver (didukung semua browser modern) dan hanya
   menyentuh class — tidak mengubah layout, tidak memicu reflow berulang.

   Tanpa JS atau tanpa dukungan IO: elemen tetap terlihat (class .tampil
   ditambahkan langsung), jadi tidak ada konten yang hilang. */
(() => {
  // penanda "JS hidup": CSS hanya menyembunyikan .reveal kalau kelas ini ada,
  // jadi tanpa JS tidak ada konten yang hilang.
  document.documentElement.classList.add('js');

  const daftar = [...document.querySelectorAll('.reveal')];
  if (!daftar.length) return;

  const kurangGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // fallback: kalau tidak ada IO, atau user minta kurang gerak -> tampil semua
  if (kurangGerak || !('IntersectionObserver' in window)) {
    daftar.forEach(e => e.classList.add('tampil'));
    return;
  }

  const io = new IntersectionObserver((entries) => {
    entries.forEach((e, i) => {
      if (!e.isIntersecting) return;
      // jeda kecil berurutan supaya tidak muncul serentak
      const tunda = Math.min(i * 90, 270);
      setTimeout(() => e.target.classList.add('tampil'), tunda);
      io.unobserve(e.target);   // sekali saja, jangan berulang saat scroll balik
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });

  daftar.forEach(e => io.observe(e));
})();
