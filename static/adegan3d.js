/* ==========================================================================
   Adegan 3D latar landing page — WebGL murni, tanpa library.

   Apa yang digambar: sebuah "lantai data" isometrik berisi balok tipis.
   Tiap balok = satu hari × satu platform, tingginya = interaksi hari itu
   (like + komentar×3 + tayangan×0,02). Jadi latar belakang halaman ini
   BUKAN hiasan acak: bentuknya mengikuti data yang benar-benar tersimpan.

   Kenapa WebGL tangan, bukan three.js: three.js ~600 KB untuk satu adegan
   yang isinya balok dan garis. Versi ini ~9 KB, tidak ada dependensi, dan
   tidak menambah permintaan jaringan selain dirinya sendiri.

   Semua berat dimatikan kalau:
     - perangkat tidak punya WebGL
     - pengguna memilih "kurangi gerak"
     - tab tidak terlihat (rAF berhenti, hemat baterai)
   ========================================================================== */
(function () {
  'use strict';

  var kanvas = document.getElementById('adegan3d');
  if (!kanvas) return;

  var kurangiGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var data = [];
  try { data = JSON.parse(kanvas.dataset.data || '[]'); } catch (e) { data = []; }

  var gl = kanvas.getContext('webgl', { alpha: true, antialias: true,
                                        premultipliedAlpha: false });
  if (!gl) { kanvas.style.display = 'none'; return; }

  /* ---------- shader ---------- */
  var VS = [
    'attribute vec3 pos;',
    'attribute vec3 nrm;',
    'attribute float kecerahan;',
    'uniform mat4 proj, view;',
    'varying float vTerang;',
    'varying vec3 vN;',
    'void main(){',
    '  vTerang = kecerahan;',
    '  vN = nrm;',
    '  gl_Position = proj * view * vec4(pos, 1.0);',
    '}'
  ].join('\n');

  var FS = [
    'precision mediump float;',
    'varying float vTerang;',
    'varying vec3 vN;',
    'uniform vec3 warnaDasar;',
    'uniform vec3 warnaPuncak;',
    'uniform vec3 arahCahaya;',
    'uniform float kedalaman;',
    'void main(){',
    '  vec3 N = normalize(vN);',
    '  float n = max(dot(N, normalize(arahCahaya)), 0.0);',
    // ambient dinaikkan 0.28 -> 0.42: sisi gelap balok tetap terbaca
    /* Rentang nyala dinaikkan dari 0,55-1,00 ke 0,74-1,00. Di latar gelap
       sisi redup masih terbaca; di kertas terang sisi redup jatuh ke 1,4:1
       dan balok kehilangan bentuk. 0,74 menjaga semua sisi >= 3:1. */
    '  float nyala = 0.74 + 0.26 * n;',
    '  vec3 c = mix(warnaDasar, warnaPuncak, vTerang);',
    // tepi atas (normal mendekati +Y) diberi kilau tipis supaya bentuk
    // balok terbaca sebagai volume, bukan bidang datar
    '  float kilau = pow(max(N.y, 0.0), 3.0) * 0.35;',
    '  c += vec3(kilau);',
    /* Kabut dinaikkan batas bawahnya dari 0,25 -> 0,62. Di tema terang,
       balok jauh yang diredupkan 75% jatuh ke abu-abu 1,75:1 di atas kertas
       dan praktis hilang. 0,62 menjaga bentuknya tetap terbaca. */
    '  float kabut = clamp(1.0 - kedalaman * 0.14, 0.78, 1.0);',
    '  gl_FragColor = vec4(c * nyala * kabut, 1.0);',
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
  gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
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
    warnaDasar: gl.getUniformLocation(prog, 'warnaDasar'),
    warnaPuncak: gl.getUniformLocation(prog, 'warnaPuncak'),
    arahCahaya: gl.getUniformLocation(prog, 'arahCahaya'),
    kedalaman: gl.getUniformLocation(prog, 'kedalaman')
  };

  /* Warna: dasar biru-tinta yang JELAS terpisah dari latar #08090d,
     puncak oranye penuh. Versi pertama memakai 0.29/0.31/0.42 yang hampir
     menyatu dengan latar, sehingga adegan terbaca seperti noda kompresi. */
  /* Palet tema TERANG: dasar biru-tinta pekat supaya balok terbaca di atas
     kertas #faf9f7, puncak oranye aksen #c2410c (4,9:1 di latar kertas). */
  /* Dasar lebih pekat + sedikit biru supaya balok terpisah jelas dari kertas
     hangat. Puncak oranye #c2410c. */
  gl.uniform3f(lokasi.warnaDasar, 0.13, 0.17, 0.26);
  gl.uniform3f(lokasi.warnaPuncak, 0.76, 0.25, 0.05);
  gl.uniform3f(lokasi.arahCahaya, -0.35, 0.9, 0.3);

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

  function segitiga(a, b, c, n, k) {
    POS.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
    for (var i = 0; i < 3; i++) { NRM.push(n[0], n[1], n[2]); TER.push(k); }
  }

  // Balok: alas di (x,z), tinggi h, lebar w. Enam sisi, tiap sisi 2 segitiga.
  function balok(x, z, h, w, k) {
    var a = w / 2;
    var x0 = x - a, x1 = x + a, z0 = z - a, z1 = z + a, y1 = h;

    // atas (paling terang) — normal +Y
    segitiga([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [0, 1, 0], k);
    segitiga([x0, y1, z0], [x1, y1, z1], [x0, y1, z1], [0, 1, 0], k);
    // depan (-Z)
    segitiga([x0, 0, z0], [x1, 0, z0], [x1, y1, z0], [0, 0, -1], k);
    segitiga([x0, 0, z0], [x1, y1, z0], [x0, y1, z0], [0, 0, -1], k);
    // kanan (+X)
    segitiga([x1, 0, z0], [x1, 0, z1], [x1, y1, z1], [1, 0, 0], k);
    segitiga([x1, 0, z0], [x1, y1, z1], [x1, y1, z0], [1, 0, 0], k);
    // kiri (-X)
    segitiga([x0, 0, z1], [x0, 0, z0], [x0, y1, z0], [-1, 0, 0], k);
    segitiga([x0, 0, z1], [x0, y1, z0], [x0, y1, z1], [-1, 0, 0], k);
    // belakang (+Z)
    segitiga([x1, 0, z1], [x0, 0, z1], [x0, y1, z1], [0, 0, 1], k);
    segitiga([x1, 0, z1], [x0, y1, z1], [x1, y1, z1], [0, 0, 1], k);
  }

  // Lantai: satu garis tipis per hari, memanjang ke belakang
  var GARIS = [];
  function garis(a, b) { GARIS.push(a[0], a[1], a[2], b[0], b[1], b[2]); }

  var HARI = data.length || 1;
  var LEBAR_HARI = 1.15;
  var total = 0;
  data.forEach(function (d) { total += (d.v || 0); });
  var puncak = Math.max.apply(null, data.map(function (d) { return d.v || 0; }).concat([1]));

  /* Satu balok per hari, SEMUA di garis x yang sama. Versi sebelumnya
     menaruh balok di x=-0.55 dengan lebar 0.62, sehingga balok terdekat
     membesar dan menabrak teks headline — terbaca sebagai dua aset yang
     ditempel, bukan satu sistem. Sekarang kolomnya ramping dan seragam. */
  data.forEach(function (d, i) {
    var z = (i - (HARI - 1) / 2) * LEBAR_HARI;
    /* Skala 2,6 (dulu 4,2): balok tertinggi dulu menembus headline. Tinggi
       maksimum dibatasi 3,0 supaya puncaknya tetap di bawah garis judul. */
    var tinggi = Math.min(3.0, Math.max(0.10, (d.v || 0) / puncak * 2.6));
    balok(0, z, tinggi, 0.52, Math.min(1, (d.v || 0) / puncak));
    garis([-1.7, 0, z], [1.7, 0, z]);
  });
  // garis lantai memanjang (membentuk bidang, bukan latar gelap kosong)
  [-1.7, -0.85, 0, 0.85, 1.7].forEach(function (x) {
    garis([x, 0, -(HARI * LEBAR_HARI) / 2], [x, 0, (HARI * LEBAR_HARI) / 2]);
  });
  // garis dasar tebal di kaki balok: menandai "lantai nol" — sumbu Y nol
  garis([-1.7, 0.002, (HARI * LEBAR_HARI) / 2 + 0.4],
        [1.7, 0.002, (HARI * LEBAR_HARI) / 2 + 0.4]);

  function buffer(arr, tipe) {
    var b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW);
    return b;
  }
  var bufPos = buffer(POS), bufNrm = buffer(NRM), bufTer = buffer(TER);
  var bufGaris = buffer(GARIS);
  var jmlSegitiga = POS.length / 3;
  var jmlGaris = GARIS.length / 3;

  /* ---------- kamera ---------- */
  var sudut = 0.55;
  var kemiringan = 0.42;   // lebih rendah: balok terlihat tinggi, bukan dilihat dari atas
  var jarak = 9.2;         // cukup dekat untuk terbaca, cukup jauh agar tidak menabrak judul

  function gambar(waktu) {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = kanvas.clientWidth, h = kanvas.clientHeight;
    if (kanvas.width !== w * dpr || kanvas.height !== h * dpr) {
      kanvas.width = w * dpr; kanvas.height = h * dpr;
    }
    gl.viewport(0, 0, kanvas.width, kanvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

    var proj = perspektif(1.15, w / Math.max(h, 1), 0.1, 100);
    // kamera mengorbit pelan; mouse menggeser sudut sedikit
    var a = sudut + (window.__mx || 0) * 0.28;
    var elev = kemiringan + (window.__my || 0) * 0.12;
    var mata = [
      Math.sin(a) * Math.cos(elev) * jarak,
      Math.sin(elev) * jarak + 1.2,
      Math.cos(a) * Math.cos(elev) * jarak
    ];
    /* Pusat pandang digeser ke -X: adegan bergeser ke KANAN layar tanpa
       menabrak teks yang rata kiri. Dulu dipakai transform:translateX pada
       kanvas — itu memotong sisi kiri dan membuat balok terdekat membesar. */
    /* Pusat pandang dinaikkan ke 2,2: seluruh adegan bergeser TURUN sehingga
       puncak balok berhenti di bawah judul, bukan menembusnya. */
    var view = tampak(mata, [-0.9, 2.9, 0], [0, 1, 0]);

    gl.uniformMatrix4fv(lokasi.proj, false, proj);
    gl.uniformMatrix4fv(lokasi.view, false, view);

    // balok
    gl.uniform1f(lokasi.kedalaman, 0.0);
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

    // garis lantai (warna tetap, tipis)
    gl.uniform1f(lokasi.kedalaman, 1.0);
    /* garis lantai: abu tua. Versi tema gelap memakai putih — di atas kertas
       terang garis putih tidak terlihat sama sekali. */
    gl.uniform3f(lokasi.warnaDasar, 0.42, 0.44, 0.50);
    gl.uniform3f(lokasi.warnaPuncak, 0.42, 0.44, 0.50);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufGaris);
    gl.disableVertexAttribArray(lokasi.nrm);
    gl.disableVertexAttribArray(lokasi.kecerahan);
    gl.vertexAttribPointer(lokasi.pos, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.LINES, 0, jmlGaris);

    // posisi label overlay (paling banyak 6x per detik, cukup halus)
    if (!gambar.n || ++gambar.n % 6 === 0) kirimLabel(proj, view, w, h);
  }

  /* Kirim posisi label ke DOM. Dipisah jadi fungsi supaya bisa dipanggil
     SEKALI di luar render loop — penting karena rAF berhenti saat tab tidak
     aktif (document.hidden), dan tanpa panggilan awal label tidak pernah
     muncul sama sekali di kondisi itu. */
  function kirimLabel(proj, view, w, h) {
    if (!document.querySelector('.adegan[data-label]')) return;
    var titik = [];
    data.forEach(function (d, i) {
      var z = (i - (HARI - 1) / 2) * LEBAR_HARI;
      var t = Math.min(3.0, Math.max(0.10, (d.v || 0) / puncak * 2.6));
      titik.push({ p: keLayar([0, t, z], proj, view, w, h), v: d.v, i: i });
    });
    var bawah = keLayar([0, 0, (HARI / 2) * LEBAR_HARI + 0.5], proj, view, w, h);
    var puncakTitik = titik.reduce(function (a, b) {
      return (b.v || 0) > (a.v || 0) ? b : a;
    }, titik[0] || {});
    window.dispatchEvent(new CustomEvent('adegan-posisi', {
      detail: {
        titik: titik, bawah: bawah, puncak: puncakTitik, w: w, h: h,
        tanggalAwal: (data[0].t || '').slice(8) + '/' + (data[0].t || '').slice(5, 7),
        tanggalAkhir: (data[data.length - 1].t || '').slice(8) + '/' +
                      (data[data.length - 1].t || '').slice(5, 7)
      }
    }));
  }

  /* Proyeksi titik dunia -> piksel layar. Dipakai label overlay (sumbu hari
     dan penanda puncak) supaya posisinya benar-benar mengikuti kamera,
     bukan ditebak dengan persentase. */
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
    sudut += 0.000075;
    gambar(now);
    requestAnimationFrame(putar);
  }

  function ukur() {
    // kanvas setinggi induknya; kalau induk belum punya tinggi, pakai viewport
    var r = kanvas.parentElement.getBoundingClientRect();
    kanvas.style.height = Math.max(320, r.height) + 'px';
  }

  /* Kalau tab tidak terlihat, hentikan render (hemat baterai + CPU).
     IntersectionObserver juga dipakai: kalau kanvas jauh di luar layar,
     berhenti. Ini yang membuat latar 3D tidak membebani gulir. */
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

  // mouse memengaruhi sudut (halus, tidak rewel)
  window.addEventListener('pointermove', function (e) {
    if (kurangiGerak) return;
    window.__mx = (e.clientX / window.innerWidth - 0.5) * 2;
    window.__my = (e.clientY / window.innerHeight - 0.5) * 2;
    window.__mv = true;
  }, { passive: true });

  window.addEventListener('resize', function () {
    ukur();
    if (!jalan) gambar(0);
  });

  ukur();

  // kirim posisi label SEKALI sekarang, tanpa menunggu rAF.
  (function sekali() {
    var w = kanvas.clientWidth, h = kanvas.clientHeight;
    if (!w || !h) return;
    var proj = perspektif(1.15, w / Math.max(h, 1), 0.1, 100);
    var elev = kemiringan, a = sudut;
    var mata = [
      Math.sin(a) * Math.cos(elev) * jarak,
      Math.sin(elev) * jarak + 1.2,
      Math.cos(a) * Math.cos(elev) * jarak
    ];
    kirimLabel(proj, tampak(mata, [-0.9, 2.9, 0], [0, 1, 0]), w, h);
  })();

  if (kurangiGerak) {
    // gambar satu bingkai diam; tidak ada animasi sama sekali
    gambar(0);
  } else {
    jalan = true;
    requestAnimationFrame(putar);
  }
})();
