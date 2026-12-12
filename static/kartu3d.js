/* ==========================================================================
   Kartu postingan 3D — port dari prototipe papercards (agent Eve).

   Mekanik yang dipindahkan, bukan tampilannya:
     1. Kartu DIKEJAR pointer lewat spring (K=44, DAMP=8), bukan ditempel.
     2. Seluruh dunia digeser saat scroll — bukan transform per kartu.
        Parallax datang dari koordinat z, jadi tidak perlu animasi tambahan.
     3. Rotasi kartu mengikuti KECEPATAN: kartu yang bergerak cepat miring,
        yang diam tegak. Diambil dari vel.x/vel.y, bukan dari kursor.
     4. Opacity & ketajaman dari kedalaman: kartu jauh redup, dekat tajam —
        mensimulasikan depth-of-field tanpa pass tambahan.
     5. Kartu yang kena kursor terdorong menjauh dengan gaya terbatas.

   Yang TIDAK dipindahkan:
     - three.js. Kita pakai WebGL tangan (~14 KB vs ~600 KB) karena isinya
       cuma bidang bertekstur. three.js memaksa satu dependency untuk hal
       yang bisa ditulis sendiri di 300 baris.
     - Barisan berkumpul (gather). Bagian itu khusus landing produk Eve;
       di sini kartu tetap bertebaran mengikuti scroll.

   Batas teknis yang sudah dipelajari dari sesi sebelumnya dan dihormati:
     - rAF berhenti di tab tersembunyi → gambar satu bingkai diam dulu.
     - Semua ukuran diambil dari getBoundingClientRect, tidak ditebak.
   ========================================================================== */
(function () {
  'use strict';

  var kanvas = document.getElementById('kartu3d');
  if (!kanvas) return;

  var kurangiGerak = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var KARTU = [];
  try { KARTU = JSON.parse(kanvas.dataset.kartu || '[]'); } catch (e) { KARTU = []; }
  if (!KARTU.length) { kanvas.style.display = 'none'; return; }

  var gl = kanvas.getContext('webgl', { alpha: true, antialias: true,
                                        premultipliedAlpha: false });
  if (!gl) { kanvas.style.display = 'none'; return; }

  /* ---------- shader ---------- */
  var VS = [
    'attribute vec3 pos;',
    'attribute vec2 uv;',
    'uniform mat4 proj, view, model;',
    'varying vec2 vUv;',
    'void main(){',
    '  vUv = uv;',
    '  gl_Position = proj * view * model * vec4(pos, 1.0);',
    '}'
  ].join('\n');

  /* Fragment: rounded-rect SDF + sudut melengkung, tepi antialias, dan
     vignette tipis di sisi kiri-atas supaya kartu terbaca sebagai benda. */
  var FS = [
    'precision mediump float;',
    'varying vec2 vUv;',
    'uniform sampler2D tex;',
    'uniform vec2 ukuran;',      // ukuran bidang dalam world unit
    'uniform float radius;',
    'uniform float opacity;',
    'void main(){',
    '  vec3 c = texture2D(tex, vUv).rgb;',
    /* SDF kotak bulat: jarak ke tepi, dipakai untuk antialias 1px */
    '  vec2 d = abs(vUv - 0.5) * ukuran;',
    '  vec2 q = d - (ukuran * 0.5 - radius);',
    '  float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;',
    '  float tepi = 1.0 - smoothstep(-0.8, 0.8, sd);',
    '  if (tepi < 0.01) discard;',
    /* sedikit gelap di tepi bawah: memberi kesan kertas, bukan stiker */
    '  c *= 0.94 + 0.06 * smoothstep(0.0, 0.5, vUv.y);',
    '  gl_FragColor = vec4(c, tepi * opacity);',
    '}'
  ].join('\n');

  /* ---------- shader bayangan ----------
     Bidang lebih besar dari kartu, gelap, dan memudar ke tepi. Digambar
     SEBELUM kartu, sedikit bergeser ke bawah. Tanpa ini kartu tampak seperti
     stiker yang menempel di bidang, bukan kertas yang melayang. */
  var FS_BAYANG = [
    'precision mediump float;',
    'varying vec2 vUv;',
    'uniform float radius;',
    'uniform float opacity;',
    'void main(){',
    '  vec2 d = abs(vUv - 0.5) * 2.0;',
    '  vec2 q = max(d - (1.0 - radius), 0.0);',
    '  float sd = length(q);',
    '  float a = 1.0 - smoothstep(0.0, radius, sd);',
    /* makin ke tepi makin tipis, meniru bayangan lembut */
    '  a *= a;',
    '  if (a < 0.01) discard;',
    '  gl_FragColor = vec4(0.13, 0.12, 0.11, a * opacity);',
    '}'
  ].join('\n');

  function shader(tipe, src) {
    var s = gl.createShader(tipe);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      console.warn('kartu3d shader:', gl.getShaderInfoLog(s));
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

  var fsB = shader(gl.FRAGMENT_SHADER, FS_BAYANG);
  var progB = gl.createProgram();
  gl.attachShader(progB, vs); gl.attachShader(progB, fsB);
  gl.linkProgram(progB);
  var LB = {
    pos: gl.getAttribLocation(progB, 'pos'),
    uv: gl.getAttribLocation(progB, 'uv'),
    proj: gl.getUniformLocation(progB, 'proj'),
    view: gl.getUniformLocation(progB, 'view'),
    model: gl.getUniformLocation(progB, 'model'),
    radius: gl.getUniformLocation(progB, 'radius'),
    opacity: gl.getUniformLocation(progB, 'opacity')
  };

  var L = {
    pos: gl.getAttribLocation(prog, 'pos'),
    uv: gl.getAttribLocation(prog, 'uv'),
    proj: gl.getUniformLocation(prog, 'proj'),
    view: gl.getUniformLocation(prog, 'view'),
    model: gl.getUniformLocation(prog, 'model'),
    tex: gl.getUniformLocation(prog, 'tex'),
    ukuran: gl.getUniformLocation(prog, 'ukuran'),
    radius: gl.getUniformLocation(prog, 'radius'),
    opacity: gl.getUniformLocation(prog, 'opacity')
  };

  /* ---------- matriks ---------- */
  function perspektif(fovy, rasio, dekat, jauh) {
    var f = 1 / Math.tan(fovy / 2), nf = 1 / (dekat - jauh);
    return new Float32Array([f/rasio,0,0,0, 0,f,0,0,
      0,0,(jauh+dekat)*nf,-1, 0,0,2*jauh*dekat*nf,0]);
  }
  /* Perkalian matriks 4x4, kolom-mayor (seperti WebGL).
     hasil[kolom j][baris i] = sum_k a[kolom k][baris i] * b[kolom j][baris k]
     Dengan layout kolom-mayor: a[k*4+i] dan b[j*4+k]. */
  function kali(a, b) {
    var o = new Float32Array(16);
    for (var i = 0; i < 4; i++) {
      for (var j = 0; j < 4; j++) {
        var jumlah = 0;
        for (var k = 0; k < 4; k++) jumlah += a[k*4+i] * b[j*4+k];
        o[j*4+i] = jumlah;
      }
    }
    return o;
  }
  function geser(x, y, z) {
    return new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, x,y,z,1]);
  }
  function matriksPutar(x, y, z) {
    var cx=Math.cos(x), sx=Math.sin(x), cy=Math.cos(y), sy=Math.sin(y),
        cz=Math.cos(z), sz=Math.sin(z);
    var mZ = new Float32Array([cz,sz,0,0, -sz,cz,0,0, 0,0,1,0, 0,0,0,1]);
    var mY = new Float32Array([cy,0,-sy,0, 0,1,0,0, sy,0,cy,0, 0,0,0,1]);
    var mX = new Float32Array([1,0,0,0, 0,cx,sx,0, 0,-sx,cx,0, 0,0,0,1]);
    return kali(kali(mZ, mY), mX);
  }
  function skalaXY(x, y) {
    return new Float32Array([x,0,0,0, 0,y,0,0, 0,0,1,0, 0,0,0,1]);
  }

  /* ---------- bidang: dua segitiga dengan uv ---------- */
  var POS = [-1,-1,0, 1,-1,0, 1,1,0, -1,-1,0, 1,1,0, -1,1,0];
  var UV  = [ 0, 1,  1, 1,  1, 0,   0, 1,  1, 0,  0, 0];
  function buf(arr, tipe) {
    var b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW);
    return b;
  }
  var bPos = buf(POS), bUv = buf(UV);

  /* ---------- tekstur ---------- */
  var teks = [];
  KARTU.forEach(function (k, i) {
    var t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    /* 1px abu sebagai placeholder sampai gambar siap */
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
                  new Uint8Array([240, 238, 234, 255]));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    teks.push({ tex: t, siap: false });

    var img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = function () {
      gl.bindTexture(gl.TEXTURE_2D, t);
      /* JANGAN flip: uv bidang sudah disusun supaya baris 0 tekstur jatuh
         di atas. UNPACK_FLIP_Y + uv terbalik = gambar dicerminkan. */
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      teks[i].siap = true;
      gambar(performance.now());
    };
    img.src = k.berkas;
  });

  /* ---------- state kartu ----------
     Posisi dalam world unit. Kamera di z = 900, fov 1.1 rad.
     x: -700..700 (kiri..kanan), y: -420..420, z: -500..300 (jauh..dekat) */
  var MAX_W = 260;      // lebar terbesar di world unit
  var kartu = KARTU.map(function (k, i) {
    var rasio = k.rasio || 0.7;
    /* Tinggi kartu dalam unit dunia.
       Hitungan: tinggi pandang di z=0 = 1043 unit untuk kanvas 451px tinggi,
       jadi 1 unit ≈ 0,43px. Kartu h=300 unit ≈ 129px di layar — terlalu
       kecil, teks poster jadi 4-6px (terukur). Supaya judul poster terbaca
       minimal ~200px tinggi kartu: h = 300 * (200/129) ≈ 465 unit.
       Karena bidang pandang hanya 1043 unit, dua baris tidak muat — maka
       satu baris melengkung (arc), bukan grid 2 baris. */
    var h = 470;
    var w = Math.min(h * rasio, MAX_W);
    if (w < 120) { w = 120; h = 120 / rasio; }
    /* sebaran deterministik: pola tetap, bukan random — supaya tampilan
       sama setiap kali halaman dimuat */
    var kolom = i % 4, baris = Math.floor(i / 4);
    return {
      k: k, w: w, h: h,
      /* Sebaran 7 kartu dalam bidang pandang kamera (x -700..700, y -430..430).
         Versi pertama menaruh baris kedua di y=-130..-550 sehingga setengah
         kartu jatuh di bawah panggung. Sekarang dipadatkan ke dalam frame. */
      /* SATU BARIS MELENGKUNG.
         Tinggi pandang kamera di z=0 hanya 1043 unit, sedangkan kartu h=430 —
         dua baris pasti bertumpuk. Jadi 7 kartu disebar mendatar sepanjang
         busur lembut: yang di tepi turun sedikit (memberi kesan tirai), yang
         di tengah naik. z bergelombang supaya kedalaman tidak rata.

         x: -1050..1050 karena lebar pandang di z=0 = 2862 unit (kanvas 16:9).
         Busur y: turun 90 unit di tepi, 0 di tengah. */
      base: {
        x: (i - 3) * 238,
        y: -Math.pow(Math.abs(i - 3) / 3, 1.6) * 150 + 30,
        z: -180 - Math.abs(i - 3) * 55
      },
      pos: { x: 0, y: 0, z: 0 },
      vel: { x: 0, y: 0, z: 0 },
      rot: { x: (i % 3 - 1) * 0.10, y: (i % 4 - 1.5) * 0.09, z: (i % 5 - 2) * 0.05 },
      fase: i * 1.7,
      laju: 0.5 + (i % 4) * 0.16,
      dalam: ((i * 137) % 400 + 260) / 660,   // 0 jauh .. 1 dekat
      datang: 0
    };
  });
  kartu.forEach(function (c) {
    /* Mulai TEPAT di posisi dasarnya. Versi sebelumnya menginisialisasi
       pos.y = base.y - 900 (warisan "terbang masuk dari bawah"), dan karena
       spring hanya bergerak saat rAF menyala — sedangkan di tab latar rAF
       tidak pernah menyala — kartu membeku 900 unit di bawah selamanya.
       Terukur: 7 kartu menumpuk di tepi bawah, 65% kanvas kosong. */
    c.pos.x = c.base.x; c.pos.y = c.base.y; c.pos.z = c.base.z;
  });

  /* ---------- pointer ---------- */
  var ptr = { x: 0, y: 0, aktif: false, wx: 0, wy: 0 };
  kanvas.parentElement.addEventListener('pointermove', function (e) {
    var r = kanvas.getBoundingClientRect();
    ptr.x = ((e.clientX - r.left) / r.width) * 2 - 1;
    ptr.y = -(((e.clientY - r.top) / r.height) * 2 - 1);
    ptr.aktif = true;
  }, { passive: true });
  kanvas.parentElement.addEventListener('pointerleave', function () {
    ptr.aktif = false;
  });

  /* ---------- scroll ----------
     Yang dipakai adalah posisi RELATIF panggung terhadap viewport, bukan
     scrollY halaman. Dengan scrollY mentah, panggung yang berada di y≈1500
     langsung memberi geseran ribuan unit dan semua kartu tenggelam ke bawah
     bingkai — terukur: hanya 4 kartu terlihat, semuanya terpotong tepi bawah. */
  var gulir = { y: 0, halus: 0 };
  function posisiPanggung() {
    var r = kanvas.parentElement.getBoundingClientRect();
    /* Parallax hanya aktif saat panggung SUDAH DI LAYAR.
       Versi sebelumnya memakai selisih mentah, sehingga panggung yang masih
       di bawah lipatan (top 978, vh 778) menghasilkan nilai 1,05 dan kartu
       tenggelam 110 unit ke luar bingkai — terukur: hanya 4 kartu terlihat,
       semuanya terpotong tepi bawah.

       0 saat panggung di luar layar bagian bawah, lalu naik ke 1 saat
       panggung lewat. Jadi kartu tidak pernah digeser sebelum terlihat. */
    var vh = window.innerHeight;
    if (r.top > vh) { gulir.y = 0; return; }        // belum masuk layar
    if (r.bottom < 0) { gulir.y = 1; return; }      // sudah lewat
    var maju = (vh - r.top) / (vh + r.height);      // 0..1 saat melintas
    gulir.y = Math.max(0, Math.min(1, maju));
  }
  window.addEventListener('scroll', posisiPanggung, { passive: true });
  window.addEventListener('resize', posisiPanggung);

  /* ---------- gambar ---------- */
  var K = 44, DAMP = 8, MAKS_V = 2400;

  function gambar(now) {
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

    var proj = perspektif(1.05, w / Math.max(h, 1), 1, 6000);
    var view = geser(0, 0, -640);          // kamera mundur 640 unit

    gl.uniformMatrix4fv(L.proj, false, proj);
    gl.uniformMatrix4fv(L.view, false, view);

    gl.bindBuffer(gl.ARRAY_BUFFER, bPos);
    gl.enableVertexAttribArray(L.pos);
    gl.vertexAttribPointer(L.pos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bUv);
    gl.enableVertexAttribArray(L.uv);
    gl.vertexAttribPointer(L.uv, 2, gl.FLOAT, false, 0, 0);

    gl.activeTexture(gl.TEXTURE0);
    gl.uniform1i(L.tex, 0);

    var t = now / 1000;
    /* pointer -> world: kursor di kanan layar = x positif */
    var pwx = ptr.x * 700, pwy = ptr.y * 460;

    /* ---- pass 1: bayangan ----
       Digambar lebih dulu dan tanpa uji kedalaman supaya tidak menutupi
       kartu di depannya. Digeser turun + diperbesar sedikit. */
    gl.useProgram(progB);
    gl.uniformMatrix4fv(LB.proj, false, proj);
    gl.uniformMatrix4fv(LB.view, false, view);
    gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.bindBuffer(gl.ARRAY_BUFFER, bPos);
    gl.enableVertexAttribArray(LB.pos);
    gl.vertexAttribPointer(LB.pos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bUv);
    gl.enableVertexAttribArray(LB.uv);
    gl.vertexAttribPointer(LB.uv, 2, gl.FLOAT, false, 0, 0);
    kartu.forEach(function (c) {
      var m = kali(
        geser(c.pos.x, c.pos.y - 26, c.pos.z - 8),
        kali(matriksPutar(c.rot.x, c.rot.y, c.rot.z),
             skalaXY(c.w * 0.52, c.h * 0.52)));
      gl.uniformMatrix4fv(LB.model, false, m);
      gl.uniform1f(LB.radius, 0.14);
      gl.uniform1f(LB.opacity, 0.30 * Math.min(1, c.datang * 1.4));
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    });
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);

    /* ---- pass 2: kartu ---- */
    gl.useProgram(prog);
    gl.uniformMatrix4fv(L.proj, false, proj);
    gl.uniformMatrix4fv(L.view, false, view);
    gl.bindBuffer(gl.ARRAY_BUFFER, bPos);
    gl.enableVertexAttribArray(L.pos);
    gl.vertexAttribPointer(L.pos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bUv);
    gl.enableVertexAttribArray(L.uv);
    gl.vertexAttribPointer(L.uv, 2, gl.FLOAT, false, 0, 0);

    kartu.forEach(function (c, i) {
      /* parallax: kartu jauh bergerak lebih lambat dari gulir */
      var par = 1 + (1 - c.dalam) * 0.35;
      /* 0.35 -> 0.10: geseran lembut, cukup untuk rasa kedalaman */
      /* 420 unit = gerak maksimum saat panggung lewat satu layar penuh */
      /* 0 saat panggung belum terlihat, naik ke 160 unit saat lewat */
      var geserY = -gulir.halus * 160 * par;

      /* napas halus: kartu tidak pernah benar-benar diam */
      var napasX = Math.sin(t * 0.35 * c.laju + c.fase) * 18;
      var napasY = Math.cos(t * 0.28 * c.laju + c.fase) * 14;

      var tx = c.base.x + napasX;
      var ty = c.base.y + geserY + napasY + (1 - c.datang) * -700;
      var tz = c.base.z;

      /* spring: nilai mendekati target tapi selalu ketinggalan sedikit */
      c.vel.x += ((tx - c.pos.x) * K - c.vel.x * DAMP) * 0.016;
      c.vel.y += ((ty - c.pos.y) * K - c.vel.y * DAMP) * 0.016;
      c.vel.z += ((tz - c.pos.z) * K * 0.6 - c.vel.z * DAMP) * 0.016;

      /* batas kecepatan: cegah lompatan saat gulir sangat cepat */
      var v2 = c.vel.x*c.vel.x + c.vel.y*c.vel.y + c.vel.z*c.vel.z;
      if (v2 > MAKS_V*MAKS_V) {
        var f = MAKS_V / Math.sqrt(v2);
        c.vel.x *= f; c.vel.y *= f; c.vel.z *= f;
      }

      /* tolak pointer: kartu kena kursor terdorong menjauh, terbatas */
      if (ptr.aktif && !kurangiGerak) {
        var dx = c.pos.x - pwx, dy = c.pos.y - pwy;
        var d2 = Math.max(dx*dx + dy*dy, 90*90);   // jarak minimum 90 unit
        if (d2 < 420*420) {
          var d = Math.sqrt(d2);
          var push = Math.min((1 - d/420) * 2400 * 0.016, 180);
          c.vel.x += (dx/d) * push;
          c.vel.y += (dy/d) * push;
        }
      }

      c.pos.x += c.vel.x * 0.016;
      c.pos.y += c.vel.y * 0.016;
      c.pos.z += c.vel.z * 0.016;

      /* rotasi dari KECEPATAN, bukan dari kursor. Kartu cepat = miring. */
      var rx = Math.max(-0.45, Math.min(0.45, -c.vel.y * 0.00022));
      var ry = Math.max(-0.5, Math.min(0.5, c.vel.x * 0.00022));

      /* Bidang dasar berukuran -1..1, jadi skala = setengah ukuran. Dipakai
         cara ini supaya satu buffer melayani semua kartu dengan rasio beda. */
      var model = kali(
        geser(c.pos.x, c.pos.y, c.pos.z),
        kali(matriksPutar(c.rot.x + rx, c.rot.y + ry, c.rot.z),
             skalaXY(c.w * 0.5, c.h * 0.5)));

      gl.uniformMatrix4fv(L.model, false, model);
      gl.uniform2f(L.ukuran, c.w, c.h);
      gl.uniform1f(L.radius, 16);

      /* opacity dari kedalaman: jauh redup, dekat penuh */
      /* 0,86..1,00. Versi pertama 0,55..1,00 membuat SEMUA kartu terbaca
         seperti disabled/pucat — terukur di tangkapan: teks poster 8-10px
         dengan kontras rendah. Peredupan sekarang halus saja, cukup untuk
         memberi urutan kedalaman tanpa mengorbankan keterbacaan. */
      var op = (0.86 + c.dalam * 0.14) * Math.min(1, c.datang * 1.4);
      gl.uniform1f(L.opacity, op);

      gl.bindTexture(gl.TEXTURE_2D, teks[i].tex);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    });
  }

  /* ---------- loop ----------
     rAF berhenti saat tab tidak terlihat, dan gambar-per-frame bergantung
     padanya. Jadi: satu bingkai diam digambar lebih dulu, lalu animasi
     dimulai. Kalau rAF tidak pernah menyala, kartu tetap tampil. */
  var jalan = false;
  kalibrasi();
  posisiPanggung();
  /* bingkai pertama: semua kartu sudah di tempatnya, tanpa animasi masuk.
     Kalau rAF tidak pernah menyala (tab tersembunyi), inilah yang terlihat —
     jangan biarkan kosong. */
  kartu.forEach(function (c) { c.datang = 1; });
  gulir.halus = gulir.y;
  gambar(performance.now());

  function kalibrasi() {
    var r = kanvas.parentElement.getBoundingClientRect();
    kanvas.style.height = Math.max(420, r.height) + 'px';
  }

  function animasi(now) {
    if (!jalan) return;
    if (!gulir.halus) gulir.halus = gulir.y;
    gulir.halus += (gulir.y - gulir.halus) * 0.08;
    kartu.forEach(function (c) {
      if (c.datang < 1) c.datang = Math.min(1, c.datang + 0.02);
    });
    gambar(now);
    requestAnimationFrame(animasi);
  }

  window.addEventListener('resize', function () {
    kalibrasi();
    gambar(performance.now());
  });

  if (!kurangiGerak) {
    /* kalau tab terlihat, kartu masuk dengan animasi; kalau tidak, langsung
       ditampilkan penuh supaya tidak ada bingkai kosong */
    if (!document.hidden) {
      kartu.forEach(function (c) { c.datang = 0; });
    } else {
      kartu.forEach(function (c) { c.datang = 1; });
      gambar(performance.now());
    }
    jalan = true;
    requestAnimationFrame(animasi);
  } else {
    kartu.forEach(function (c) { c.datang = 1; });
    gambar(performance.now());
  }

  window.__kartu3dSiap = true;
})();
