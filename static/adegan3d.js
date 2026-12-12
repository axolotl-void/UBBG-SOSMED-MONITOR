/* ==========================================================================
   Adegan 3D latar landing page — WebGL murni, tanpa library.

   Apa yang digambar: lantai data isometrik, satu balok per hari, tinggi =
   interaksi hari itu. Bukan hiasan acak: bentuknya mengikuti data yang
   benar-benar tersimpan di DB, dan balok tertinggi diberi warna aksen supaya
   pembaca langsung tahu mana puncaknya.

   Revisi 12 Des (versi 3). Yang diperbaiki dari versi sebelumnya:
     1. TIGA NADA per sisi balok (atas / samping / depan). Versi lama memakai
        satu warna yang dimodulasi dot-product dengan rentang sempit
        (0,74-1,00), hasilnya semua sisi abu-abu sama dan balok terbaca datar.
     2. Balok tertinggi berwarna oranye aksen — menyambung dengan CTA, bukan
        abu-abu lepas dari palet.
     3. Lantai diperluas dan memudar ke kejauhan (fog per-vertex), jadi sisi
        kanan halaman tidak lagi kosong.
     4. Sorot cahaya berjalan di permukaan atas balok: gerak yang terbaca
        sebagai "hidup" tanpa mengubah tinggi data.
     5. Bayangan kontak di bawah tiap balok — memberi kesan menapak.

   Kenapa WebGL tangan, bukan three.js: three.js ~600 KB untuk satu adegan
   yang isinya balok dan garis. Versi ini ~12 KB, tanpa dependensi.

   Sengaja TIDAK memakai animasi pertumbuhan tinggi: rAF berhenti saat tab
   tidak aktif (document.hidden), dan kalau tinggi balok dikendalikan waktu,
   tangkapan layar / tab latar akan menampilkan balok setinggi nol. Tinggi
   selalu penuh; gerak datang dari orbit, sorot, dan parallax.
   ========================================================================== */
(function () {
  'use strict';

  var kanvas = document.getElementById('adegan3d');
  if (!kanvas) return;

  var kurangiGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var data = [];
  try { data = JSON.parse(kanvas.dataset.data || '[]'); } catch (e) { data = []; }
  if (!data.length) { kanvas.style.display = 'none'; return; }

  var gl = kanvas.getContext('webgl', { alpha: true, antialias: true,
                                        premultipliedAlpha: false });
  if (!gl) { kanvas.style.display = 'none'; return; }

  /* ---------- shader ---------- */
  var VS = [
    'attribute vec3 pos;',
    'attribute vec3 nrm;',
    'attribute float kecerahan;',
    'uniform mat4 proj, view;',
    'varying vec3 vN;',
    'varying float vTerang;',
    'varying float vZ;',
    'varying float vDalam;',
    'void main(){',
    '  vN = nrm;',
    '  vTerang = kecerahan;',
    '  vZ = pos.z;',
    '  vec4 vp = view * vec4(pos, 1.0);',
    '  vDalam = -vp.z;',
    '  gl_Position = proj * vp;',
    '}'
  ].join('\n');

  /* Tiga pasang warna: sisi atas, samping, depan. Dipilih per-normal, bukan
     dihitung dot-product — hasilnya tegas dan bisa dikontrol persis. */
  var FS = [
    'precision mediump float;',
    'varying vec3 vN;',
    'varying float vTerang;',
    'varying float vZ;',
    'varying float vDalam;',
    'uniform vec3 wAtas, wSisi, wDepan;',
    'uniform vec3 aAtas, aSisi, aDepan;',
    'uniform float mode;',      // 0 balok, 1 garis lantai, 2 bayangan
    'uniform float sapuan;',    // posisi sorot berjalan (sumbu Z)
    'void main(){',
    '  if (mode > 2.5) {',                       // bidang lantai
    '    float k = clamp(1.0 - vDalam * 0.045, 0.0, 1.0);',
    '    gl_FragColor = vec4(0.30, 0.32, 0.38, 0.14 * k);',
    '    return;',
    '  }',
    '  if (mode > 1.5) {',                       // bayangan kontak
    '    float k = clamp(1.0 - vDalam * 0.030, 0.0, 1.0);',
    '    gl_FragColor = vec4(0.055, 0.07, 0.11, 0.13 * k);',
    '    return;',
    '  }',
    '  if (mode > 0.5) {',                       // garis lantai
    /* garis memudar ke kejauhan; tanpa ini lantai terlihat seperti kertas
       grafik yang ditempel, bukan bidang yang punya kedalaman */
    '    float k = clamp(1.0 - vDalam * 0.055, 0.0, 1.0);',
    '    gl_FragColor = vec4(0.33, 0.35, 0.41, 0.78 * k);',
    '    return;',
    '  }',
    '  vec3 N = normalize(vN);',
    '  vec3 c;',
    '  if (N.y > 0.5)        c = mix(wAtas,  aAtas,  vTerang);',
    '  else if (abs(N.x) > 0.5) c = mix(wSisi, aSisi, vTerang);',
    '  else                  c = mix(wDepan, aDepan, vTerang);',
    /* sorot berjalan: hanya permukaan atas, supaya gerak terbaca sebagai
       cahaya menyapu, bukan balok yang berubah tinggi */
    '  float jarak = abs(vZ - sapuan);',
    /* 0,30 membuat wajah atas jenuh: (0.82,0.33,0.10)+0.30 = (1.12,0.63,0.40)
       yang setelah clamp terbaca peach pucat, bukan oranye. 0,10 cukup untuk
       terlihat menyapu tanpa mengubah warna balok. */
    '  float sorot = smoothstep(1.4, 0.0, jarak) * 0.10;',
    '  c += vec3(sorot) * step(0.5, N.y);',
    '  gl_FragColor = vec4(c, 1.0);',
    '}'
  ].join('\n');

  function shader(tipe, src) {
    var s = gl.createShader(tipe);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      console.warn('shader gagal:', gl.getShaderInfoLog(s));
      return null;
    }
    return s;
  }

  var vs = shader(gl.VERTEX_SHADER, VS);
  var fs = shader(gl.FRAGMENT_SHADER, FS);
  if (!vs || !fs) { kanvas.style.display = 'none'; return; }

  var prog = gl.createProgram();
  gl.attachShader(prog, vs); gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    kanvas.style.display = 'none'; return;
  }
  gl.useProgram(prog);

  var lokasi = {
    pos: gl.getAttribLocation(prog, 'pos'),
    nrm: gl.getAttribLocation(prog, 'nrm'),
    kecerahan: gl.getAttribLocation(prog, 'kecerahan'),
    proj: gl.getUniformLocation(prog, 'proj'),
    view: gl.getUniformLocation(prog, 'view'),
    wAtas: gl.getUniformLocation(prog, 'wAtas'),
    wSisi: gl.getUniformLocation(prog, 'wSisi'),
    wDepan: gl.getUniformLocation(prog, 'wDepan'),
    aAtas: gl.getUniformLocation(prog, 'aAtas'),
    aSisi: gl.getUniformLocation(prog, 'aSisi'),
    aDepan: gl.getUniformLocation(prog, 'aDepan'),
    mode: gl.getUniformLocation(prog, 'mode'),
    sapuan: gl.getUniformLocation(prog, 'sapuan')
  };

  /* Palet. Balok biasa biru-tinta (tiga nada), balok tertinggi oranye aksen
     #c2410c. Semua sisi tetap >= 3:1 terhadap kertas #faf9f7. */
  gl.uniform3f(lokasi.wAtas,  0.30, 0.35, 0.46);
  gl.uniform3f(lokasi.wSisi,  0.19, 0.24, 0.34);
  gl.uniform3f(lokasi.wDepan, 0.10, 0.13, 0.20);
  gl.uniform3f(lokasi.aAtas,  0.72, 0.26, 0.06);
  gl.uniform3f(lokasi.aSisi,  0.55, 0.17, 0.03);
  gl.uniform3f(lokasi.aDepan, 0.42, 0.12, 0.02);

  /* ---------- matriks (tanpa gl-matrix) ---------- */
  function perspektif(fovy, rasio, dekat, jauh) {
    var f = 1 / Math.tan(fovy / 2), nf = 1 / (dekat - jauh);
    return new Float32Array([
      f / rasio, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (jauh + dekat) * nf, -1,
      0, 0, 2 * jauh * dekat * nf, 0
    ]);
  }
  function tampak(mata, pusat, atas) {
    var z = norm(sub(mata, pusat));
    var x = norm(cross(atas, z));
    var y = cross(z, x);
    return new Float32Array([
      x[0], y[0], z[0], 0,
      x[1], y[1], z[1], 0,
      x[2], y[2], z[2], 0,
      -dot(x, mata), -dot(y, mata), -dot(z, mata), 1
    ]);
  }
  function sub(a, b) { return [a[0]-b[0], a[1]-b[1], a[2]-b[2]]; }
  function dot(a, b) { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]; }
  function cross(a, b) { return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]; }
  function norm(a) { var l = Math.hypot(a[0], a[1], a[2]) || 1;
                     return [a[0]/l, a[1]/l, a[2]/l]; }

  /* ---------- geometri ---------- */
  var POS = [], NRM = [], TER = [];
  var BAYANG = [];

  function segitiga(a, b, c, n, k) {
    POS.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
    for (var i = 0; i < 3; i++) { NRM.push(n[0], n[1], n[2]); TER.push(k); }
  }

  function balok(x, z, h, w, k) {
    var a = w / 2;
    var x0 = x - a, x1 = x + a, z0 = z - a, z1 = z + a, y1 = h;
    segitiga([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [0, 1, 0], k);
    segitiga([x0, y1, z0], [x1, y1, z1], [x0, y1, z1], [0, 1, 0], k);
    segitiga([x0, 0, z0], [x1, 0, z0], [x1, y1, z0], [0, 0, -1], k);
    segitiga([x0, 0, z0], [x0, y1, z0], [x1, y1, z0], [0, 0, -1], k);
    segitiga([x1, 0, z0], [x1, 0, z1], [x1, y1, z1], [1, 0, 0], k);
    segitiga([x1, 0, z0], [x1, y1, z1], [x1, y1, z0], [1, 0, 0], k);
    segitiga([x0, 0, z1], [x0, 0, z0], [x0, y1, z0], [-1, 0, 0], k);
    segitiga([x0, 0, z1], [x0, y1, z0], [x0, y1, z1], [-1, 0, 0], k);
    segitiga([x1, 0, z1], [x0, 0, z1], [x0, y1, z1], [0, 0, 1], k);
    segitiga([x1, 0, z1], [x0, y1, z1], [x1, y1, z1], [0, 0, 1], k);
  }

  function segi(x0, z0, x1, z1, y) {
    BAYANG.push(x0, y, z0, x1, y, z0, x1, y, z1,
                x0, y, z0, x1, y, z1, x0, y, z1);
  }

  var GARIS = [];
  function garis(a, b) { GARIS.push(a[0], a[1], a[2], b[0], b[1], b[2]); }

  var HARI = data.length;
  var LEBAR_HARI = 1.32;
  var LEBAR_BALOK = 0.66;
  var H_MAX = 3.4;
  var puncak = Math.max.apply(null, data.map(function (d) { return d.v || 0; }).concat([1]));
  var idxPuncak = 0;
  data.forEach(function (d, i) { if ((d.v || 0) > (data[idxPuncak].v || 0)) idxPuncak = i; });

  data.forEach(function (d, i) {
    var z = (i - (HARI - 1) / 2) * LEBAR_HARI;
    var v = d.v || 0;
    var tinggi = Math.min(H_MAX, Math.max(0.12, v / puncak * H_MAX * 0.94));
    // balok tertinggi memakai warna aksen: satu titik fokus, bukan semua rata
    var k = (i === idxPuncak) ? 1 : Math.min(0.35, v / puncak * 0.35);
    balok(0, z, tinggi, LEBAR_BALOK, k);
    // bayangan kontak: sedikit lebih lebar dari alas, supaya balok menapak
    segi(-LEBAR_BALOK * 0.95, z - LEBAR_BALOK * 0.95,
         LEBAR_BALOK * 0.95, z + LEBAR_BALOK * 0.95, 0.004);
    garis([-1.5, 0, z], [1.5, 0, z]);
  });

  var Z_MIN = -(HARI * LEBAR_HARI) / 2 - 1.2;
  var Z_MAKS = (HARI * LEBAR_HARI) / 2 + 1.2;
  [-1.5, -0.9, -0.3, 0.3, 0.9, 1.5].forEach(function (x) {
    garis([x, 0, Z_MIN], [x, 0, Z_MAKS]);
  });
  /* Tepi DEPAN lantai = Z_MIN. Kamera duduk di +Z (cos(0.62) > 0), jadi
     Z_MAKS adalah sisi BELAKANG — garis di sana muncul sebagai coretan
     melayang di belakang balok tertinggi, bukan sebagai tepi lantai. */
  garis([-1.5, 0, Z_MIN], [1.5, 0, Z_MIN]);

  /* Garis dasar sebagai PITA, bukan LINES.
     gl.LINES selalu 1px (WebGL tidak punya lineWidth > 1 yang andal), dan
     pada 1440px garis itu terbaca sebagai kabut tipis — terukur hanya 10
     piksel non-latar per baris. Pita segitiga setinggi 0,035 unit memberi
     garis nol yang tegas tanpa bergantung pada lineWidth. */
  function pita(x0, x1, z, tebal) {
    segitiga([x0, 0.004, z - tebal], [x1, 0.004, z - tebal], [x1, 0.004, z + tebal],
             [0, 1, 0], 0);
    segitiga([x0, 0.004, z - tebal], [x1, 0.004, z + tebal], [x0, 0.004, z + tebal],
             [0, 1, 0], 0);
  }
  /* Ditaruh tepat di bawah deret balok (bukan di tepi depan lantai yang
     jatuh di luar frame dan terbaca sebagai garis nyasar di pojok). */
  pita(-1.5, 1.5, Z_MIN + 0.30, 0.045);

  // bidang lantai: dua segitiga menutup seluruh area grid
  var LANTAI = [];
  (function () {
    var x0 = -1.6, x1 = 1.6, z0 = Z_MIN - 0.25, z1 = Z_MAKS + 0.25, y = -0.002;
    LANTAI.push(x0, y, z0, x1, y, z0, x1, y, z1,
                x0, y, z0, x1, y, z1, x0, y, z1);
  })();

  function buffer(arr) {
    var b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW);
    return b;
  }
  var bufPos = buffer(POS), bufNrm = buffer(NRM), bufTer = buffer(TER);
  var bufGaris = buffer(GARIS);
  var bufBayang = buffer(BAYANG);
  var bufLantai = buffer(LANTAI);
  var jmlLantai = LANTAI.length / 3;
  var jmlSegitiga = POS.length / 3;
  var jmlGaris = GARIS.length / 3;
  var jmlBayang = BAYANG.length / 3;

  /* ---------- kamera ---------- */
  var sudut = 0.62;
  var kemiringan = 0.44;
  /* Jarak 7,8 + fov 1,05 membuat balok terdekat melebar sampai keluar layar
     kiri (terukur: balok ke-11 di x=-39) dan balok puncak mendarat di
     x=453 — menabrak kata "terukur.". Telephoto (fov lebih sempit, kamera
     lebih jauh) mengecilkan sebaran perspektif sehingga 11 balok muat. */
  var jarak = 15.5;

  function mataKamera() {
    var a = sudut + (kurangiGerak ? 0 : (window.__mx || 0) * 0.22);
    var elev = kemiringan + (kurangiGerak ? 0 : (window.__my || 0) * 0.10);
    return [
      Math.sin(a) * Math.cos(elev) * jarak,
      Math.sin(elev) * jarak + 1.4,
      Math.cos(a) * Math.cos(elev) * jarak
    ];
  }

  /* Pusat pandang digeser ke -X: adegan bergeser ke KANAN layar tanpa
     menabrak teks rata kiri. Dulu dipakai translateX pada kanvas — itu
     memotong sisi kiri dan membesarkan balok terdekat. */
  var PUSAT = [-1.75, 2.45, 0];

  function gambar(waktu) {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = kanvas.clientWidth, h = kanvas.clientHeight;
    if (!w || !h) return;
    if (kanvas.width !== w * dpr || kanvas.height !== h * dpr) {
      kanvas.width = w * dpr; kanvas.height = h * dpr;
    }
    gl.viewport(0, 0, kanvas.width, kanvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

    var proj = perspektif(0.86, w / Math.max(h, 1), 0.1, 100);
    var view = tampak(mataKamera(), PUSAT, [0, 1, 0]);
    gl.uniformMatrix4fv(lokasi.proj, false, proj);
    gl.uniformMatrix4fv(lokasi.view, false, view);

    // 1. bidang lantai
    gl.depthMask(false);
    gl.uniform1f(lokasi.mode, 3.0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufLantai);
    gl.enableVertexAttribArray(lokasi.pos);
    gl.vertexAttribPointer(lokasi.pos, 3, gl.FLOAT, false, 0, 0);
    gl.disableVertexAttribArray(lokasi.nrm);
    gl.disableVertexAttribArray(lokasi.kecerahan);
    gl.drawArrays(gl.TRIANGLES, 0, jmlLantai);

    // 2. bayangan kontak (tanpa tulis depth, supaya tidak menutup balok)
    gl.uniform1f(lokasi.mode, 2.0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufBayang);
    gl.enableVertexAttribArray(lokasi.pos);
    gl.vertexAttribPointer(lokasi.pos, 3, gl.FLOAT, false, 0, 0);
    gl.disableVertexAttribArray(lokasi.nrm);
    gl.disableVertexAttribArray(lokasi.kecerahan);
    gl.drawArrays(gl.TRIANGLES, 0, jmlBayang);
    gl.depthMask(true);

    // 2. garis lantai
    gl.uniform1f(lokasi.mode, 1.0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufGaris);
    gl.vertexAttribPointer(lokasi.pos, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.LINES, 0, jmlGaris);

    // 3. balok
    gl.uniform1f(lokasi.mode, 0.0);
    /* sorot berjalan bolak-balik sepanjang sumbu hari */
    var span = Z_MAKS - Z_MIN;
    var s = kurangiGerak ? 0 : ((waktu * 0.00035) % 1);
    gl.uniform1f(lokasi.sapuan, Z_MIN + span * (0.5 - 0.5 * Math.cos(s * Math.PI * 2)));
    gl.bindBuffer(gl.ARRAY_BUFFER, bufPos);
    gl.enableVertexAttribArray(lokasi.pos);
    gl.vertexAttribPointer(lokasi.pos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufNrm);
    gl.enableVertexAttribArray(lokasi.nrm);
    gl.vertexAttribPointer(lokasi.nrm, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufTer);
    gl.enableVertexAttribArray(lokasi.kecerahan);
    gl.vertexAttribPointer(lokasi.kecerahan, 1, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, jmlSegitiga);

    kirimLabel(proj, view, w, h);
  }

  /* Kirim posisi label ke DOM lewat proyeksi kamera sebenarnya, jadi label
     menempel pada balok meski layar berubah ukuran. */
  function kirimLabel(proj, view, w, h) {
    if (!document.querySelector('.adegan[data-label]')) return;
    var titik = [];
    data.forEach(function (d, i) {
      var z = (i - (HARI - 1) / 2) * LEBAR_HARI;
      var v = d.v || 0;
      var t = Math.min(H_MAX, Math.max(0.12, v / puncak * H_MAX * 0.94));
      titik.push({ p: keLayar([0, t, z], proj, view, w, h), v: v, i: i });
    });
    var bawah = keLayar([0, 0, Z_MAKS - 0.2], proj, view, w, h);
    var puncakTitik = titik[idxPuncak] || titik[0];
    window.dispatchEvent(new CustomEvent('adegan-posisi', {
      detail: {
        titik: titik, bawah: bawah, puncak: puncakTitik, w: w, h: h,
        tanggalAwal: (data[0].t || '').slice(8) + '/' + (data[0].t || '').slice(5, 7),
        tanggalAkhir: (data[data.length - 1].t || '').slice(8) + '/' +
                      (data[data.length - 1].t || '').slice(5, 7)
      }
    }));
  }

  function keLayar(pt, proj, view, w, h) {
    function kali(m, v) {
      var o = [0, 0, 0, 0];
      for (var i = 0; i < 4; i++) {
        o[i] = m[i] * v[0] + m[4 + i] * v[1] + m[8 + i] * v[2] + m[12 + i] * v[3];
      }
      return o;
    }
    var a = kali(view, [pt[0], pt[1], pt[2], 1]);
    var b = kali(proj, a);
    if (b[3] === 0) return null;
    return { x: (b[0] / b[3] * 0.5 + 0.5) * w,
             y: (1 - (b[1] / b[3] * 0.5 + 0.5)) * h,
             z: b[3] };
  }

  var jalan = false;
  function putar(now) {
    if (!jalan) return;
    if (!kurangiGerak) sudut += 0.00006;
    gambar(now);
    requestAnimationFrame(putar);
  }

  function ukur() {
    var r = kanvas.parentElement.getBoundingClientRect();
    kanvas.style.height = Math.max(320, r.height) + 'px';
  }

  var terlihat = true;
  var io = new IntersectionObserver(function (es) {
    terlihat = es[0].isIntersecting;
    if (terlihat && !jalan) { jalan = true; requestAnimationFrame(putar); }
    if (!terlihat) jalan = false;
  }, { threshold: 0.01 });
  io.observe(kanvas);

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { jalan = false; }
    else if (terlihat) { jalan = true; requestAnimationFrame(putar); }
  });

  window.addEventListener('pointermove', function (e) {
    if (kurangiGerak) return;
    window.__mx = (e.clientX / window.innerWidth - 0.5) * 2;
    window.__my = (e.clientY / window.innerHeight - 0.5) * 2;
  }, { passive: true });

  window.addEventListener('resize', function () {
    ukur();
    gambar(performance.now());
  });

  ukur();
  // satu bingkai diam dulu: kalau rAF tidak menyala (tab latar), adegan tetap
  // tampil, bukan kanvas kosong
  gambar(0);
  window.__adeganSiap = true;

  if (!kurangiGerak) {
    jalan = true;
    requestAnimationFrame(putar);
  }
})();
