"""Dashboard Monitoring Kinerja Dosen — UBBG.

Flask. Logika data ada di summary.py; berkas ini hanya lapisan HTTP.
Tidak ada angka contoh: semua dari ubbg.db.

Dev    : python3 app.py            -> http://127.0.0.1:8110
Produksi: gunicorn -w 4 -b 127.0.0.1:8110 app:app
"""
import csv, datetime, io, json, os, sqlite3, sys, urllib.parse
import db
from markupsafe import escape

from flask import (Flask, Response, flash, make_response, redirect,
                   render_template, request, send_from_directory, session,
                   url_for)

import akun_input
import auth
import chart
import kredensial
import notif
import summary as smod
from summary import DB, HERE, link_post, summary

app = Flask(__name__)
# kunci sesi: dipakai untuk login & flash. WAJIB diganti di produksi via env.
app.secret_key = os.environ.get("SECRET_KEY") or "dev-jangan-dipakai-di-produksi"

# Cookie sesi: tidak bisa dibaca JavaScript, tidak ikut terkirim dari situs
# lain. `secure` hanya saat HTTPS supaya dev di http tetap jalan.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("HTTPS")),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
)

# Kalau SECRET_KEY masih nilai dev, sesi bisa dipalsukan siapa pun yang tahu
# string-nya. Jangan diamkan: beri peringatan jelas saat aplikasi dipakai.
# Akun layanan tertanam dibuat/diselaraskan saat start. Kalau kunci tidak
# tersedia, tidak ada yang dibuat — pilihan yang sah untuk instalasi tanpa
# pintu darurat.
def _sinkron_jenis():
    """Selaraskan kolom `akun.jenis` dengan config.json sekali saat start.

    Kenapa perlu: config.json adalah sumber kebenaran untuk *klasifikasi*
    (dosen/prodi/pembanding), sementara tabel `akun` adalah sumber kebenaran
    untuk *daftar* akun yang dipindai. Dua hal itu bisa berpisah — akun prodi
    dulu masuk DB lewat collector tanpa pernah tercatat di config, sehingga
    tidak ada cara sah membedakan akun dosen dari akun prodi.

    Baris yang tidak ada di config dibiarkan apa adanya: pengguna bisa
    menambah akun lewat /data-dosen kapan saja, dan itu tidak boleh dihapus
    oleh proses start.

    Fungsi ini HANYA menyentuh kolom `jenis`. Dulu versi pertamanya ikut
    menimpa `nama`, dan akibatnya nama di DB berubah jadi versi config —
    memecah pengelompokan post per dosen dan membuat uji kualitas gagal
    karena mencari nama yang sudah tidak ada. Nama adalah milik tabel `akun`
    (diubah lewat /data-dosen), bukan milik config.
    """
    try:
        konek = db.buka_siap(DB)
    except Exception as e:
        print(f"PERINGATAN: sinkron jenis akun dilewati: {e}", file=sys.stderr)
        return
    try:
        for a in smod.CFG.get("accounts", []):
            jenis = (a.get("jenis") or "dosen").strip().lower()
            if jenis not in {"dosen", "prodi", "pembanding"}:
                jenis = "dosen"
            # Kunci di config.json adalah `ig`/`tiktok`/`facebook`, sedangkan
            # kolom `akun.platform` memakai `instagram`. Memakai nama kolom
            # sebagai kunci config membuat update tidak pernah cocok dan
            # klasifikasi diam-diam tidak berubah.
            for kunci, plat in (("ig", "instagram"), ("tiktok", "tiktok"),
                                ("facebook", "facebook")):
                u = (a.get(kunci) or "").strip().lower()
                if not u:
                    continue
                konek.execute(
                    "update akun set jenis=? where platform=? and username=?",
                    (jenis, plat, u))
        konek.commit()
    finally:
        konek.close()


try:
    # Skema tabel pengguna dibuat TANPA syarat. Dulu ini hanya terjadi di
    # dalam pastikan_developer(), which returns early kalau kunci tidak ada —
    # sehingga instalasi baru tidak punya tabel `pengguna` sama sekali dan
    # login pertama gagal 500.
    auth.siapkan()
    auth.pastikan_developer()
    _sinkron_jenis()
except Exception as _e:
    print(f"PERINGATAN: akun layanan gagal disiapkan: {_e}", file=sys.stderr)

if app.secret_key == "dev-jangan-dipakai-di-produksi":
    print("PERINGATAN: SECRET_KEY masih default. Set env SECRET_KEY sebelum "
          "dipakai di server.", file=sys.stderr)


# ---------------- filter & helper Jinja ----------------
def _inisial(nama):
    """Inisial 2 huruf dari nama orang Indonesia, gelar dibuang.

    Versi lama ambil huruf pertama + huruf TERAKHIR: "T Mukhroji AshSigili"
    jadi "TA" (dari "AshSigili"). Yang benar "TM" — "T" itu gelar Aceh
    (Teuku), jadi tetap dihitung.

    Aturan: buang token bergelar bertitik ("Dr.", "H.", "M.Kom", "S.Kom"),
    lalu ambil inisial dua token pertama. Nama satu kata -> dua huruf awal.
    """
    bagian = [b for b in (nama or "").replace(",", " ").split() if b]
    if not bagian:
        return "?"
    # gelar/derajat hampir selalu mengandung titik; nama orang jarang
    kata = [b for b in bagian if "." not in b] or bagian
    if len(kata) == 1:
        return kata[0][:2].upper()
    return (kata[0][0] + kata[1][0]).upper()


def _warna_inisial(nama):
    """Warna stabil per nama, dari palet violet-biru yang serasi dengan tema."""
    palet = ["#1e3a8a", "#ea580c", "#0EA5E9", "#22C55E", "#F59E0B", "#EC4899"]
    return palet[sum(ord(c) for c in (nama or "?")) % len(palet)]


app.jinja_env.filters["rupiah"] = chart.rupiah
app.jinja_env.filters["pct"] = chart.pct
app.jinja_env.filters["inisial"] = _inisial
app.jinja_env.filters["sparkline"] = chart.sparkline
app.jinja_env.filters["sum_bobot"] = lambda b: sum(
    b[k] for k in ("konten", "jangkauan", "engagement", "kualitas", "pmb"))


# ---------------- konteks bersama ----------------
# Proteksi CSRF tanpa dependency: form POST hanya diterima kalau Origin/Referer
# berasal dari host yang sama. Form lintas-situs akan ditolak.
def _asal_sah():
    if request.method != "POST":
        return True
    asal = request.headers.get("Origin") or request.headers.get("Referer") or ""
    if not asal:
        # tidak ada header: hanya izinkan kalau bukan dari browser (curl/test)
        return True
    return asal.startswith(request.host_url.rstrip("/"))


@app.before_request
def periksa_csrf():
    if not _asal_sah():
        return "Permintaan ditolak: asal tidak cocok (CSRF).", 403
    return None


# ---------------- login & sesi ----------------
# Rute yang boleh diakses TANPA login. Semua rute lain terkunci — pendekatan
# "kunci semua, kecualikan sedikit" jauh lebih aman daripada menambah
# @login_required satu per satu (mudah lupa saat menambah rute).
#
# `favicon` WAJIB di sini: browser memintanya sebelum pengguna masuk. Kalau
# ikut dialihkan ke /login, halaman login sendiri tampil tanpa ikon.
# `landing` ikut bebas: itu halaman publik. Tanpa ini, "/" mengalihkan ke
# login lagi dan halaman publiknya tidak pernah terlihat.
BEBAS_LOGIN = {"landing", "login", "static", "favicon"}


@app.before_request
def wajib_login():
    if request.endpoint in BEBAS_LOGIN:
        return None
    if request.endpoint is None:      # rute tidak ada -> biar 404 yang jawab
        return None
    if session.get("user"):
        return None
    # simpan tujuan supaya setelah login kembali ke halaman yang diminta
    if request.method == "GET":
        return redirect(url_for("login", lanjut=request.full_path.rstrip("?")))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    lanjut = request.values.get("lanjut") or ""
    # hanya izinkan tujuan internal: cegah open redirect ke situs luar
    if not lanjut.startswith("/") or lanjut.startswith("//"):
        lanjut = ""

    if session.get("user"):
        return redirect(lanjut or url_for("dashboard"))

    # Ringkasan di panel kiri memakai angka NYATA dari DB, bukan hiasan.
    # Dibungkus try: kalau DB belum siap, halaman login tetap harus bisa dibuka.
    try:
        d = summary()
        # Jumlah dosen HARUS dari angka yang sama dengan kartu KPI, bukan dari
        # config.json. Dulu di sini dipakai CFG["accounts"], sehingga panel
        # login menampilkan 4 dosen sementara dashboard menampilkan 4/5.
        ringkas = {
            "jumlah_dosen": (d.get("kpi", {}).get("target", {})
                             .get("dosen_terdaftar")
                             or len(d.get("dosen") or [])),
            "jumlah_akun": d.get("jumlah_akun") or 0,
            "jumlah_konten": d.get("kpi", {}).get("konten", 0),
            "periode": d.get("periode") or "-",
            "snapshot": d.get("snapshot"),
        }
    except Exception:
        ringkas = {"jumlah_dosen": 0, "jumlah_akun": 0, "jumlah_konten": 0,
                   "periode": "-", "snapshot": None}

    salah, kunci_sisa, isi_user = None, 0, ""
    if request.method == "POST":
        isi_user = (request.form.get("user") or "").strip()
        ok, nama, peran, kunci_sisa = auth.cek(isi_user, request.form.get("sandi"))
        if ok:
            session.clear()                     # cegah session fixation
            session["user"] = isi_user.lower()
            session["nama"] = nama
            session["peran"] = peran
            session.permanent = False
            return redirect(lanjut or url_for("dashboard"))
        salah = ("Terlalu banyak percobaan. Tunggu sebentar."
                 if kunci_sisa else "Nama pengguna atau sandi salah.")
        flash(salah)

    return render_template("login.html", lanjut=lanjut, isi_user=isi_user,
                           kunci_sisa=kunci_sisa, **ringkas), (429 if kunci_sisa else 200)


@app.route("/keluar", methods=["POST"])
def keluar():
    session.clear()
    return redirect(url_for("login"))


# ---------------- developer: info pembuat aplikasi ----------------
@app.route("/developer", methods=["GET", "POST"])
def developer():
    """Info pembuat aplikasi. Angka diambil saat runtime supaya tidak basi."""
    import platform as _platform, subprocess, glob
    from importlib.metadata import version as _v

    akar = os.path.dirname(os.path.abspath(__file__))

    def _jalankan(*cmd):
        try:
            return subprocess.run(cmd, cwd=akar, capture_output=True, text=True,
                                  timeout=4).stdout.strip()
        except Exception:
            return ""

    def _versi(nama):
        try:
            return _v(nama)
        except Exception:
            return "—"

    baris = 0
    for pola in ("*.py", "templates/*.html", "static/*.css", "static/*.js", "alat/*.py"):
        for f in glob.glob(os.path.join(akar, pola)):
            try:
                baris += sum(1 for _ in open(f, encoding="utf-8"))
            except OSError:
                pass

    # ---- token Apify: hanya untuk peran pengelola ----
    # Token TIDAK PERNAH dirender utuh. Template hanya menerima bentuk
    # bertopeng; nilai asli tetap di server.
    boleh_kelola = _perlu_kelola()

    if request.method == "POST":
        if not boleh_kelola:
            flash("Hanya Ketua Program Studi atau Administrator yang boleh "
                  "mengubah token API.")
            return redirect(url_for("developer"))

        aksi = (request.form.get("aksi") or "").strip()
        if aksi == "simpan":
            ok, pesan = kredensial.simpan(request.form.get("token"))
            flash(pesan, "ok" if ok else "gagal")
        elif aksi == "hapus":
            ok, pesan = kredensial.hapus()
            flash(pesan, "ok" if ok else "gagal")
        elif aksi == "uji":
            token, _ = kredensial.baca()
            h = kredensial.cek_apify(token)
            flash(("Token berlaku — akun " + h["user"] + ", paket " + str(h["paket"]))
                  if h["ok"] else ("Token gagal diuji: " + str(h["pesan"])),
                  "ok" if h["ok"] else "gagal")
        else:
            flash("Aksi tidak dikenal.", "gagal")
        return redirect(url_for("developer"))

    token, sumber = kredensial.baca()
    # Diuji hanya kalau diminta lewat ?uji=1 — supaya halaman tidak lambat
    # setiap kali dibuka karena menunggu jaringan.
    hasil_uji = kredensial.cek_apify(token) if request.args.get("uji") == "1" else None

    return render_template(
        "developer.html",
        **konteks("developer", summary()),
        tumpukan=[
            {"nama": "Python", "versi": _platform.python_version()},
            {"nama": "Flask", "versi": _versi("flask")},
            {"nama": "SQLite", "versi": sqlite3.sqlite_version},
            {"nama": "Jinja2", "versi": _versi("jinja2")},
        ],
        commit=_jalankan("git", "rev-list", "--count", "HEAD") or "—",
        sha=_jalankan("git", "rev-parse", "--short", "HEAD") or "—",
        baris=baris,
        boleh_kelola=boleh_kelola,
        token_topeng=kredensial.topeng(token),
        token_sumber=sumber,
        token_izin=kredensial.izin_berkas(),
        hasil_uji=hasil_uji,
    )


# ---------------- pengaturan: kelola akun pengguna ----------------
# Peran yang bisa DIBERIKAN lewat UI. "Developer" sengaja tidak ada di sini:
# peran itu hanya milik akun tertanam, dan menawarkannya di dropdown berarti
# pengelola bisa membuat akun "developer" lain — menghilangkan gunanya akun
# yang tidak bisa dihapus.
PERAN = ("Ketua Program Studi", "Administrator", "Operator BTIK", "Pimpinan")
PERAN_TERLARANG = {"Developer"}


def _perlu_kelola():
    """Hanya peran yang boleh mengelola akun.

    Kenapa diperiksa: tanpa ini, akun Operator BTIK bisa membuat akun baru
    (termasuk memberi dirinya peran lebih tinggi) lalu memakai aplikasi
    melebihi kewenangannya.
    """
    return session.get("peran") in ("Ketua Program Studi", "Administrator",
                                    "Developer")


def _tolak_kelola(aksi):
    """Gerbang tunggal untuk semua aksi yang mengubah data.

    Dulu cek peran hanya dipasang di sebagian rute: /pengaturan, /developer,
    dan /tarik-data. Akibatnya peran "Operator BTIK" dan "Pimpinan" masih bisa
    POST ke /data-dosen (menghapus akun beserta seluruh post-nya) dan ke
    /target (mengubah bobot penilaian). Keduanya mengubah dasar penilaian
    orang, jadi wajib peran pengelola.

    Satu fungsi dipakai bersama supaya rute baru tidak bisa lupa.
    """
    if _perlu_kelola():
        return None
    flash(f"Hanya Ketua Program Studi, Administrator, atau Developer "
          f"yang boleh {aksi}.", "gagal")
    return redirect(url_for("dashboard"))


@app.route("/tarik-data", methods=["POST"])
def tarik_data():
    """Tarik data sekarang untuk akun yang belum punya post.

    Kenapa ini ada: setelah menambah akun lewat UI, data baru masuk pada
    jadwal cron berikutnya (07:00/14:00/19:00). Untuk 20-30 akun baru,
    menunggu 3 jam itu melelahkan dan bikin orang mengira sistemnya gagal.
    Tombol ini hanya menarik akun yang BELUM punya post, supaya tidak
    membakar kredit untuk akun yang datanya sudah ada.
    """
    if not _perlu_kelola():
        flash("Hanya Ketua Program Studi atau Administrator yang boleh "
              "menarik data.", "gagal")
        return redirect(url_for("data_dosen"))

    konek = db.buka_siap(DB)
    # db.buka() tidak memasang row_factory; tanpa ini dict(r) gagal karena
    # sqlite3.Row default berupa tuple.
    konek.row_factory = sqlite3.Row
    belum = [dict(r) for r in konek.execute("""
        select a.id, a.nama, a.platform, a.username from akun a
        where not exists (select 1 from post p where p.akun_id = a.id)
          and coalesce(a.username, '') <> ''
        order by a.nama""")]
    konek.close()

    if not belum:
        flash("Semua akun sudah punya data. Tarikan berikutnya sesuai jadwal.")
        return redirect(url_for("data_dosen"))

    import subprocess
    platform = sorted({x["platform"] for x in belum})
    hasil = []
    for plat in platform:
        try:
            r = subprocess.run(
                [sys.executable, "collect.py", "--platform", plat],
                cwd=HERE, capture_output=True, text=True, timeout=240,
                env=dict(os.environ, UBBG_DB=DB))
            baris = [x for x in (r.stdout or "").splitlines() if x.strip()]
            hasil.append(f"{plat}: {baris[0] if baris else 'selesai'}")
            if r.returncode != 0:
                hasil[-1] += " (gagal)"
        except subprocess.TimeoutExpired:
            hasil.append(f"{plat}: melebihi 4 menit")
        except Exception as e:
            hasil.append(f"{plat}: {type(e).__name__}")

    flash(f"Tarik data untuk {len(belum)} akun — " + "; ".join(hasil)
          + ". Buka halaman ini lagi untuk melihat hasilnya.", "ok")
    return redirect(url_for("data_dosen"))


@app.route("/cari")
def cari():
    """Pencarian global: dosen, akun, dan post.

    Kenapa endpoint, bukan hanya menyaring baris tabel: pencarian lama hanya
    menyembunyikan baris yang sudah ada di halaman (atribut data-cari). Di
    halaman tanpa tabel (Pengaturan, Target, Laporan) mengetik tidak
    melakukan apa pun — terlihat rusak.

    Hasil dikembalikan sebagai JSON kecil; UI menampilkan daftar di bawah
    kotak cari.
    """
    q = (request.args.get("q") or "").strip().lower()
    if len(q) < 2:
        return {"hasil": [], "pesan": "ketik minimal 2 huruf"}

    hasil = []
    konek = db.buka_siap(DB)
    konek.row_factory = sqlite3.Row

    # 1. dosen / akun — satu baris per DOSEN, bukan per akun.
    #    Tanpa group by, dosen dengan IG+TikTok muncul dua kali di daftar.
    for r in konek.execute("""
            select a.nama,
                   group_concat(distinct a.platform) as plat,
                   sum((select count(*) from post p where p.akun_id=a.id)) as n
            from akun a
            where lower(a.nama) like ? or lower(a.username) like ?
            group by a.nama
            order by a.nama limit 6""", (f"%{q}%", f"%{q}%")):
        # group_concat tidak menjamin urutan, dan pemisahnya koma rapat
        # ("tiktok,instagram") => rapikan: label platform + pemisah ', '
        nama_plat = {"instagram": "Instagram", "tiktok": "TikTok",
                     "facebook": "Facebook"}
        plat = sorted({nama_plat.get(x, x.title())
                       for x in (r["plat"] or "").split(",") if x})
        hasil.append({
            "jenis": "dosen",
            "judul": r["nama"],
            "ket": f"{' + '.join(plat) or '-'} · {r['n'] or 0} post",
            "tautan": "/data-dosen",
        })

    # 2. hashtag yang dikenal
    for tag in smod.CFG["hashtags"]:
        if q.lstrip("#") in tag.lower():
            n = konek.execute("select count(*) from post where lower(tags) like ?",
                              (f"%{tag.lower()}%",)).fetchone()[0]
            hasil.append({
                "jenis": "tag",
                "judul": f"#{tag}",
                "ket": f"{n} post memakai tag ini",
                "tautan": f"/postingan?tag=ya",
            })

    # 3. halaman menu
    for kunci, tautan, _ikon, label in (
            ("dashboard", "/dashboard", "", "Dashboard"),
            ("kinerja", "/kinerja", "", "Kinerja Dosen"),
            ("platform", "/platform", "", "Analisis Platform"),
            ("target", "/target", "", "Target & Penilaian"),
            ("dosen", "/data-dosen", "", "Data Dosen"),
            ("status", "/status", "", "Status Pengumpulan"),
            ("laporan", "/laporan", "", "Laporan"),
            ("postingan", "/postingan", "", "Link Postingan"),
            ("pengaturan", "/pengaturan", "", "Pengaturan")):
        # Halaman /developer sengaja TIDAK didaftarkan: halaman itu hanya untuk
        # operasional pemilik (token, diagnostik), bukan bagian alur kerja
        # pengelola prodi.
        if q in label.lower():
            hasil.append({"jenis": "halaman", "judul": label,
                          "ket": "buka halaman", "tautan": tautan})

    konek.close()
    return {"hasil": hasil[:10], "jumlah": len(hasil)}


@app.route("/notif/baca", methods=["POST"])
def notif_baca():
    """Tandai butir notifikasi sudah dilihat, lalu arahkan ke tujuannya.

    Kenapa bukan DELETE permanen: butir "perhatian" diturunkan dari data
    (mis. "11 post tanpa hashtag"). Kalau dihapus, masalahnya tetap ada tapi
    tidak pernah muncul lagi — alat audit jadi buta. Dengan sidik, butir
    kembali sebagai "baru" begitu angkanya berubah (11 -> 12), dan hilang
    sendiri kalau masalahnya benar-benar selesai.
    """
    tujuan = request.form.get("lanjut") or "/dashboard"
    # cegah open redirect: hanya path internal
    if not tujuan.startswith("/") or tujuan.startswith("//"):
        tujuan = "/dashboard"
    sidik = (request.form.get("sidik") or "").strip()
    if sidik:
        notif.tandai(DB, session.get("user", ""), [sidik],
                     datetime.datetime.now().isoformat(timespec="seconds"))
    return redirect(tujuan)


@app.route("/pengaturan", methods=["GET", "POST"])
def pengaturan():
    if not _perlu_kelola():
        flash("Hanya Ketua Program Studi atau Administrator yang boleh mengelola akun.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        aksi = (request.form.get("aksi") or "").strip()

        # ---- tambah akun ----
        if aksi == "tambah":
            user = (request.form.get("user") or "").strip().lower()
            nama = (request.form.get("nama") or "").strip()
            peran = (request.form.get("peran") or "").strip()
            sandi1 = request.form.get("sandi") or ""
            sandi2 = request.form.get("sandi2") or ""

            if not auth.valid_user(user):
                flash("Nama pengguna 3-32 karakter: huruf kecil, angka, titik, "
                      "garis bawah, atau minus. Tidak boleh spasi.")
            elif auth.ambil(user):
                flash(f"Nama pengguna '{user}' sudah dipakai. Pilih yang lain.")
            elif not nama:
                flash("Nama lengkap wajib diisi.")
            elif peran not in PERAN:
                flash("Peran tidak dikenal.")
            elif not auth.valid_sandi(sandi1):
                flash("Sandi minimal 8 karakter.")
            elif sandi1 != sandi2:
                flash("Sandi dan ulangi-sandi tidak sama.")
            else:
                auth.tambah(user, nama, sandi1, peran)
                flash(f"Akun '{user}' dibuat dengan peran {peran}.")
            return redirect(url_for("pengaturan"))

        # ---- ganti sandi ----
        # Wajib memasukkan sandi SENDIRI yang sedang dipakai. Tanpa ini, siapa
        # pun yang menemukan sesi terbuka (komputer lab/prodi dipakai bersama)
        # bisa mengganti sandi dan mengunci pemiliknya keluar.
        if aksi == "sandi":
            user = (request.form.get("user") or "").strip().lower()
            sandi1 = request.form.get("sandi") or ""
            sandi2 = request.form.get("sandi2") or ""
            sandi_aku = request.form.get("sandi_aku") or ""
            if not auth.ambil(user):
                flash("Akun tidak ditemukan.")
            elif not auth.valid_sandi(sandi1):
                flash("Sandi baru minimal 8 karakter.")
            elif sandi1 != sandi2:
                flash("Sandi baru dan ulangi-sandi tidak sama.")
            elif not auth.cek(session.get("user"), sandi_aku)[0]:
                flash("Sandi Anda sendiri salah. Perubahan dibatalkan.")
            else:
                auth.ganti_sandi(user, sandi1)
                flash(f"Sandi akun '{user}' diganti.")
            return redirect(url_for("pengaturan"))

        # ---- ubah nama/peran ----
        if aksi == "ubah":
            user = (request.form.get("user") or "").strip().lower()
            peran = (request.form.get("peran") or "").strip()
            if peran not in PERAN:
                flash("Peran tidak dikenal.")
            elif not auth.ubah(user, request.form.get("nama"), peran):
                flash("Akun tidak ditemukan.")
            else:
                flash(f"Akun '{user}' diperbarui.")
            return redirect(url_for("pengaturan"))

        # ---- hapus ----
        if aksi == "hapus":
            user = (request.form.get("user") or "").strip().lower()
            if user == (session.get("user") or "").lower():
                # Jangan izinkan menghapus diri sendiri: pengguna terkunci
                # keluar dari aplikasinya sendiri tanpa cara masuk lagi.
                flash("Tidak bisa menghapus akun yang sedang dipakai.")
            elif auth.jumlah() <= 1:
                flash("Tidak bisa menghapus akun terakhir — tidak ada yang bisa masuk.")
            elif not auth.ambil(user):
                flash("Akun tidak ditemukan.")
            else:
                auth.hapus(user)
                flash(f"Akun '{user}' dihapus.")
            return redirect(url_for("pengaturan"))

        flash("Aksi tidak dikenal.")
        return redirect(url_for("pengaturan"))

    return render_template("pengaturan.html", **konteks("pengaturan", summary()),
                           akun_pengguna=auth.daftar_lengkap(),
                           daftar_peran=PERAN,
                           aku=(session.get("user") or "").lower())


def _perhatian_bertanda(daftar):
    """Lengkapi tiap butir perhatian dengan sidik + status sudah dibaca."""
    try:
        dibaca = notif.dibaca(DB, session.get("user", ""))
    except Exception:
        dibaca = set()          # notifikasi tidak boleh mematikan halaman
    hasil = []
    for x in daftar:
        y = dict(x)
        y["sidik"] = notif.sidik(x)
        y["dibaca"] = y["sidik"] in dibaca
        hasil.append(y)
    return hasil


def _konteks_kosong(aktif, d):
    """Konteks minimal saat DB belum ada — bentuknya HARUS sama dengan yang
    dihasilkan konteks() normal, karena template memakai kunci yang sama.

    Kenapa tidak biarkan 500 saja: pengguna melihat traceback Werkzeug raksasa
    untuk masalah sepele ("berkas DB belum ada"). Halaman yang tampil dengan
    angka nol + satu pesan jauh lebih bisa ditindaklanjuti.
    """
    nol = {"post": 0, "relevan": 0, "post_periode": 0, "likes": 0, "comments": 0,
           "shares": 0, "views": 0, "pmb": 0, "total_post": 0, "total_likes": 0,
           "total_comments": 0, "total_views": 0, "total_shares": 0,
           "platform": [], "kelengkapan": [0, 0], "skor": None,
           "status": "Belum dinilai", "warna": "abu", "skala_bar": 1,
           "bobot_pakai": 0, "jumlah_kontribusi": 0, "komponen": {},
           "bobot": {}, "nilai_mentah": {}}
    return {
        "d": d, "aktif": aktif, "kosong_db": True,
        "pengguna": {"user": session.get("user", ""), "nama": session.get("nama", ""),
                     "peran": session.get("peran", "")},
        "perhatian_kartu": [], "jumlah_perhatian": 0, "jumlah_baru": 0,
        "warna_status": chart.WARNA_STATUS, "warna_log": chart.WARNA_LOG,
        "nada": chart.NADA, "inisial_warna": {}, "hashtags": smod.CFG["hashtags"],
        "k": {}, "spark": {}, "ok": 0, "ada_tiktok": False,
        "platform_konten": [], "donut_platform": "", "chart_warna": chart.WARNA_PLATFORM,
        "total_platform": 0, "komposisi": [], "donut_bobot": "",
        "tren": "", "tren_hp": "", "rincian": {}, "parts": [],
        "dosen": [], "peringkat": [], "log": [], "tags": [], "perhatian": [],
        "post_semua": [], "bobot": {}, "target": {}, "ambang": smod.CFG["ambang"],
        "kualitas": {},
    }


def konteks(aktif, d):
    # Jaring pengaman: summary() mengembalikan {"kosong": True} kalau file DB
    # belum ada, dan dict itu TIDAK punya kunci "platform"/"bobot"/"dosen".
    # Dulu hasilnya KeyError 'platform' -> halaman 500 bertumpuk traceback,
    # padahal penyebabnya cuma "DB belum ada". Sekarang halaman tetap tampil
    # dengan angka nol dan satu pesan yang bisa ditindaklanjuti.
    if d.get("kosong") or "platform" not in d:
        # DB belum ada / belum bisa dibuka. summary() mengembalikan
        # {"kosong": True} dan dict itu tidak punya kunci "platform", "bobot",
        # "dosen", "kpi". Jangan menebak isinya satu per satu: beri dict
        # LENGKAP berisi nilai nol supaya template tetap bisa dirender tanpa
        # KeyError baru di tempat lain.
        return _konteks_kosong(aktif, d)
    parts = [(p["nama"], p["post"],
              chart.WARNA_PLATFORM.get(p["nama"].lower(),
                                       chart.PALET[i % len(chart.PALET)]))
             for i, p in enumerate([x for x in d["platform"] if x["post"]])]
    svg, total = chart.donut(parts) if parts else ("", 0)
    b = d["bobot"]
    komposisi = [
        {"label": "Konten publikasi", "nilai": b["konten"], "warna": chart.PALET[0]},
        {"label": "Jangkauan/tayangan", "nilai": b["jangkauan"], "warna": chart.PALET[1]},
        {"label": "Engagement", "nilai": b["engagement"], "warna": chart.PALET[2]},
        {"label": "Kualitas konten (manual)", "nilai": b["kualitas"], "warna": chart.PALET[3]},
        {"label": "Promosi PMB", "nilai": b["pmb"], "warna": chart.PALET[4]},
    ]
    donut_bobot, _ = chart.donut([(c["label"], c["nilai"], c["warna"]) for c in komposisi],
                                 size=150, tebal=20)
    # rincian perhitungan per dosen untuk halaman kinerja
    rincian = {}
    for x in d["dosen"]:
        kom, bo, nm = x["komponen"], x["bobot"], x["nilai_mentah"]
        rincian[x["nama"]] = [
            {"label": "Konten publikasi", "nilai": kom["konten"], "bobot": bo["konten"],
             "kontribusi": round(kom["konten"] * bo["konten"] / 100, 1),
             "dasar": f"{nm['post']} post relevan bulan ini"},
            {"label": "Jangkauan/tayangan", "nilai": kom["jangkauan"], "bobot": bo["jangkauan"],
             "kontribusi": (round(kom["jangkauan"] * bo["jangkauan"] / 100, 1)
                            if kom["jangkauan"] is not None else None),
             "dasar": f"{chart.rupiah(nm['views'])} tayangan TikTok"},
            {"label": "Engagement", "nilai": kom["engagement"], "bobot": bo["engagement"],
             "kontribusi": (round(kom["engagement"] * bo["engagement"] / 100, 1)
                            if kom["engagement"] is not None else None),
             "dasar": f"{chart.rupiah(nm['interaksi'])} like+komentar+share"},
            {"label": "Kualitas konten", "nilai": kom["kualitas"], "bobot": bo["kualitas"],
             "kontribusi": (round(kom["kualitas"] * bo["kualitas"] / 100, 1)
                            if kom["kualitas"] is not None else None),
             "dasar": "rubrik manual 4 butir (sampel)"},
            {"label": "Promosi PMB", "nilai": kom["pmb"], "bobot": bo["pmb"],
             "kontribusi": (round(kom["pmb"] * bo["pmb"] / 100, 1)
                            if kom["pmb"] is not None else None),
             "dasar": f"{nm['pmb']} post bertag PMB"},
        ]
    kartu_perhatian = _perhatian_bertanda(d["perhatian"])
    return {
        "d": d, "aktif": aktif,
        "pengguna": {"user": session.get("user", ""),
                     "nama": session.get("nama", ""),
                     "peran": session.get("peran", "")},
        # Notifikasi: tiap butir diberi sidik + status dibaca. Badge hanya
        # menampilkan yang BELUM dibaca, seperti notifikasi pada umumnya.
        "perhatian_kartu": kartu_perhatian,
        "jumlah_perhatian": len(d["perhatian"]),   # total (dipakai halaman status)
        "jumlah_baru": sum(1 for x in kartu_perhatian if not x["dibaca"]),
        "warna_status": chart.WARNA_STATUS,
        "warna_log": chart.WARNA_LOG,
        "nada": chart.NADA,
        "inisial_warna": {x["nama"]: _warna_inisial(x["nama"]) for x in d["dosen"]},
        "hashtags": smod.CFG["hashtags"],
        "k": d["kpi"],
        "spark": d["spark"],
        "ok": sum(1 for x in d["log"] if x["status"] == "ok"),
        "ada_tiktok": any("tiktok" in x["platform"] and x["views"] for x in d["dosen"]),
        "platform_konten": [{"nama": n, "post": v, "warna": w,
                             "kunci": n.lower(),
                             "persen": round(v / total * 100) if total else 0}
                            for n, v, w in parts],
        "donut_platform": svg,
        "chart_warna": chart.WARNA_PLATFORM,
        "total_platform": total,
        "komposisi": komposisi,
        "donut_bobot": donut_bobot,
        "tren": chart.tren_svg(d["tren"]),
        # versi ringkas untuk layar HP: viewBox 380px supaya teks tidak mengecil
        # jadi 7px saat SVG diskalakan ke lebar kartu ~336px
        "tren_hp": chart.tren_svg(d["tren"], lebar=380, tinggi=230, id_="trenhp"),
        "rincian": rincian,
    }


def data_akun():
    c = db.buka_siap(DB)
    c.row_factory = sqlite3.Row
    # Batas periode HARUS dari config, bukan konstanta. Dulu tertulis
    # '2026-12-01' di sini, sehingga mengubah periode_mulai di Pengaturan tidak
    # berpengaruh ke kolom "bulan ini" — angkanya bertentangan dengan KPI.
    mulai = (smod.CFG.get("periode_mulai") or "").strip() or "0000-00-00"
    daftar = [dict(r) for r in c.execute("""
        select a.id, a.nama, a.platform, a.username, a.terverifikasi,
               (select count(*) from post p where p.akun_id = a.id) as jumlah_post,
               (select count(*) from post p where p.akun_id = a.id
                  and p.posted_at >= ?) as jumlah_bulan,
               (select count(*) from post p where p.akun_id = a.id
                  and p.relevan = 1) as jumlah_relevan
        from akun a order by a.nama, a.platform""", (mulai,))]
    c.close()

    # total per DOSEN (gabungan semua platform). Tanpa ini, dosen dengan IG+TT
    # hanya terlihat per baris akun dan angka totalnya harus dijumlah manual.
    per_dosen = {}
    for a in daftar:
        t = per_dosen.setdefault(a["nama"], {"total": 0, "bulan": 0, "relevan": 0, "akun": 0})
        t["total"] += a["jumlah_post"] or 0
        t["bulan"] += a["jumlah_bulan"] or 0
        t["relevan"] += a["jumlah_relevan"] or 0
        t["akun"] += 1
    for a in daftar:
        a["total_dosen"] = per_dosen[a["nama"]]["total"]
        a["akun_dosen"] = per_dosen[a["nama"]]["akun"]
    return daftar, per_dosen


# ---------------- halaman ----------------
@app.route("/")
def landing():
    """Halaman publik sebelum login.

    Kenapa dipisah dari dashboard: "/" dulu langsung melempar ke login, jadi
    pengunjung (calon mahasiswa, tamu, pimpinan) hanya melihat kotak sandi.
    Sekarang "/" menampilkan ringkasan publik; login jadi aksi di kanan atas.

    Tiga kartu postingan memakai data ASLI dari tabel `post`. Kalau tidak ada
    post ber-thumbnail, bagian itu menampilkan keadaan kosong yang jujur —
    bukan gambar contoh.
    """
    d = summary()
    kartu = []
    try:
        konek = db.buka_siap(DB)
        konek.row_factory = sqlite3.Row
        # Pilih post yang punya thumbnail DAN berasal dari akun yang dinilai.
        # Urutan: interaksi tertinggi lebih dulu, supaya kartu menampilkan
        # yang paling relevan, bukan yang kebetulan terbaru.
        baris = konek.execute("""
            select p.platform, p.post_id, p.caption, p.tipe, p.link, p.thumb,
                   p.thumb_alt, p.posted_at, a.nama, a.username, a.jenis,
                   m.likes, m.comments, m.views
            from post p
            join akun a on a.id = p.akun_id
            -- HANYA metrik TERBARU per post. Tabel metrik menyimpan satu
            -- baris per pemindaian, jadi join langsung menghasilkan 3 baris
            -- untuk post yang sudah dipindai 3x -> tiga kartu berisi post
            -- yang SAMA di landing page (terbukti: 3 kartu Keperawatan
            -- identik). Korelasi max(captured_at) memilih yang terakhir.
            left join metrik m on m.post_id = p.post_id
                 and m.platform = p.platform
                 and m.captured_at = (select max(m2.captured_at) from metrik m2
                                      where m2.post_id = p.post_id
                                        and m2.platform = p.platform)
            where p.thumb is not null and p.thumb <> ''
              and coalesce(a.jenis,'dosen') <> 'pembanding'
            order by (coalesce(m.likes,0) + coalesce(m.comments,0)*3
                      + coalesce(m.views,0)*0.02) desc,
                     -- seri dipecah oleh post_id supaya urutan DETERMINISTIK:
                     -- tanpa ini, dua post dengan skor sama bisa bertukar
                     -- tempat antar permintaan dan "rotasi harian" kehilangan
                     -- titik acuannya.
                     p.post_id
            limit 200
        """).fetchall()
        # ---- Rotasi harian ----
        # Koleksi post ber-thumbnail bisa jauh lebih banyak dari 10 yang
        # ditampilkan. Supaya isinya berganti tiap hari tanpa job tambahan,
        # jendela 10 post digeser sejauh (hari-ke-N) x 10 sepanjang daftar
        # yang sudah terurut. Deterministik (tanggal sebagai benih), jadi
        # semua pengunjung di hari yang sama melihat susunan yang SAMA.
        #
        # Bila jumlah post <= 10, seluruh daftar dipakai — rotasi tidak
        # berarti apa-apa dan halaman tidak boleh terlihat kosong.
        JUMLAH_KARTU = 10
        MAKS_PER_AKUN = 2
        # Sebaran: satu akun tidak boleh mengisi seluruh baris pertama. Tanpa
        # batas ini, urutan skor membuat 10 kartu teratas didominasi Khairuman
        # (11 dari 29 post ber-thumbnail) — terbukti di uji: 5 kartu pertama
        # semuanya akun yang sama, dan halaman terbaca seperti feed pribadi.
        # Batas 2 per akun menjaga keragaman tanpa membuang urutan skor.
        # Namun 2 post akun yang sama sering jatuh BERDAMPINGAN (terbukti:
        # kartu 2-3 Khairuman, 6 dan 8 Keperawatan). Karena itu penyaringan
        # dilakukan berputar antar akun: ambil satu post per akun secara
        # bergiliran, baru naikkan kuota. Hasilnya post satu akun selalu
        # dipisahkan post akun lain.
        _per_akun = {}
        for _r in baris:
            _per_akun.setdefault(_r["nama"], []).append(_r)
        _saring, _putaran = [], 0
        while len(_saring) < len(baris) and _putaran < MAKS_PER_AKUN:
            _ada = False
            for _nama, _daftar in _per_akun.items():
                if len(_daftar) > _putaran:
                    _saring.append(_daftar[_putaran])
                    _ada = True
                    if len(_saring) >= JUMLAH_KARTU * 3:   # cukup untuk rotasi
                        break
            if not _ada:
                break
            _putaran += 1
        baris = _saring

        if len(baris) > JUMLAH_KARTU:
            hari = datetime.date.today().timetuple().tm_yday           # 1..366
            langkah = max(1, len(baris) // JUMLAH_KARTU)
            geser = (hari * langkah) % len(baris)
            baris = baris[geser:] + baris[:geser]
        baris = baris[:JUMLAH_KARTU]

        LABEL = {"instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook"}
        WARNA = {"instagram": "#c2410c", "tiktok": "#111827", "facebook": "#1877F2"}
        for r in baris:
            cap = (r["caption"] or "").strip().replace("\n", " ")
            kartu.append({
                "platform": r["platform"],
                "platform_label": LABEL.get(r["platform"], r["platform"]),
                "warna": WARNA.get(r["platform"], "#1e3a8a"),
                "nama": r["nama"], "username": r["username"],
                "caption": (cap[:180] + "…") if len(cap) > 180 else cap,
                "thumb": r["thumb"], "thumb_alt": r["thumb_alt"],
                "tipe": r["tipe"],
                "link": r["link"] or link_post(r["platform"], r["username"], r["post_id"]) or "#",
                "likes": r["likes"], "comments": r["comments"], "views": r["views"],
                "tanggal": (r["posted_at"] or "")[:10],
            })
        konek.close()
    except Exception:
        # Landing TIDAK BOLEH 500 hanya karena data belum siap.
        kartu = []

    k = d.get("kpi") or {}
    angka = [
        {"label": "Akun dipantau", "nilai": k.get("akun_dosen", 0) + k.get("akun_prodi", 0),
         "ket": "dosen & program studi"},
        {"label": "Konten bulan ini", "nilai": k.get("konten_semua_akun", 0),
         "ket": "semua platform"},
        {"label": "Interaksi", "nilai": k.get("interaksi", 0),
         "ket": "like · komentar · share"},
    ]
    langkah = [
        {"judul": "Diambil dari platformnya",
         "isi": "Collector membaca profil publik Instagram, TikTok, dan halaman "
                "Facebook lewat Apify. Tidak ada angka yang diketik manual."},
        {"judul": "Disaring hashtag resmi",
         "isi": "Hanya post dengan hashtag resmi program studi yang dihitung "
                "sebagai konten relevan; sisanya tetap tercatat sebagai volume."},
        {"judul": "Dinilai dengan bobot terbuka",
         "isi": "Konten, jangkauan, engagement, kualitas, dan promosi PMB punya "
                "bobot yang bisa diubah pimpinan — bukan skor kotak hitam."},
    ]
    # Panel kanan hero: peringkat 3 teratas + komposisi platform.
    # Sumbernya summary() yang sama dengan dashboard, jadi tidak ada angka
    # yang bisa berbeda antara halaman publik dan halaman internal.
    WARNA_ORANG = ["#c2410c", "#5b2f8e", "#1e3a8a"]
    peringkat = []
    for i, x in enumerate((d.get("dosen") or [])[:3]):
        skor = x.get("skor")
        if skor is None:
            continue
        peringkat.append({
            "nama": x["nama"],
            "post": x.get("total_post", x.get("post", 0)),
            "relevan": x.get("relevan", 0),
            "skor": ("%.1f" % skor).replace(".", ","),
            "warna": WARNA_ORANG[i % len(WARNA_ORANG)],
        })

    # Komposisi platform menampilkan KETIGA platform, termasuk yang 0.
    # Dulu platform tanpa post dilewati, sehingga paragraf hero yang menyebut
    # "Instagram, TikTok, dan Facebook" tidak cocok dengan grafiknya (FB tidak
    # pernah muncul). Menampilkan 0% lebih jujur daripada menyembunyikannya.
    WARNA_PLAT = {"instagram": "#c2410c", "tiktok": "#0f766e", "facebook": "#1877F2"}
    LABEL_PLAT = {"instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook"}
    total_plat = sum(p.get("post", 0) for p in (d.get("platform") or []))
    komposisi = []
    for p in (d.get("platform") or []):
        n = p.get("post", 0)
        komposisi.append({
            "nama": LABEL_PLAT.get(p["nama"], p["nama"]),
            "post": n,
            "persen": round(n / total_plat * 100) if total_plat else 0,
            "warna": WARNA_PLAT.get(p["nama"], "#94a3b8"),
        })

    # Data untuk adegan 3D latar: satu balok per hari, tingginya = interaksi
    # hari itu. Dikirim sebagai JSON kecil (~300 byte) di atribut data-*,
    # BUKAN lewat endpoint terpisah — satu permintaan lebih sedikit dan
    # kanvas bisa langsung menggambar tanpa menunggu fetch.
    jejak = []
    try:
        konek = db.buka_siap(DB)
        baris = konek.execute("""
            select substr(p.posted_at,1,10) as tgl,
                   sum(coalesce(m.likes,0) + coalesce(m.comments,0)*3
                       + coalesce(m.views,0)*0.02) as v
            from post p
            left join metrik m on m.post_id = p.post_id and m.platform = p.platform
                 and m.captured_at = (select max(m2.captured_at) from metrik m2
                                      where m2.post_id = p.post_id
                                        and m2.platform = p.platform)
            where p.posted_at is not null and p.posted_at <> ''
            group by substr(p.posted_at,1,10)
            order by 1
        """).fetchall()
        jejak = [{"t": r[0], "v": round(float(r[1] or 0), 1)} for r in baris]
        konek.close()
    except Exception:
        jejak = []

    # ---- Data untuk panggung kartu 3D ----
    # Berkas di static/kartu-sosmed sudah punya rasio asli masing-masing
    # (3x 9:16, 2x 3:4, 1x 4:5, 1x 1:1). Rasionya dibaca dari berkas, bukan
    # dari DB, karena di situlah kebenarannya.
    kartu3d = []
    for i in range(1, 8):
        nama = "kartu-sosmed/kartu-%d.jpg" % i
        jalur = os.path.join(HERE, "static", nama)
        if not os.path.exists(jalur):
            continue
        rasio = 0.7
        try:
            from PIL import Image as _Im
            with _Im.open(jalur) as _im:
                rasio = round(_im.width / _im.height, 4)
        except Exception:
            pass
        kartu3d.append({"berkas": "/static/" + nama, "rasio": rasio})

    return render_template(
        "landing.html", kartu=kartu, kartu3d=kartu3d, angka=angka, langkah=langkah,
        peringkat=peringkat, komposisi=komposisi, jejak=jejak,
        periode=(d.get("periode") or ""),
        snapshot=(d.get("snapshot") or None))


@app.route("/dashboard")
def dashboard():
    d = summary()
    return render_template("dashboard.html", **konteks("dashboard", d))


@app.route("/kinerja")
def kinerja():
    """Kinerja dosen.

    ?perlu=1 menyaring ke dosen yang belum punya post relevan bulan ini —
    tujuan tautan dari notifikasi "N dosen tanpa post relevan". Tanpa ini
    tautannya hanya membuka tabel penuh dan pengguna harus mencari sendiri.
    """
    d = summary()
    perlu = request.args.get("perlu") == "1"
    if perlu:
        d["dosen"] = [x for x in d["dosen"] if not x.get("post_periode")]
    # Nilai rubrik diambil dari hasil summary(), bukan query terpisah: dua
    # query terpisah pernah membuat form tahu nilainya sementara tampilan
    # mengira belum dinilai — halaman bertentangan dengan dirinya sendiri.
    return render_template("kinerja.html", perlu=perlu,
                           kualitas=d.get("kualitas") or {},
                           boleh_kelola=_perlu_kelola(),
                           **konteks("kinerja", d))


@app.route("/platform")
def platform():
    return render_template("platform.html", **konteks("platform", summary()))


@app.route("/status")
def status():
    """Status pengumpulan.

    Mendukung ?lihat=gagal|kosong|ok untuk MENYARING tabel log. Tanpa ini,
    tautan dari notifikasi hanya membuka halaman yang sama dengan daftar
    "Perlu ditindak" di atasnya — terasa seperti klik yang tidak jalan.
    """
    d = summary()
    lihat = (request.args.get("lihat") or "").strip().lower()
    if lihat not in ("gagal", "kosong", "ok"):
        lihat = ""
    # Statistik HARUS tetap dari seluruh log, bukan dari hasil saring.
    # Kalau d["log"] dipotong, kartu "Akun diproses/Berhasil/Gagal" ikut
    # berubah dan saling bertentangan (3 perlu ditindak dari 2 akun).
    d["log_semua"] = d["log"]
    d["hitung"] = {
        "semua": len(d["log"]),
        "ok": sum(1 for l in d["log"] if l["status"] == "ok"),
        "gagal": sum(1 for l in d["log"] if l["status"] == "gagal"),
        "kosong": sum(1 for l in d["log"] if l["status"] == "kosong"),
        "lain": sum(1 for l in d["log"] if l["status"] not in ("ok", "gagal", "kosong")),
    }
    if lihat:
        d["log"] = [l for l in d["log"] if l["status"] == lihat]
    return render_template("status.html", lihat=lihat, **konteks("status", d))


@app.route("/laporan")
def laporan():
    return render_template("laporan.html", **konteks("laporan", summary()))


def _url_saring(**ubah):
    """Rakit URL /postingan dengan saringan. Nilai None/kosong = hapus kunci itu.

    Contoh: _url_saring(platform="tiktok", tag=None) -> "/postingan?platform=tiktok"
    """
    now = dict(ubah)
    bagian = [f"{k}={urllib.parse.quote(str(v))}" for k, v in now.items()
              if v not in (None, "", "None")]
    return "/postingan" + ("?" + "&".join(bagian) if bagian else "")


@app.route("/postingan")
def postingan():
    """Daftar link postingan, dikelompokkan per hari.

    Prodi minta: "hari ini dosen A sampai F posting, link-nya tersedia dan
    bisa langsung diklik". Jadi urutannya tanggal terbaru dulu, lalu per
    dosen. Saringan dosen/platform/tag lewat query string.
    """
    d = summary()
    semua = d.get("post_semua") or []

    f_dosen = (request.args.get("dosen") or "").strip()
    f_platform = (request.args.get("platform") or "").strip().lower()
    f_tag = (request.args.get("tag") or "").strip()
    # Pencarian AKUN (12 Des): ketik nama atau username, daftar menyempit.
    # Dropdown "Dosen" saja tidak cukup — akun prodi (ILKOM UBBG dsb) tidak
    # muncul di sana, padahal mereka juga punya postingan yang perlu dibuka.
    f_akun = (request.args.get("akun") or "").strip().lower()

    tersaring = []
    for p in semua:
        if f_dosen and p["nama"] != f_dosen:
            continue
        if f_akun:
            teks = f"{p['nama'] or ''} {p.get('username') or ''}".lower()
            if f_akun not in teks:
                continue
        if f_platform and p["platform"] != f_platform:
            continue
        if f_tag == "ya" and not p["relevan"]:
            continue
        if f_tag == "tidak" and p["relevan"]:
            continue
        tersaring.append(p)

    # kelompokkan per tanggal, tanggal terbaru dulu; di dalamnya jam terbaru dulu
    grup = {}
    for p in tersaring:
        grup.setdefault(p["tanggal"], []).append(p)

    HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
             "Agustus", "September", "Oktober", "November", "Desember"]
    grup_hari = []
    for tgl in sorted(grup, reverse=True):
        if not tgl:
            label = "Tanggal tidak diketahui"
        else:
            try:
                from datetime import date
                dd = date.fromisoformat(tgl)
                label = f"{HARI[dd.weekday()]}, {dd.day} {BULAN[dd.month]} {dd.year}"
            except ValueError:
                label = tgl
        baris = sorted(grup[tgl], key=lambda x: x["jam"], reverse=True)
        grup_hari.append((label, baris))

    k = konteks("postingan", d)
    return render_template(
        "postingan.html", **k,
        grup_hari=grup_hari,
        jumlah_tampil=len(tersaring),
        f_akun=f_akun,
        daftar_dosen=sorted({p["nama"] for p in semua}),
        daftar_platform=sorted({p["platform"] for p in semua}),
        # URL saringan dirakit di sini, bukan di template. Menyusun "?" dan "&"
        # di Jinja rawan jadi "?&dosen=" atau "&&" yang membuat filter diam-diam
        # tidak berlaku.
        url_saring=_url_saring,
        f_dosen=f_dosen, f_platform=f_platform, f_tag=f_tag)


@app.route("/data-dosen")
def data_dosen():
    # kunci harus 'dosen' agar cocok dengan daftar nav di base.html;
    # sebelumnya 'data-dosen' -> tidak ada item sidebar yang aktif
    k = konteks("dosen", summary())
    akun, per_dosen = data_akun()
    # Saringan platform di tabel "Akun terpantau" (12 Des). Disaring di sini,
    # bukan di template: jumlah di tombol saringan harus dihitung dari daftar
    # PENUH, sedangkan tabel menampilkan yang tersaring.
    f_platform = (request.args.get("platform") or "").strip().lower()
    if f_platform not in ("instagram", "tiktok", "facebook"):
        f_platform = ""
    k["f_platform"] = f_platform
    k["akun_semua"] = akun
    k["akun"] = [a for a in akun if a["platform"] == f_platform] if f_platform else akun
    k["per_dosen"] = per_dosen
    # Form tambah/hapus disembunyikan untuk peran yang tidak berhak, supaya
    # tombol yang pasti ditolak tidak dipajang.
    k["boleh_kelola"] = _perlu_kelola()

    # ?ubah=<id> membuka panel sunting untuk satu akun. Divalidasi ke DB:
    # id dari query string tidak boleh dipakai apa adanya, dan akun yang tidak
    # ada cukup diabaikan (panel tidak muncul) daripada menampilkan form kosong.
    k["ubah"] = None
    ubah_id = request.args.get("ubah", type=int)
    if ubah_id and k["boleh_kelola"]:
        k["ubah"] = next((x for x in akun if x["id"] == ubah_id), None)

    return render_template("data_dosen.html", **k)


@app.route("/data-dosen", methods=["POST"])
def data_dosen_post():
    tolak = _tolak_kelola("mengubah daftar akun")
    if tolak:
        return tolak
    # Koneksi WAJIB ditutup lewat finally. Tanpa ini, exception apa pun
    # (termasuk "database is locked") meninggalkan koneksi menggantung yang
    # ikut menahan lock — dan masalahnya jadi berlipat.
    try:
        return _data_dosen_post()
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            flash("Database sedang dipakai proses lain (pengambilan data "
                  "sedang berjalan). Coba lagi dalam beberapa detik.", "gagal")
            return redirect(url_for("data_dosen"))
        raise


def _data_dosen_post():
    konek = db.buka_siap(DB)
    if request.form.get("aksi") == "verif":
        konek.execute("update akun set terverifikasi=1 where platform=? and username=?",
                      (request.form["platform"], request.form["username"]))
        pesan = f"Akun @{request.form['username']} ditandai terverifikasi."
    elif request.form.get("aksi") == "ubah":
        # Ubah akun tanpa menghapus post-nya. Dulu satu-satunya jalan adalah
        # hapus + tambah ulang — dan itu ikut menghapus seluruh post akun,
        # jadi skor dosen hilang hanya karena username salah ketik.
        #
        # Dua bentuk masukan, satu penanganan:
        #   - form baris (modal): id + nama + platform + username
        #   - form panel "Ubah akun": nama_lama + platform_lama + username_lama
        aid = request.form.get("id", type=int)
        if aid:
            baris = konek.execute(
                "select id, nama, platform, username from akun where id=?",
                (aid,)).fetchone()
        else:
            baris = konek.execute(
                """select id, nama, platform, username from akun
                   where platform=? and username=?""",
                ((request.form.get("platform_lama") or "").strip().lower(),
                 (request.form.get("username_lama") or "").strip().lower())
            ).fetchone()

        if not baris:
            pesan = "Akun tidak ditemukan — mungkin sudah dihapus."
        else:
            PLATFORM_SAH = {"instagram", "tiktok", "facebook"}
            plat = (request.form.get("platform") or baris[2]).strip().lower()
            nama = (request.form.get("nama") or "").strip() or baris[1]
            mentah = (request.form.get("username") or "").strip()

            if plat not in PLATFORM_SAH:
                konek.close()
                flash(f"Platform '{plat}' tidak dikenal.", "gagal")
                return redirect(url_for("data_dosen"))

            if not mentah:
                user = baris[3]
            else:
                user, ket = akun_input.username_dari(mentah, plat)
                if not user:
                    konek.close()
                    flash(f"Username tidak valid: {ket}.", "gagal")
                    return redirect(url_for("data_dosen"))

            # Bentrok dengan akun LAIN (bukan dirinya sendiri) harus ditolak
            # dengan pesan jelas. Tanpa cek ini, unique(platform,username)
            # memicu IntegrityError -> halaman 500.
            bentrok = konek.execute(
                "select nama from akun where platform=? and username=? and id<>?",
                (plat, user, baris[0])).fetchone()
            if bentrok:
                konek.close()
                flash(f"Akun @{user} di {plat} sudah terdaftar untuk "
                      f"{bentrok[0]}. Gunakan username lain.", "gagal")
                return redirect(url_for("data_dosen"))

            berubah = []
            if nama != baris[1]:
                berubah.append("nama")
            if plat != baris[2]:
                berubah.append("platform")
            if user != baris[3]:
                berubah.append("username")

            if not berubah:
                pesan = f"Akun @{baris[3]} tidak berubah."
            else:
                konek.execute(
                    "update akun set nama=?, platform=?, username=? where id=?",
                    (nama, plat, user, baris[0]))
                # metrik & post menyimpan `platform` sebagai kolom sendiri.
                # Kalau platform diganti tapi kolom itu tidak ikut, post lama
                # jadi yatim: tidak muncul di rincian platform mana pun.
                if plat != baris[2]:
                    konek.execute("update post set platform=? where akun_id=?",
                                  (plat, baris[0]))
                    konek.execute(
                        """update metrik set platform=? where post_id in
                           (select post_id from post where akun_id=?)""",
                        (plat, baris[0]))
                n_post = konek.execute(
                    "select count(*) from post where akun_id=?",
                    (baris[0],)).fetchone()[0]
                pesan = (f"Akun @{baris[3]} diperbarui ({', '.join(berubah)}). "
                         f"{n_post} post tetap utuh.")
    elif request.form.get("aksi") == "hapus":
        # Hapus akun BESERTA post & metriknya.
        # Tanpa ini, post yatim tetap dihitung di dashboard/peringkat padahal
        # akunnya sudah tidak dipantau -> angka tidak bisa dipertanggungjawabkan.
        aid = request.form.get("id", type=int)
        baris = konek.execute("select nama, platform, username from akun where id=?",
                              (aid,)).fetchone()
        if not baris:
            pesan = "Akun tidak ditemukan."
        else:
            n_post = konek.execute("select count(*) from post where akun_id=?",
                                   (aid,)).fetchone()[0]
            # metrik dulu (bergantung pada post_id), baru post, baru akun
            konek.execute("""delete from metrik where post_id in
                             (select post_id from post where akun_id=?)
                             and platform=(select platform from akun where id=?)""",
                          (aid, aid))
            konek.execute("delete from post where akun_id=?", (aid,))
            konek.execute("delete from akun where id=?", (aid,))
            pesan = (f"Akun @{baris[2]} ({baris[1]}) dihapus"
                     + (f" beserta {n_post} post." if n_post else "."))
    elif request.form.get("nama"):
        # Terima username polos, @handle, atau URL profil. Semua dinormalkan
        # ke username huruf kecil — Apify mengembalikan username huruf kecil,
        # jadi menyimpan "MUKHROEJI" atau URL mentah membuat pencocokan gagal
        # dan akun tampak "tidak ada" padahal valid.
        #
        # Platform WAJIB divalidasi: dulu nilai dari form dipakai mentah,
        # sehingga platform sembarang ("myspace") tersimpan dan muncul di
        # tabel tanpa nama yang dikenal. Collector juga tidak pernah
        # mengambilnya, jadi akun itu diam-diam tidak pernah dipindai.
        PLATFORM_SAH = {"instagram", "tiktok", "facebook"}
        platform = (request.form.get("platform") or "").strip().lower()
        if platform not in PLATFORM_SAH:
            flash(f"Platform '{platform}' tidak dikenal. "
                  f"Pilih Instagram, TikTok, atau Facebook.", "gagal")
            konek.close()
            return redirect(url_for("data_dosen"))

        user, ket = akun_input.username_dari(
            request.form.get("username"), platform)
        if not user:
            flash(f"Username tidak valid: {ket}.", "gagal")
            konek.close()
            return redirect(url_for("data_dosen"))
        # Jenis TIDAK lagi ditanyakan di form (12 Des). Diturunkan di sini:
        # satu orang/prodi punya 3 akun (IG/TT/FB), jadi menanyakan jenisnya
        # tiga kali untuk orang yang sama itu mubazir dan rawan tidak konsisten
        # (akun IG "prodi", akun TikTok-nya "dosen").
        # Urutan: jenis yang sudah tercatat untuk nama ini -> else "dosen".
        nama = request.form["nama"].strip()
        jenis = konek.execute(
            "select jenis from akun where lower(nama)=lower(?) and jenis<>'' "
            "order by (platform='instagram') desc, id limit 1", (nama,)
        ).fetchone()
        jenis = (jenis[0] if jenis else "") or "dosen"
        if jenis not in {"dosen", "prodi", "pembanding"}:
            jenis = "dosen"
        konek.execute(
            "insert or ignore into akun(nama,platform,username,jenis) values(?,?,?,?)",
            (nama, platform, user, jenis))
        pesan = f"Akun @{user} ditambahkan ({ket})."
        if konek.total_changes == 0:
            pesan = f"Akun @{user} sudah terdaftar di platform itu."
    else:
        pesan = "Tidak ada yang diubah."
    konek.commit()
    konek.close()
    flash(pesan)
    return redirect(url_for("data_dosen"))


@app.route("/data-dosen/impor", methods=["POST"])
def data_dosen_impor():
    tolak = _tolak_kelola("mengimpor akun")
    if tolak:
        return tolak
    teks = request.form.get("csv") or ""
    konek = db.buka_siap(DB)
    baru = lewat = 0
    ditolak = []
    for raw in teks.strip().splitlines():
        kol = [k.strip() for k in raw.split(",")]
        if len(kol) < 2 or not kol[0]:
            continue
        nama = kol[0]
        if nama.lower() in ("nama", "name"):  # header
            continue
        # Terima URL maupun username di kolom impor. Yang tidak valid
        # dicatat, bukan dibuang diam-diam — pengguna perlu tahu baris mana
        # yang tidak masuk.
        ig, ket_ig = akun_input.username_dari(kol[1]) if len(kol) > 1 else (None, "")
        tt, ket_tt = akun_input.username_dari(kol[2]) if len(kol) > 2 else (None, "")
        for _asal, _ket in ((kol[1] if len(kol) > 1 else "", ket_ig),
                            (kol[2] if len(kol) > 2 else "", ket_tt)):
            if _asal and _ket and _ket not in ("username", "kosong") and not _ket.startswith("dari URL"):
                ditolak.append(f"baris {nama}: {_asal} — {_ket}")
        for plat, user in (("instagram", ig), ("tiktok", tt)):
            if not user:
                continue
            cur = konek.execute(
                "insert or ignore into akun(nama,platform,username) values(?,?,?)",
                (nama, plat, user))
            baru += cur.rowcount
            lewat += 0 if cur.rowcount else 1
    konek.commit()
    pesan = f"Impor selesai: {baru} akun baru, {lewat} dilewati (sudah ada)."
    if ditolak:
        pesan += " Tidak masuk: " + "; ".join(ditolak[:3])
        if len(ditolak) > 3:
            pesan += f" (+{len(ditolak) - 3} lagi)"
    flash(pesan, "gagal" if ditolak else "ok")
    return redirect(url_for("data_dosen"))


@app.route("/target", methods=["GET", "POST"])
def target():
    if request.method == "POST":
        tolak = _tolak_kelola("mengubah bobot penilaian")
        if tolak:
            return tolak
        path = os.path.join(HERE, "config.json")
        kunci = ("konten", "jangkauan", "engagement", "kualitas", "pmb")

        def angka(nama):
            """Baca satu bobot; nilai bukan angka -> 0 (bukan 500).

            Dulu `int(request.form.get(k) or 0)` melempar ValueError untuk
            masukan seperti "abc", sehingga halaman Target balas 500.
            """
            mentah = (request.form.get(nama) or "").strip()
            if not mentah:
                return 0
            try:
                return max(0, min(100, int(float(mentah))))
            except (TypeError, ValueError):
                return 0

        baru = {k: angka(k) for k in kunci}

        # Total bobot HARUS 100. Tanpa ini, total 250 diterima dan skor jadi
        # tidak berarti: semua komponen bisa menyumbang jauh melebihi 100.
        total = sum(baru.values())
        if total != 100:
            flash(f"Bobot tidak disimpan: total {total}%, harus tepat 100%. "
                  f"Selisih {abs(100 - total)}%.")
            return redirect(url_for("target"))

        cfg = json.load(open(path))
        lama = cfg["bobot"]
        num = int(str(lama.get("versi", "v1")).lstrip("v") or 1)
        cfg["bobot"] = {"versi": f"v{num+1}", **baru}
        cfg["bobot_lama"] = cfg.get("bobot_lama", []) + [lama]
        json.dump(cfg, open(path, "w"), indent=2, ensure_ascii=False)
        flash(f"Bobot disimpan sebagai {cfg['bobot']['versi']}. "
              f"Skor periode lama tidak diubah.")
        return redirect(url_for("target"))
    return render_template("target.html", **konteks("target", summary()))


@app.route("/kinerja/nilai", methods=["POST"])
def kinerja_nilai():
    """Simpan nilai rubrik kualitas satu dosen (0-4 butir) untuk periode ini.

    Kenapa di sini, bukan skrip terpisah: komponen kualitas berbobot 15% tapi
    TIDAK bisa dihitung dari API — harus dinilai manusia. Tanpa jalan masuk di
    UI, komponen itu selamanya kosong dan skor semua dosen diam-diam lebih
    rendah 15 poin dari yang seharusnya.
    """
    tolak = _tolak_kelola("menilai kualitas konten")
    if tolak:
        return tolak

    import collect as _collect
    nama = (request.form.get("nama") or "").strip()
    mentah = (request.form.get("butir") or "").strip()
    # Tolak jelas, jangan diam-diam jadi 0: nilai "" atau "abc" yang dianggap
    # 0 akan terbaca sebagai "sudah dinilai, 0 butir lolos" — dosen turun
    # skornya karena salah ketik, bukan karena penilaian.
    if not mentah.isdigit():
        flash(f"Nilai butir harus angka 0-4 (dikirim: {mentah!r}).", "gagal")
        return redirect(url_for("kinerja"))
    butir = int(mentah)

    if not nama:
        flash("Nama dosen kosong.", "gagal")
        return redirect(url_for("kinerja"))
    if not 0 <= butir <= 4:
        flash(f"Nilai butir harus 0 sampai 4 (dikirim: {butir}).", "gagal")
        return redirect(url_for("kinerja"))

    periode = datetime.datetime.now().strftime("%Y-%m")
    _collect.kualitas_isi(periode, nama, butir, session.get("user", ""))
    flash(f"Kualitas {nama}: {butir}/4 butir ({butir / 4 * 100:.0f}%) "
          f"untuk periode {periode}.", "ok")
    return redirect(url_for("kinerja") + "#peringkat")


# ---------------- ekspor ----------------
def csv_kinerja():
    d = summary()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["dosen", "periode", "konten", "post_total", "relevan", "like", "komentar",
                "tayangan", "pmb", "skor", "status", "konten_n", "jangkauan_n",
                "engagement_n", "kualitas_n", "pmb_n"])
    for x in d["dosen"]:
        k = x["komponen"]
        w.writerow([x["nama"], d["periode"], x["post_periode"], x["post"], x["relevan"],
                    x["likes"], x["comments"], x["views"], x["pmb"],
                    x["skor"] if x["skor"] is not None else "", x["status"],
                    k["konten"], k["jangkauan"] or "", k["engagement"] or "",
                    k["kualitas"] or "", k["pmb"] or ""])
    return out.getvalue()


def _waktu_rapi(iso):
    """Normalisasi waktu ke 'YYYY-MM-DD HH:MM' supaya seragam & bisa diurutkan.

    Sumbernya beda format: Instagram mengirim '...000Z', TikTok '+00:00'.
    Dua bentuk itu jadi dua jenis TEKS di Excel -> tidak bisa diurutkan.
    """
    if not iso:
        return ""
    t = str(iso).replace("T", " ").replace("Z", "").replace("+00:00", "")
    # buang milidetik
    if "." in t:
        t = t.split(".")[0]
    return t[:16]


def csv_post():
    c = db.buka_siap(DB)
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["platform", "dosen", "username", "tanggal", "tipe", "relevan", "tag",
                "like", "komentar", "tayangan", "caption"])
    for r in c.execute("""
        select p.platform, a.nama, a.username, p.posted_at, p.tipe, p.relevan, p.tags,
               m.likes, m.comments, m.views, p.caption
        from post p join akun a on a.id = p.akun_id
        left join metrik m on m.post_id = p.post_id and m.platform = p.platform
          and m.captured_at = (select max(captured_at) from metrik
                               where post_id = p.post_id and platform = p.platform)"""):
        # kolom 4 = waktu -> diseragamkan; caption dibersihkan dari baris baru
        w.writerow([r[0], r[1], r[2], _waktu_rapi(r[3]), *r[4:10],
                    (r[10] or "").replace("\n", " ").replace("\r", " ")[:300]])
    c.close()
    return out.getvalue()


def csv_status():
    c = db.buka_siap(DB)
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["waktu", "platform", "username", "status", "pesan"])
    for r in c.execute("select * from kolektor_log order by id desc limit 500"):
        w.writerow([r[5], r[1], r[2], r[3], r[4]])
    return out.getvalue()


@app.route("/export/<nama>")
def export(nama):
    peta = {"kinerja.csv": csv_kinerja, "post.csv": csv_post, "status.csv": csv_status}
    if nama not in peta:
        return Response("Berkas tidak ada", status=404, mimetype="text/plain")
    return Response(peta[nama](), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{nama}"'})


# ---------------- API ----------------
@app.route("/favicon.ico")
def favicon():
    """Sajikan favicon dari /favicon.ico, bukan hanya lewat tag <link>.

    Browser (terutama Chrome & Safari) meminta /favicon.ico lebih dulu. Dulu
    alamat ini 404, dan akibatnya ikon lama bisa bertahan dari cache walau tag
    <link> sudah menunjuk berkas baru. Mengarahkan ke satu berkas .ico yang
    memuat 16/32/48/64 px membuat semua jalur permintaan konsisten.
    """
    return send_from_directory(app.static_folder, "favicon.ico",
                               mimetype="image/x-icon",
                               max_age=86400)


@app.route("/api/summary")
def api_summary():
    return Response(json.dumps(summary()), mimetype="application/json")


# ---------------- error ----------------
@app.errorhandler(404)
def tidak_ada(e):
    # request.path HARUS di-escape: sebelumnya masuk HTML mentah dan
    # /halo"><img src=x onerror=alert(1)> mengeksekusi script (reflected XSS).
    return (f"<h1>404</h1><p>Halaman <code>{escape(request.path)}</code>"
            " tidak ada. <a href='/'>Kembali ke dashboard</a></p>"), 404


@app.errorhandler(500)
def salah_server(e):
    return ("<h1>500</h1><p>Ada kesalahan di server. "
            "<a href='/'>Kembali ke dashboard</a></p>"), 500


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--cek":
        print("rute terdaftar:")
        for r in sorted(app.url_map.iter_rules(), key=lambda x: str(x)):
            print(f"  {str(r):32} {','.join(sorted(r.methods - {'HEAD', 'OPTIONS'}))}")
        sys.exit(0)
    port = int(os.environ.get("PORT", 8110))
    print(f"http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=True)
