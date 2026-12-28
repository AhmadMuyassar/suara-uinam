# Project Requirement Document (PRD) — SUARA UINAM

- **Nama Aplikasi**: SUARA UINAM (*Sistem Pemantauan dan Pelaporan Fasilitas Kampus*)
- **Institusi**: Universitas Islam Negeri Alauddin Makassar (Kampus II Samata)
- **Mata Kuliah**: Pemrograman Lanjut (SIN442430)

## 1. Latar Belakang
Pelaporan kerusakan fasilitas kampus (AC, proyektor, jaringan WiFi, laboratorium, sanitasi, dan listrik) sering kali masih dilakukan secara manual melalui pesan WhatsApp yang tidak terstruktur, sehingga menyulitkan tim sarana prasarana memprioritaskan perbaikan dan melacak riwayat penanganan.

## 2. Permasalahan
1. Tidak adanya kanal terpusat untuk melaporkan dan melacak status kerusakan fasilitas dengan kode tiket unik.
2. Sulitnya menentukan prioritas penanganan secara cepat dan objektif.
3. Tidak adanya pembaruan status *real-time* kepada pelapor dan teknisi.
4. Tidak adanya pencatatan *audit log* terstruktur untuk evaluasi kualitas layanan.

## 3. Tujuan Pengembangan
1. Menyediakan aplikasi web terintegrasi berbasis Python (FastAPI) + JavaScript (Node.js/Express) + MySQL.
2. Mengimplementasikan seluruh 10 materi praktikum Pemrograman Lanjut dalam satu sistem nyata.
3. Menghasilkan evaluasi prioritas laporan otomatis berbasis AI Evaluator yang tangguh (*retry + fallback*).
4. Menyediakan perbandingan performa rendering **CSR** vs **SSR** melalui audit Google Chrome Lighthouse.

## 4. Target Pengguna
- **Mahasiswa / Dosen**: Melaporkan kerusakan fasilitas dan memantau status tiket.
- **Teknisi / Sarpras**: Memverifikasi, memproses, dan menyelesaikan perbaikan fasilitas.
- **Admin**: Mengelola data master gedung/fasilitas dan memantau *audit log*.

## 5. Functional Requirements
- FR-01: Autentikasi pengguna (register, login, profil `/me`, PBKDF2 hashing, HMAC token).
- FR-02: CRUD data fasilitas dan gedung kampus pada database MySQL.
- FR-03: Pengajuan laporan kerusakan dengan validasi Pydantic dan kode tiket UUID.
- FR-04: Evaluasi prioritas otomatis (Grade A–D, `similarity_score` 0.0–1.0, `notes`) menggunakan `IAIEvaluator`.
- FR-05: Mekanisme Retry (exponential backoff, maks 3x) dan Fallback lokal dengan structured JSON logging.
- FR-06: Audit Log dual-layer: `MemoryLogTracker` (`namedtuple`, `Counter`, `defaultdict(list)`, `set`) + tabel `audit_logs` MySQL.
- FR-07: Komunikasi real-time WebSocket (jumlah pengguna online, pesan ber-timestamp, server push tiap 5 detik).
- FR-08: Penyajian data fasilitas melalui dua strategi rendering: `/csr` dan `/ssr`.

## 6. Non-Functional Requirements
- NFR-01: Keamanan (validasi backend, parameterized query via SQLAlchemy ORM, CORS, secret via `.env`).
- NFR-02: Ketahanan sistem (*resilience*): kegagalan layanan AI tidak menghentikan proses pelaporan.
- NFR-03: Observability: header `X-Correlation-ID`, `X-Process-Time-Ms`, dan file log JSONL.
- NFR-04: Performa: halaman `/ssr` menargetkan FCP ≤ 1.8s dan LCP ≤ 2.5s pada throttling Fast 3G.

## 7. Ruang Lingkup & Batasan Sistem
- Ruang lingkup berfokus pada gedung dan fasilitas utama Kampus II Samata UINAM.
- Integrasi AI menggunakan simulasi lokal (`MockAIEvaluator` dan `RuleBasedAIEvaluator`) di balik abstraksi `IAIEvaluator` agar mudah diganti dengan API LLM eksternal tanpa mengubah *business logic*.
