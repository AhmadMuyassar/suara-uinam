# API Documentation — SUARA UINAM (FastAPI v1)

Base URL: `http://localhost:8000`  
Swagger UI: `http://localhost:8000/docs`

| Method | Endpoint | Fungsi | Status Code |
|--------|----------|--------|-------------|
| GET | `/health` | Health check kesiapan API & koneksi MySQL | 200, 503 |
| POST | `/api/v1/auth/register` | Registrasi pengguna baru | 201, 409, 422 |
| POST | `/api/v1/auth/login` | Login & penerbitan token HMAC | 200, 401, 422 |
| GET | `/api/v1/auth/me` | Profil pengguna aktif | 200, 401 |
| POST | `/api/v1/auth/ws-ticket` | One-Time Ticket handshake WebSocket | 200 |
| GET | `/api/v1/dashboard/summary` | Statistik dashboard kampus | 200 |
| GET | `/api/v1/buildings` | Daftar gedung kampus | 200 |
| POST | `/api/v1/buildings` | Tambah gedung (Admin/Teknisi) | 201, 401, 403, 409 |
| GET | `/api/v1/facilities` | Daftar fasilitas (filter gedung/kategori/kondisi) | 200 |
| GET | `/api/v1/facilities/{id}` | Detail fasilitas | 200, 404 |
| POST | `/api/v1/facilities` | Tambah fasilitas baru | 201, 404, 409, 422 |
| PUT | `/api/v1/facilities/{id}` | Perbarui data fasilitas | 200, 404, 422 |
| DELETE | `/api/v1/facilities/{id}` | Hapus fasilitas | 204, 404 |
| GET | `/api/v1/reports` | Daftar laporan kerusakan | 200 |
| GET | `/api/v1/reports/{id}` | Detail laporan + evaluasi AI terakhir | 200, 404 |
| POST | `/api/v1/reports` | Kirim laporan baru (UUID + auto AI evaluation) | 201, 404, 422 |
| PATCH | `/api/v1/reports/{id}` | Update status/catatan teknisi (validasi transisi) | 200, 404, 422 |
| DELETE | `/api/v1/reports/{id}` | Hapus laporan | 204, 404 |
| POST | `/api/v1/reports/{id}/evaluate` | Jalankan AI Evaluator (`none`, `transient`, `always_fail`) | 200, 404 |
| GET | `/api/v1/audit-logs` | Ringkasan `MemoryLogTracker` + riwayat DB | 200 |
