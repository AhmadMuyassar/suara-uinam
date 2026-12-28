# SUARA UINAM — Sistem Pemantauan dan Pelaporan Fasilitas Kampus

Platform web terintegrasi untuk civitas academica **Universitas Islam Negeri Alauddin Makassar** dalam memantau kondisi gedung & fasilitas, melaporkan kerusakan, melakukan evaluasi prioritas berbasis AI (dengan mekanisme *Retry Exponential Backoff* dan *Fallback*), memantau status secara *real-time* via WebSocket, serta membandingkan strategi rendering **CSR** dan **SSR**.

## Tim Pengembang (Kelompok 1 • Kelas C • SIN442430)
| No | Nama | NIM | Peran |
|----|------|-----|-------|
| 1 | Ahmad Muyassar Sur’an | 60900124068 | Backend API, Integrasi LLM & Resilience |
| 2 | Achmad Farel Nurfajri | 60900124055 | WebSocket Real-Time & Automated Testing |

Dosen Pengampu: **Muhammad Rezky, S.Pd., M.Kom**

## Cara Menjalankan di Lokal (VS Code + Laragon/MySQL)

1. **Salin konfigurasi environment**:
   ```bash
   cp .env.example .env
   ```
   Sesuaikan `DB_USER`, `DB_PASSWORD`, `DB_NAME=suara_uinam`, dan ganti `SECRET_TOKEN`.

2. **Import database MySQL**:
   Nyalakan MySQL di Laragon/XAMPP, lalu import `database/schema_mysql.sql` ke phpMyAdmin atau jalankan:
   ```bash
   mysql -u root < database/schema_mysql.sql
   ```

3. **Jalankan Backend FastAPI (Port 8000)**:
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python ../database/seed.py
   uvicorn main:app --reload --port 8000
   ```
   Swagger UI: `http://localhost:8000/docs`

4. **Jalankan WebSocket Server (Port 3001)**:
   ```bash
   cd websocket-server
   npm install
   node server.js
   ```

5. **Jalankan Frontend Server SSR & CSR (Port 3000)**:
   ```bash
   cd frontend
   npm install
   node server.js
   ```
   - Halaman Utama: `http://localhost:3000/`
   - Halaman CSR  : `http://localhost:3000/csr`
   - Halaman SSR  : `http://localhost:3000/ssr`

## Menjalankan Pengujian Otomatis
```bash
cd backend
pytest tests/ -v
```
