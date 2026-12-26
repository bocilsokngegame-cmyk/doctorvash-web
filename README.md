# doctorvash-web — Noir Concierge Monochrome Web Dashboard (Vercel)

Repositori khusus antarmuka web **doctorvash** berbasis **FastAPI + Jinja2 + SQLAlchemy Async + Pillow** yang dioptimalkan untuk **Vercel Serverless** (`api/index.py` + `vercel.json`). Bot Discord-nya dipisahkan ke repositori `doctorvash-bot` untuk di-host di **Wispbyte**.

## Fitur Web
- **The Grand Lobby (`/`):** Pratinjau kartu sambutan *Standard vs Royal Suite*, matriks fitur, undang bot, dan login Discord OAuth2.
- **Pilih Kediaman (`/servers`):** Daftar server tempat pengguna memiliki izin `Manage Server / Administrator`.
- **Dashboard 6 Modul (`/dashboard/{serverId}`):** Editor Sambutan Split-Screen + Live Preview Discord Dark Mode & PNG Pillow, Panel Lencana (Reaction/Button/Dropdown), Layanan DM Concierge & Audit Log, Auto-Mod & Audit Logging, Rank Card, Role Rewards, Toko Ekonomi, Custom Commands, & Social Feeds.
- **Portal Royal Suite (`/redeem`) & Brankas Owner (`/admin/keys`):** Penukaran Kunci Emas atomik sekali pakai (`VASH-XXXX-XXXX-XXXX`).

## Menjalankan Lokal
```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.\.venv\Scripts\python.exe dev_server.py
```

## Verifikasi
```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check .
```
