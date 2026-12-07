/* Hitung naik untuk angka KPI. Ditulis sebagai file terpisah, dimuat dengan
   `defer` supaya tidak memblokir render. Tanpa JS, angka akhir sudah tampil
   dari server — halaman tidak pernah kosong. */
(() => {
  const kurangGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (kurangGerak) return;

  const el = [...document.querySelectorAll('.nilai[data-angka]')];
  if (!el.length) return;

  const format = n => n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const durasi = 1600;   // lebih panjang dari durasi kartu (1.05s) supaya terasa "mengisi"
  // jeda mengikuti stagger kartu di animasi.css: 0.22s + i*0.09s, ditambah sedikit
  const jedaDasar = 340;
  const jedaAntar = 130;

  el.forEach((node, i) => {
    const target = parseInt(node.dataset.angka, 10);
    if (!isFinite(target) || target <= 0) return;

    // tunggu sampai kartunya mulai muncul, jangan menghitung saat masih opacity 0
    const tunda = jedaDasar + i * jedaAntar;
    setTimeout(() => {
      const mulai = performance.now();
      const langkah = now => {
        const t = Math.min(1, (now - mulai) / durasi);
        // easeOutCubic: cepat di awal, melambat di akhir — terasa "mendarat"
        const p = 1 - Math.pow(1 - t, 3);
        node.textContent = format(Math.round(target * p));
        if (t < 1) requestAnimationFrame(langkah);
        else node.textContent = format(target);
      };
      requestAnimationFrame(langkah);
    }, tunda);
  });
})();
