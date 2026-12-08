"""Uji panel token: pastikan token asli TIDAK PERNAH muncul di HTML."""
import re, sys
import requests

B = "http://127.0.0.1:8110"
s = requests.Session()

def masuk(user="kaprodi", sandi="UjiCoba12345"):
    r = s.get(B + "/login")
    tok = re.search(r'name="csrf"[^>]*value="([^"]+)"', r.text)
    d = {"user": user, "sandi": sandi}
    if tok:
        d["csrf"] = tok.group(1)
    return s.post(B + "/login", data=d, allow_redirects=True)

masuk()
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import kredensial

asli, sumber = kredensial.baca()
print("token asli ada:", bool(asli), "sumber:", sumber)

r = s.get(B + "/developer")
h = r.text
print("HTTP:", r.status_code, "panjang:", len(h))

# 1. token utuh tidak boleh muncul di HTML
print("\n[1] TOKEN UTUH BOCOR?", "BOCOR!" if asli and asli in h else "aman (tidak ada)")

# 2. potongan tengah token juga tidak boleh ada
tengah = asli[20:30] if asli else "xxxx"
print("[2] potongan tengah bocor?", "BOCOR!" if asli and tengah in h else "aman")

# 3. bentuk bertopeng muncul
top = kredensial.topeng(asli)
print("[3] topeng tampil:", top in h if top else "n/a", "->", top)

# 4. panel terlipat, bukan terbuka
print("[4] pakai <details>:", "<details" in h)
print("[5] form token ada:", 'name="token"' in h)

# 6. tombol uji & hapus ada
print("[6] tombol uji:", 'value="uji"' in h, "| hapus:", 'value="hapus"' in h)

# 7. input type=password (tidak terlihat saat diketik)
print("[7] input password:", 'type="password"' in h)

# 8. tidak ada token di komentar HTML
kom = re.findall(r"<!--.*?-->", h, re.S)
bocor_kom = any(asli and asli in k for k in kom)
print("[8] token di komentar HTML:", "BOCOR!" if bocor_kom else "aman")
