# API Documentation — SUARA UINAM (FastAPI v1)

Base URL: `http://localhost:8000`  
Swagger UI: `http://localhost:8000/docs`

| Method | Endpoint | Fungsi & Hak Akses | Status Code |
|--------|----------|--------------------|-------------|
| GET | `/health` | Health check kesiapan API & koneksi MySQL (Publik) | 200, 503 |
| POST | `/api/v1/auth/register` | Registrasi akun (Opsional via API) | 201, 409, 422 |
| POST | `/api/v1/auth/login` | Login akun petugas / auto-login `NIM@uin-alauddin.ac.id` | 200, 401, 422 |
| GET | `/api/v1/auth/me` | Profil pengguna aktif (Wajib Login) | 200, 401 |
| POST | `/api/v1/auth/ws-ticket` | One-Time Ticket handshake WebSocket | 200 |
| GET | `/api/v1/dashboard/summary` | Statistik dashboard kampus (Publik) | 200 |
| GET | `/api/v1/buildings` | Daftar gedung kampus | 200 |
| POST | `/api/v1/buildings` | Tambah gedung (Khusus Admin) | 201, 401, 403, 409 |
| GET | `/api/v1/facilities` | Daftar fasilitas (filter gedung/kategori/kondisi) | 200 |
| GET | `/api/v1/facilities/{id}` | Detail fasilitas | 200, 404 |
| POST | `/api/v1/facilities` | Tambah fasilitas baru (Khusus Admin) | 201, 401, 403, 409, 422 |
| PUT | `/api/v1/facilities/{id}` | Perbarui data fasilitas (Khusus Admin) | 200, 401, 403, 404, 422 |
| DELETE | `/api/v1/facilities/{id}` | Hapus fasilitas (Khusus Admin) | 204, 401, 403, 404 |
| GET | `/api/v1/reports` | Daftar laporan (Mahasiswa: milik sendiri; Staff: semua) | 200 |
| GET | `/api/v1/reports/{id}` | Detail laporan + bukti foto + evaluasi AI terakhir | 200, 404 |
| POST | `/api/v1/reports` | Kirim laporan + bukti foto (`evidence_image_data`) + UUID (Wajib Login) | 201, 401, 404, 422 |
| PATCH | `/api/v1/reports/{id}` | Ubah status kapan pun / catatan teknisi (Admin & Teknisi) | 200, 401, 403, 404, 422 |
| DELETE | `/api/v1/reports/{id}` | Hapus laporan (Khusus Admin) | 204, 401, 403, 404 |
| POST | `/api/v1/reports/{id}/evaluate` | Jalankan AI Evaluator (`none`, `transient`, `always_fail`) (Admin & Teknisi) | 200, 401, 403, 404 |
| GET | `/api/v1/audit-logs` | Ringkasan `MemoryLogTracker` + riwayat DB (Khusus Admin) | 200, 401, 403 |
| GET | `/uploads/{filename}` | Sajikan file bukti foto laporan kerusakan | 200, 404 |
