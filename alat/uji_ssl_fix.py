"""Uji perbaikan SSL: collector harus jalan walau dijalankan tanpa env shell."""
import subprocess
import sys

AKAR = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"

# Panggil fungsi run() langsung dengan token palsu. Tujuannya BUKAN berhasil
# mengambil data (token palsu pasti 401), tapi memastikan SSL tidak lagi
# melempar CERTIFICATE_VERIFY_FAILED sebelum sampai ke server.
KODE = r'''
import sys
sys.path.insert(0, ".")
import collect
ctx = collect._ssl_context()
print("  cafile terpakai:", ctx.cert_store_stats())
try:
    collect.run("apify~instagram-profile-scraper", {"usernames": ["x"]}, "token_palsu")
    print("  hasil: BERHASIL (tak terduga)")
except Exception as e:
    pesan = str(e)
    if "CERTIFICATE_VERIFY_FAILED" in pesan:
        print(f"  GAGAL SSL masih muncul: {pesan[:90]}")
        sys.exit(1)
    print(f"  SSL LOLOS, error lain (wajar): {type(e).__name__}: {pesan[:70]}")
'''

print("=== 1. shell biasa ===")
r = subprocess.run([sys.executable, "-c", KODE], cwd=AKAR,
                   capture_output=True, text=True)
print(r.stdout or r.stderr)

print("=== 2. seperti cron (env -i, TANPA SSL_CERT_FILE) ===")
r = subprocess.run(["/usr/bin/env", "-i", sys.executable, "-c", KODE], cwd=AKAR,
                   capture_output=True, text=True)
print(r.stdout or r.stderr)
print("exit:", r.returncode)
sys.exit(r.returncode)
