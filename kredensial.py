"""Penyimpanan token Apify: baca, simpan, samarkan.

Satu sumber kebenaran = berkas `.env.TOKEN` (sudah dipakai collect.py, sudah
masuk .gitignore). Env APIFY_TOKEN tetap menang kalau di-set, karena itu cara
deploy di VPS.

Aturan keamanan:
- Token TIDAK PERNAH dikirim utuh ke browser. Yang dikirim hanya bentuk
  bertopeng (12 karakter awal + 4 akhir).
- Berkas ditulis dengan permission 600.
- Tidak ada token yang masuk log.
"""
import json, os, stat, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BERKAS = os.path.join(HERE, ".env.TOKEN")


def baca():
    """Token aktif. Env menang atas berkas (sesuai urutan collect.py)."""
    t = (os.environ.get("APIFY_TOKEN") or "").strip()
    if t:
        return t, "env"
    if os.path.exists(BERKAS):
        try:
            t = open(BERKAS, encoding="utf-8").read().strip()
            if t:
                return t, "berkas"
        except OSError:
            pass
    return None, None


def simpan(token):
    """Tulis token ke .env.TOKEN dengan permission 600. Kembalikan (ok, pesan)."""
    token = (token or "").strip()
    if not token:
        return False, "Token kosong."
    # token Apify selalu diawali apify_api_ dan panjangnya puluhan karakter
    if not token.startswith("apify_api_"):
        return False, "Token Apify harus diawali 'apify_api_'."
    if len(token) < 30:
        return False, "Token terlalu pendek — periksa lagi salinannya."
    if any(c.isspace() for c in token):
        return False, "Token tidak boleh mengandung spasi."

    try:
        fd = os.open(BERKAS, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token + "\n")
        os.chmod(BERKAS, 0o600)
    except OSError as e:
        return False, f"Gagal menulis berkas: {e}"
    return True, "Token disimpan."


def hapus():
    try:
        os.remove(BERKAS)
        return True, "Token dihapus."
    except FileNotFoundError:
        return False, "Belum ada token tersimpan."
    except OSError as e:
        return False, f"Gagal menghapus: {e}"


def topeng(token):
    """Bentuk aman untuk ditampilkan: awalan + bintang + 4 karakter akhir."""
    if not token:
        return None
    if len(token) <= 16:
        return token[:4] + "•" * 8
    return token[:12] + "•" * 10 + token[-4:]


def izin_berkas():
    """Permission .env.TOKEN dalam bentuk oktal, untuk ditampilkan di halaman."""
    try:
        return oct(stat.S_IMODE(os.stat(BERKAS).st_mode))[2:]
    except OSError:
        return None


def cek_apify(token, timeout=8):
    """Panggil API Apify untuk memastikan token benar-benar berlaku.

    Ini verifikasi nyata, bukan tebakan dari panjang string.
    Kembalikan dict; tidak pernah memuat token.
    """
    if not token:
        return {"ok": False, "pesan": "belum ada token"}
    url = ("https://api.apify.com/v2/users/me?token="
           + urllib.parse.quote(token))
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            d = json.loads(r.read()).get("data", {})
        plan = (d.get("plan") or {})
        return {
            "ok": True,
            "user": d.get("username") or d.get("userId") or "—",
            "email": d.get("email"),
            "paket": plan.get("id") or plan.get("name") or "—",
            "bulan": ((d.get("monthlyUsage") or {}).get("totalUsageCreditsUsdAfterVolumeDiscount")
                      if isinstance(d.get("monthlyUsage"), dict) else None),
        }
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return {"ok": False, "pesan": "token ditolak Apify (401/403)"}
        return {"ok": False, "pesan": f"Apify menjawab HTTP {e.code}"}
    except Exception as e:
        return {"ok": False, "pesan": f"tidak bisa menghubungi Apify ({type(e).__name__})"}
