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

# pola URL profil -> tangkap username-nya
_URL_IG = re.compile(
    r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{1,40})/?(?:[?#].*)?$", re.I)
_URL_TT = re.compile(
    r"^https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._]{1,40})/?(?:[?#].*)?$", re.I)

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
        return m.group(1).lower(), "dari URL Instagram"

    # URL profil TikTok
    m = _URL_TT.match(s)
    if m:
        return m.group(1).lower(), "dari URL TikTok"

    # tautan POSTINGAN Instagram: sering tertukar dengan profil
    if re.match(r"^https?://(?:www\.)?instagram\.com/(?:p|reel|reels|tv)/", s, re.I):
        return None, "itu tautan postingan, bukan profil"

    # URL apa pun yang tidak dikenali -> tolak, jangan simpan sampah
    if s.lower().startswith(("http://", "https://")):
        return None, "URL tidak dikenali (bukan profil Instagram/TikTok)"

    # @handle atau username polos
    calon = s.lstrip("@").strip()
    # buang sisa spasi / karakter aneh
    if not _POLA_USER.match(calon):
        return None, "username hanya boleh huruf, angka, titik, garis bawah"

    return calon.lower(), "username"
