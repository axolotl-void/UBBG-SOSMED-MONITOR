"""Uji SSL di lingkungan seperti cron: tanpa env shell pengguna.

Cron di macOS menjalankan tugas dengan environment minimal — tidak mewarisi
variabel seperti SSL_CERT_FILE / PATH lengkap dari shell Terminal. Kalau
kegagalan hanya muncul saat cron, penyebabnya ada di environment, bukan kode.
"""
import os
import ssl
import subprocess
import sys

KODE = r'''
import ssl, sys, urllib.request
print("  python:", sys.executable)
p = ssl.get_default_verify_paths()
print("  cafile:", p.cafile)
print("  openssl_cafile:", p.openssl_cafile)
print("  SSL_CERT_FILE:", os.environ.get("SSL_CERT_FILE") if (os:=__import__("os")) else None)
try:
    urllib.request.urlopen("https://api.apify.com/v2/users/me", timeout=15)
    print("  hasil: BERHASIL")
except Exception as e:
    print(f"  hasil: {type(e).__name__}: {str(e)[:100]}")
'''

print("=== 1. environment shell biasa ===")
r = subprocess.run([sys.executable, "-c", KODE], capture_output=True, text=True)
print(r.stdout or r.stderr)

print("=== 2. environment seperti cron (env -i) ===")
r = subprocess.run(["/usr/bin/env", "-i", sys.executable, "-c", KODE],
                   capture_output=True, text=True)
print(r.stdout or r.stderr)

print("=== 3. env -i + SSL_CERT_FILE=certifi ===")
import certifi
r = subprocess.run(["/usr/bin/env", "-i", f"SSL_CERT_FILE={certifi.where()}",
                    sys.executable, "-c", KODE], capture_output=True, text=True)
print(r.stdout or r.stderr)
