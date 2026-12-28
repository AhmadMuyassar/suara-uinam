/**
 * SUARA UINAM - Frontend Express Server
 * Melayani:
 * - /         : Landing Page & Aplikasi Utama terintegrasi (Dashboard, CRUD, Laporan, AI, WS, Audit)
 * - /csr      : Halaman Client-Side Rendering (Materi 10) dengan loading state & error handling
 * - /ssr      : Halaman Server-Side Rendering (Materi 10) menyusun HTML + data di server
 */

const express = require("express");
const path = require("path");

const app = express();
const PORT = Number(process.env.PORT || process.env.FRONTEND_PORT || 3000);
const BACKEND_API_URL = (process.env.BACKEND_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const WS_PUBLIC_URL = process.env.WS_PUBLIC_URL || "ws://localhost:3001";

// Cache header untuk aset statis
app.use(
  "/images",
  express.static(path.join(__dirname, "public/images"), {
    maxAge: "7d",
  })
);
app.use(
  "/styles",
  express.static(path.join(__dirname, "src/styles"), {
    maxAge: "1h",
  })
);
app.use(
  "/services",
  express.static(path.join(__dirname, "src/services"), {
    maxAge: "1h",
  })
);

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderSkylineAndFooter(wsUrl, apiUrl) {
  return `
  <div class="skyline-wrap" aria-hidden="true">
    <img src="/images/campus-skyline.png" alt="Siluet Gedung Kampus UIN Alauddin Makassar" class="skyline-img" />
  </div>
  <footer class="site-footer">
    <div class="container footer-grid">
      <div class="footer-brand">
        <div class="brand-inline">
          <img src="/images/logo-uinam.png" alt="Logo UINAM" class="logo-sm" />
          <div>
            <strong>SUARA UINAM</strong>
            <p class="muted-sm">Sistem Pemantauan &amp; Pelaporan Fasilitas Kampus</p>
          </div>
        </div>
        <p class="footer-desc">
          Platform terintegrasi berbasis FastAPI, MySQL, AI Evaluator dengan Retry &amp; Fallback,
          WebSocket Real-Time, serta strategi rendering hybrid CSR &amp; SSR.
        </p>
      </div>
      <div>
        <h4>Navigasi Cepat</h4>
        <ul class="footer-links">
          <li><a href="/">Beranda &amp; Aplikasi</a></li>
          <li><a href="/ssr">Demo SSR (/ssr)</a></li>
          <li><a href="/csr">Demo CSR (/csr)</a></li>
          <li><a href="${escapeHtml(apiUrl)}/docs" target="_blank" rel="noopener">Swagger API Docs</a></li>
        </ul>
      </div>
      <div>
        <h4>Tim Pengembang</h4>
        <p class="muted-sm">Kelompok 1 &bull; Kelas C &bull; SIN442430</p>
        <p class="muted-sm">Ahmad Muyassar Sur’an (60900124068)</p>
        <p class="muted-sm">Achmad Farel Nurfajri (60900124055)</p>
        <p class="muted-sm" style="margin-top:6px;">WS: <code>${escapeHtml(wsUrl)}</code></p>
      </div>
    </div>
    <div class="footer-bottom">
      &copy; 2026 Program Studi Sistem Informasi &bull; Fakultas Sains dan Teknologi &bull; UIN Alauddin Makassar
    </div>
  </footer>`;
}

// ===================================================
// HALAMAN UTAMA (/)
// ===================================================
app.get("/", (req, res) => {
  res.set("Cache-Control", "public, max-age=60");
  res.sendFile(path.join(__dirname, "src/pages/index.html"));
});

// Runtime config endpoint untuk frontend JS
app.get("/runtime-config.js", (req, res) => {
  res.type("application/javascript");
  res.set("Cache-Control", "no-store");
  res.send(
    `window.SUARA_CONFIG = ${JSON.stringify({
      API_URL: BACKEND_API_URL,
      WS_URL: WS_PUBLIC_URL,
    })};`
  );
});

// ===================================================
// HALAMAN /csr (Client-Side Rendering - Materi 10)
// ===================================================
app.get("/csr", (req, res) => {
  res.set("Cache-Control", "private, no-store");
  res.send(`<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SUARA UINAM — Pemantauan Fasilitas (CSR)</title>
  <link rel="stylesheet" href="/styles/main.css" />
  <script src="/runtime-config.js"></script>
</head>
<body>
  <header class="topbar">
    <div class="container nav-inner">
      <a href="/" class="brand">
        <img src="/images/logo-uinam.png" alt="Logo UIN Alauddin Makassar" class="logo-nav" />
        <div>
          <span class="brand-title">SUARA UINAM</span>
          <span class="brand-sub">Client-Side Rendering (/csr)</span>
        </div>
      </a>
      <nav class="nav-links">
        <a href="/">Beranda</a>
        <a href="/csr" class="active">CSR</a>
        <a href="/ssr">SSR</a>
      </nav>
    </div>
  </header>

  <main class="container section-pad">
    <div class="section-head">
      <span class="eyebrow">Materi 10 &bull; Client-Side Rendering</span>
      <h1>Daftar Fasilitas &amp; Laporan Terbaru (CSR)</h1>
      <p class="lead">
        Halaman ini mengirimkan HTML kerangka awal, lalu mengambil data utama dari REST API
        menggunakan JavaScript di browser lengkap dengan <em>loading state</em> dan <em>error handling</em>.
      </p>
    </div>

    <div id="csr-status" class="alert alert-info">Memuat data fasilitas &amp; laporan dari API...</div>
    <div class="kpi-grid" id="csr-kpis">
      <div class="kpi-card skeleton"><span class="kpi-label">Total Gedung</span><strong class="kpi-val">—</strong></div>
      <div class="kpi-card skeleton"><span class="kpi-label">Total Fasilitas</span><strong class="kpi-val">—</strong></div>
      <div class="kpi-card skeleton"><span class="kpi-label">Laporan Aktif</span><strong class="kpi-val">—</strong></div>
      <div class="kpi-card skeleton"><span class="kpi-label">Fasilitas Rusak</span><strong class="kpi-val">—</strong></div>
    </div>

    <div class="card" style="margin-top:24px;">
      <div class="card-head">
        <h2>Inventaris Fasilitas Kampus</h2>
        <span class="badge badge-gold">Fetched on Client</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kode</th>
              <th>Nama Fasilitas</th>
              <th>Gedung</th>
              <th>Kategori</th>
              <th>Ruang</th>
              <th>Kondisi</th>
            </tr>
          </thead>
          <tbody id="csr-facilities">
            <tr><td colspan="6" class="empty-cell">Menunggu respons API...</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </main>

  ${renderSkylineAndFooter(WS_PUBLIC_URL, BACKEND_API_URL)}

  <script>
    (async function () {
      const api = (window.SUARA_CONFIG && window.SUARA_CONFIG.API_URL) || "http://127.0.0.1:8000";
      const statusEl = document.getElementById("csr-status");
      const kpisEl = document.getElementById("csr-kpis");
      const tbody = document.getElementById("csr-facilities");
      const t0 = performance.now();

      try {
        const [sumRes, facRes] = await Promise.all([
          fetch(api + "/api/v1/dashboard/summary"),
          fetch(api + "/api/v1/facilities"),
        ]);
        if (!sumRes.ok || !facRes.ok) {
          throw new Error("Respons API gagal (" + sumRes.status + "/" + facRes.status + ")");
        }
        const sum = await sumRes.json();
        const facs = await facRes.json();
        const dt = Math.round(performance.now() - t0);

        kpisEl.innerHTML = [
          ["Total Gedung", sum.total_buildings],
          ["Total Fasilitas", sum.total_facilities],
          ["Laporan Aktif", sum.open_reports],
          ["Fasilitas Rusak", sum.damaged_facilities],
        ].map(([lbl, val]) => '<div class="kpi-card"><span class="kpi-label">' + lbl + '</span><strong class="kpi-val">' + val + '</strong></div>').join("");

        if (!facs.length) {
          tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">Belum ada data fasilitas.</td></tr>';
        } else {
          tbody.innerHTML = facs.map(f => (
            '<tr>' +
              '<td><code>' + f.code + '</code></td>' +
              '<td><strong>' + f.name + '</strong></td>' +
              '<td>' + (f.building_name || '-') + '</td>' +
              '<td>' + f.category + '</td>' +
              '<td>' + f.room_number + '</td>' +
              '<td><span class="pill pill-' + f.condition_status + '">' + f.condition_status.replace(/_/g, " ") + '</span></td>' +
            '</tr>'
          )).join("");
        }

        statusEl.className = "alert alert-success";
        statusEl.textContent = "Data berhasil dirender di sisi klien (CSR) dalam " + dt + " ms.";
      } catch (err) {
        statusEl.className = "alert alert-error";
        statusEl.textContent = "Gagal memuat data API: " + err.message + ". Pastikan backend FastAPI berjalan di " + api;
        tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">Koneksi API tidak tersedia.</td></tr>';
      }
    })();
  </script>
</body>
</html>`);
});

// ===================================================
// HALAMAN /ssr (Server-Side Rendering - Materi 10)
// ===================================================
app.get("/ssr", async (req, res) => {
  res.set("Cache-Control", "public, s-maxage=60, stale-while-revalidate=300");
  const start = Date.now();
  let sum = { total_buildings: 0, total_facilities: 0, open_reports: 0, damaged_facilities: 0 };
  let facs = [];
  let dataSource = "Backend API (MySQL)";

  try {
    const [sumRes, facRes] = await Promise.all([
      fetch(`${BACKEND_API_URL}/api/v1/dashboard/summary`),
      fetch(`${BACKEND_API_URL}/api/v1/facilities`),
    ]);
    if (!sumRes.ok || !facRes.ok) throw new Error("API status not ok");
    sum = await sumRes.json();
    facs = await facRes.json();
  } catch {
    dataSource = "Fallback SSR Snapshot (Backend API offline)";
    sum = { total_buildings: 4, total_facilities: 8, open_reports: 3, damaged_facilities: 3 };
    facs = [
      { code: "FST-AC-301", name: "AC Split Ruang Kuliah 301", building_name: "Gedung FST", category: "AC", room_number: "R.301", condition_status: "rusak_ringan" },
      { code: "FST-PRJ-204", name: "Proyektor LCD Ruang 204", building_name: "Gedung FST", category: "Proyektor", room_number: "R.204", condition_status: "baik" },
      { code: "FST-WIFI-LT3", name: "Access Point WiFi Lantai 3", building_name: "Gedung FST", category: "Jaringan", room_number: "Koridor Lt.3", condition_status: "rusak_berat" },
      { code: "PRP-SAN-LT1", name: "Toilet Pria Lantai 1", building_name: "Perpustakaan Pusat", category: "Sanitasi", room_number: "WC-P1", condition_status: "rusak_ringan" },
    ];
  }
  const renderMs = Date.now() - start;

  const rowsHtml = facs
    .map(
      (f) => `<tr>
        <td><code>${escapeHtml(f.code)}</code></td>
        <td><strong>${escapeHtml(f.name)}</strong></td>
        <td>${escapeHtml(f.building_name || "-")}</td>
        <td>${escapeHtml(f.category)}</td>
        <td>${escapeHtml(f.room_number)}</td>
        <td><span class="pill pill-${escapeHtml(f.condition_status)}">${escapeHtml(String(f.condition_status).replace(/_/g, " "))}</span></td>
      </tr>`
    )
    .join("");

  res.send(`<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SUARA UINAM — Pemantauan Fasilitas (SSR)</title>
  <link rel="stylesheet" href="/styles/main.css" />
</head>
<body>
  <header class="topbar">
    <div class="container nav-inner">
      <a href="/" class="brand">
        <img src="/images/logo-uinam.png" alt="Logo UIN Alauddin Makassar" class="logo-nav" />
        <div>
          <span class="brand-title">SUARA UINAM</span>
          <span class="brand-sub">Server-Side Rendering (/ssr)</span>
        </div>
      </a>
      <nav class="nav-links">
        <a href="/">Beranda</a>
        <a href="/csr">CSR</a>
        <a href="/ssr" class="active">SSR</a>
      </nav>
    </div>
  </header>

  <main class="container section-pad">
    <div class="section-head">
      <span class="eyebrow">Materi 10 &bull; Server-Side Rendering</span>
      <h1>Daftar Fasilitas &amp; Laporan Terbaru (SSR)</h1>
      <p class="lead">
        Seluruh HTML dan data di bawah ini disusun langsung di sisi server sebelum dikirim ke browser,
        sehingga konten utama tampil seketika tanpa menunggu panggilan API dari klien.
      </p>
    </div>

    <div class="alert alert-success">
      Dirender penuh di server dalam <strong>${renderMs} ms</strong> &bull; Sumber data: <strong>${escapeHtml(dataSource)}</strong>.
    </div>

    <div class="kpi-grid">
      <div class="kpi-card"><span class="kpi-label">Total Gedung</span><strong class="kpi-val">${sum.total_buildings}</strong></div>
      <div class="kpi-card"><span class="kpi-label">Total Fasilitas</span><strong class="kpi-val">${sum.total_facilities}</strong></div>
      <div class="kpi-card"><span class="kpi-label">Laporan Aktif</span><strong class="kpi-val">${sum.open_reports}</strong></div>
      <div class="kpi-card"><span class="kpi-label">Fasilitas Rusak</span><strong class="kpi-val">${sum.damaged_facilities}</strong></div>
    </div>

    <div class="card" style="margin-top:24px;">
      <div class="card-head">
        <h2>Inventaris Fasilitas Kampus</h2>
        <span class="badge badge-green">Rendered on Server</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kode</th>
              <th>Nama Fasilitas</th>
              <th>Gedung</th>
              <th>Kategori</th>
              <th>Ruang</th>
              <th>Kondisi</th>
            </tr>
          </thead>
          <tbody>
            ${rowsHtml || '<tr><td colspan="6" class="empty-cell">Belum ada data fasilitas.</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  </main>

  ${renderSkylineAndFooter(WS_PUBLIC_URL, BACKEND_API_URL)}
</body>
</html>`);
});

app.listen(PORT, () => {
  console.log(`[SUARA UINAM Web] Berjalan di http://localhost:${PORT}`);
  console.log(`  - Utama : http://localhost:${PORT}/`);
  console.log(`  - CSR   : http://localhost:${PORT}/csr`);
  console.log(`  - SSR   : http://localhost:${PORT}/ssr`);
});
