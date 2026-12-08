"""Entry point untuk Passenger (cPanel "Setup Python App").

Passenger TIDAK menjalankan `python app.py` — ia mengimpor variabel bernama
`application` dari berkas ini. Karena itu `app.run()` tidak pernah dipanggil
di sini; server yang menangani socket.

collect.py TIDAK bisa jalan lewat berkas ini: Passenger hanya melayani HTTP.
Pengambilan data dijadwalkan terpisah lewat cron job.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from app import app as application  # noqa: E402
