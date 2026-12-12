"""Normalisasi input akun: terima username, URL profil, atau @handle.

Kenapa perlu: pengguna sering menyalin URL profil dari browser, bukan
mengetik username. Tanpa normalisasi, URL tersimpan apa adanya dan
pencocokan dengan respons Apify gagal -> akun tampak "tidak ada".

Semua fungsi murni: tidak menyentuh DB, mudah diuji.

Bentuk masukan yang diterima
  mukhroeji
  @mukhroeji
  https://www.instagram.com/mukhroeji/
  https://www.instagram.com/mukhroeji/?hl=id
  https://www.tiktok.com/@ullymuzakir
  https://www.tiktok.com/@ullymuzakir?lang=id
  https://instagram.com/p/DgpCP9gpt_A/   -> None (itu link POSTINGAN)
"""
import re

# karakter sah username di IG dan TikTok
_POLA_USER = re.compile(r"^[A-Za-z0-9._]{1,40}$")

# Facebook: username halaman boleh mengandung tanda hubung dan lebih panjang
# dari IG/TikTok. Contoh nyata: `ilkom-ubbg`, `Smk-Negeri-1-Banda-Aceh`.
_POLA_USER_FB = re.compile(r"^[A-Za-z0-9._-]{3,80}$")

# pola URL profil -> tangkap username-nya
_URL_IG = re.compile(
    r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{1,40})/?(?:[?#].*)?$", re.I)
_URL_TT = re.compile(
    r"^https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._]{1,40})/?(?:[?#].*)?$", re.I)
# Facebook punya TIGA bentuk URL profil yang sah, dan ketiganya beredar:
#   /namahalaman                 -> nama halaman
#   /profile.php?id=123456789    -> akun lama (banyak akun kampus begini)
#   /people/Nama-Halaman/123456  -> bentuk baru, ID di segmen terakhir
# Ketiganya disimpan sebagai username polos supaya satu format di DB:
#   facebook.com/123456789 juga valid, jadi ID numerik aman dipakai apa adanya.
_URL_FB = re.compile(
    r"^https?://(?:www\.|m\.|web\.)?facebook\.com/(?!groups/|watch|reel|story|share)"
    r"([A-Za-z0-9._-]{3,80})/?(?:[?#].*)?$", re.I)
# /profile.php?id=… -> ambil angkanya. `\d{5,}` supaya tidak menangkap ?id=1.
_URL_FB_ID = re.compile(
    r"^https?://(?:www\.|m\.|web\.)?facebook\.com/profile\.php\?(?:[^#]*&)?id=(\d{5,})",
    re.I)
# /people/Nama-Halaman/123456 -> ambil segmen numerik terakhir
_URL_FB_PEOPLE = re.compile(
    r"^https?://(?:www\.|m\.|web\.)?facebook\.com/people/[^/]+/(\d{5,})", re.I)
# path Facebook yang BUKAN profil
_FB_BUKAN_PROFIL = {"groups", "watch", "reel", "reels", "story", "stories",
                    "share", "events", "marketplace", "gaming", "login"}

# path Instagram yang BUKAN profil
_IG_BUKAN_PROFIL = {"p", "reel", "reels", "tv", "stories", "explore",
                    "accounts", "direct", "about", "legal", "developer"}


def username_dari(teks, platform=None):
    """Ambil username bersih dari apa pun yang ditempel pengguna.

    Kembalikan (username, keterangan) — username None kalau tidak bisa
    dipastikan. `keterangan` dipakai untuk pesan yang bisa ditindaklanjuti.
    """
    s = (teks or "").strip()
    if not s:
        return None, "kosong"

    # URL profil Instagram
    m = _URL_IG.match(s)
    if m:
        # Platform salah -> tolak. Tanpa ini, URL Instagram yang ditempel di
        # kartu Facebook tersimpan sebagai akun Facebook berisi username IG,
        # dan collector FB akan mencari halaman yang tidak ada.
        if platform and platform != "instagram":
            return None, "itu URL Instagram — tempel di kartu Instagram"
        return m.group(1).lower(), "dari URL Instagram"

    # URL profil TikTok
    m = _URL_TT.match(s)
    if m:
        if platform and platform != "tiktok":
            return None, "itu URL TikTok — tempel di kartu TikTok"
        return m.group(1).lower(), "dari URL TikTok"

    # URL profil Facebook — hanya kalau platform-nya memang facebook.
    # Tanpa penjagaan ini, URL facebook yang ditempel saat platform=instagram
    # akan tersimpan sebagai akun IG dengan username halaman FB.
    if platform == "facebook":
        # urutan penting: profile.php dan /people/ harus dicoba SEBELUM pola
        # umum, karena pola umum akan menangkap "profile.php" sebagai nama.
        m = _URL_FB_ID.match(s)
        if m:
            return m.group(1), "dari URL Facebook, ID akun"
        m = _URL_FB_PEOPLE.match(s)
        if m:
            return m.group(1), "dari URL Facebook, ID akun"
        m = _URL_FB.match(s)
        if m and m.group(1).lower() not in _FB_BUKAN_PROFIL:
            return m.group(1).lower(), "dari URL Facebook"

    # tautan POSTINGAN Instagram: sering tertukar dengan profil
    if re.match(r"^https?://(?:www\.)?instagram\.com/(?:p|reel|reels|tv)/", s, re.I):
        return None, "itu tautan postingan, bukan profil"

    # URL apa pun yang tidak dikenali -> tolak, jangan simpan sampah
    if s.lower().startswith(("http://", "https://")):
        return None, ("URL tidak dikenali (bukan profil Instagram/TikTok"
                      + ("/Facebook)" if platform == "facebook" else ")"))

    # @handle atau username polos
    calon = s.lstrip("@").strip()
    # buang sisa spasi / karakter aneh
    pola = _POLA_USER_FB if platform == "facebook" else _POLA_USER
    if not pola.match(calon):
        return None, ("username hanya boleh huruf, angka, titik, garis bawah"
                      + (", dan tanda hubung" if platform == "facebook" else ""))

    return calon.lower(), "username"
