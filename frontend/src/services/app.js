/**
 * SUARA UINAM - Frontend Application Logic
 * Terintegrasi dengan REST API FastAPI (RBAC: Admin, Teknisi, Mahasiswa) & WebSocket Server Node.js
 */

(function () {
  const cfg = window.SUARA_CONFIG || {};
  const API_URL = (cfg.API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  const WS_URL = cfg.WS_URL || "ws://localhost:3001";

  let authToken = localStorage.getItem("suara_token") || null;
  let currentUser = null;
  try {
    currentUser = JSON.parse(localStorage.getItem("suara_user") || "null");
  } catch {
    currentUser = null;
  }

  let ws = null;
  let wsReconnectDelay = 1000;
  let buildingsCache = [];
  let facilitiesCache = [];
  let pendingEvidenceDataUrl = null;

  const $ = (id) => document.getElementById(id);

  // ============ NOTIFIKASI GLOBAL & MODAL ============
  function showToast(message, type = "info") {
    const el = $("global-alert");
    if (!el) return;
    el.className = `alert alert-${type}`;
    el.textContent = message;
    el.style.display = "block";
    clearTimeout(el._timer);
    el._timer = setTimeout(() => { el.style.display = "none"; }, 6500);
  }

  function showAuthAlert(message, type = "error") {
    const el = $("auth-alert");
    if (!el) return;
    el.className = `alert alert-${type}`;
    el.textContent = message;
    el.style.display = "block";
  }

  function hideAuthAlert() {
    const el = $("auth-alert");
    if (el) el.style.display = "none";
  }

  function formatApiError(data, status) {
    if (!data) return `Terjadi kesalahan (HTTP ${status}).`;
    if (typeof data.message === "string" && data.message.trim()) return data.message;
    if (typeof data.detail === "string" && data.detail.trim()) return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail
        .map((d) => {
          const field = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : "input";
          return `Field '${field}': ${d.msg}`;
        })
        .join(" | ");
    }
    return `Terjadi kesalahan pada server (HTTP ${status}).`;
  }

  async function apiFetch(endpoint, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (authToken) headers["Authorization"] = `Bearer ${authToken}`;

    let res;
    try {
      res = await fetch(`${API_URL}${endpoint}`, Object.assign({}, options, { headers }));
    } catch {
      throw new Error(`Tidak dapat terhubung ke server backend (${API_URL}). Pastikan FastAPI sedang berjalan.`);
    }

    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));

    if (!res.ok) {
      const msg = formatApiError(data, res.status);
      if (res.status === 401 && !endpoint.includes("/auth/login")) {
        clearSession();
        renderAuthUI();
        openAuth("Sesi login Anda telah berakhir. Silakan masuk kembali.");
      }
      throw new Error(msg);
    }
    return data;
  }

  function clearSession() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem("suara_token");
    localStorage.removeItem("suara_user");
  }

  // ============ PREVIEW BUKTI GAMBAR ============
  const repImageInput = $("rep-image");
  repImageInput?.addEventListener("change", () => {
    const file = repImageInput.files?.[0];
    const wrap = $("rep-image-preview-wrap");
    const img = $("rep-image-preview");
    if (!file) {
      pendingEvidenceDataUrl = null;
      if (wrap) wrap.style.display = "none";
      return;
    }
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      pendingEvidenceDataUrl = null;
      repImageInput.value = "";
      if (wrap) wrap.style.display = "none";
      showToast("Format bukti foto harus JPG, PNG, atau WEBP.", "error");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      pendingEvidenceDataUrl = null;
      repImageInput.value = "";
      if (wrap) wrap.style.display = "none";
      showToast("Ukuran bukti foto maksimal 2 MB.", "error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      pendingEvidenceDataUrl = String(reader.result);
      if (img) img.src = pendingEvidenceDataUrl;
      if (wrap) wrap.style.display = "block";
    };
    reader.readAsDataURL(file);
  });

  const imageModal = $("image-modal");
  function openImagePreview(src, title) {
    if (!imageModal) return;
    $("image-modal-title").textContent = title || "Bukti Foto Laporan";
    $("image-modal-src").src = src;
    imageModal.classList.add("open");
  }
  $("btn-close-image")?.addEventListener("click", () => imageModal?.classList.remove("open"));
  imageModal?.addEventListener("click", (e) => {
    if (e.target === imageModal) imageModal.classList.remove("open");
  });

  // ============ NAVIGASI & TABS ============
  function switchTab(target) {
    document.querySelectorAll("[data-tab]").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    const btn = document.querySelector(`[data-tab="${target}"]`);
    const panel = $(`tab-${target}`);
    if (btn) btn.classList.add("active");
    if (panel) panel.classList.add("active");
    if (target === "audit") loadAuditLogs();
    if (target === "facilities" && !facilitiesCache.length) loadAllData();
  }

  document.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // ============ AUTH MODAL ============
  const authModal = $("auth-modal");
  function openAuth(infoMessage = "") {
    hideAuthAlert();
    if (infoMessage) showAuthAlert(infoMessage, "info");
    if (authModal) authModal.classList.add("open");
    $("login-email")?.focus();
  }

  function closeAuth() {
    hideAuthAlert();
    if (authModal) authModal.classList.remove("open");
  }

  $("btn-open-auth")?.addEventListener("click", () => openAuth());
  $("btn-gate-login")?.addEventListener("click", () => openAuth());
  $("btn-close-auth")?.addEventListener("click", closeAuth);
  authModal?.addEventListener("click", (e) => {
    if (e.target === authModal) closeAuth();
  });

  $("btn-hero-login")?.addEventListener("click", () => {
    if (currentUser && authToken) {
      $("workspace")?.scrollIntoView({ behavior: "smooth" });
    } else {
      openAuth();
    }
  });

  // ============ RBAC UI RENDER ============
  function renderAuthUI() {
    const btnOpen = $("btn-open-auth");
    const userBadge = $("user-badge");
    const btnLogout = $("btn-logout");
    const authGate = $("auth-gate");
    const protectedWs = $("workspace-protected");
    const roleBar = $("role-info-bar");
    const tabFac = $("tab-btn-facilities");
    const tabAudit = $("tab-btn-audit");
    const aiSelect = $("ai-provider-select");
    const heroBtn = $("btn-hero-login");
    const formCard = $("report-form-card");
    const reportsLayout = $("reports-layout");

    if (currentUser && authToken) {
      const role = currentUser.role;
      const isAdmin = role === "admin";
      const isStaff = isAdmin || role === "teknisi";

      if (btnOpen) btnOpen.style.display = "none";
      if (userBadge) {
        userBadge.style.display = "inline-flex";
        userBadge.textContent = `${currentUser.full_name} • ${role.toUpperCase()}`;
      }
      if (btnLogout) btnLogout.style.display = "inline-flex";
      if (heroBtn) heroBtn.textContent = "Buka Ruang Kerja →";
      if (authGate) authGate.style.display = "none";
      if (protectedWs) protectedWs.style.display = "block";

      // Admin & Teknisi hanya memverifikasi laporan (tidak perlu form kirim laporan)
      if (formCard) formCard.style.display = isStaff ? "none" : "block";
      if (reportsLayout) {
        reportsLayout.style.gridTemplateColumns = isStaff ? "1fr" : "";
      }

      if (tabFac) tabFac.style.display = isAdmin ? "inline-flex" : "none";
      if (tabAudit) tabAudit.style.display = isAdmin ? "inline-flex" : "none";
      if (aiSelect) aiSelect.style.display = isStaff ? "inline-block" : "none";

      if (!isAdmin) switchTab("reports");

      if (roleBar) {
        if (isAdmin) {
          roleBar.className = "alert alert-success";
          roleBar.textContent = "Mode ADMIN: Verifikasi laporan & bukti foto, atur status kapan pun, jalankan evaluasi AI, kelola CRUD fasilitas, dan tinjau Audit Log.";
        } else if (role === "teknisi") {
          roleBar.className = "alert alert-info";
          roleBar.textContent = "Mode TEKNISI: Verifikasi laporan & bukti foto, perbarui status penanganan kapan pun, serta jalankan evaluasi AI.";
        } else {
          roleBar.className = "alert alert-info";
          roleBar.textContent = "Mode PENGGUNA (Mahasiswa): Kirim laporan kerusakan beserta bukti foto dan pantau status tiket milik Anda.";
        }
      }

      if ($("rep-name")) $("rep-name").value = currentUser.full_name;
      if ($("rep-nim")) $("rep-nim").value = currentUser.nim_nip;
    } else {
      if (btnOpen) btnOpen.style.display = "inline-flex";
      if (userBadge) userBadge.style.display = "none";
      if (btnLogout) btnLogout.style.display = "none";
      if (heroBtn) heroBtn.textContent = "Masuk untuk Melapor →";
      if (authGate) authGate.style.display = "block";
      if (protectedWs) protectedWs.style.display = "none";
    }
  }

  $("btn-logout")?.addEventListener("click", () => {
    clearSession();
    buildingsCache = [];
    facilitiesCache = [];
    renderAuthUI();
    showToast("Anda telah keluar dari akun.", "info");
  });

  // ============ LOGIN FORM ============
  $("login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAuthAlert();

    const email = ($("login-email")?.value || "").trim();
    const password = $("login-password")?.value || "";
    const submitBtn = $("btn-login-submit");

    if (!email) {
      showAuthAlert("Email wajib diisi.", "error");
      $("login-email")?.focus();
      return;
    }
    if (!email.includes("@") || !email.split("@")[1]?.includes(".")) {
      showAuthAlert("Format email tidak valid. Gunakan email yang benar.", "error");
      $("login-email")?.focus();
      return;
    }
    if (!password) {
      showAuthAlert("Password wajib diisi.", "error");
      $("login-password")?.focus();
      return;
    }
    if (password.length < 6) {
      showAuthAlert("Password minimal 6 karakter.", "error");
      $("login-password")?.focus();
      return;
    }

    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Memeriksa...";
    }

    try {
      const data = await apiFetch("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      authToken = data.access_token;
      currentUser = data.user;
      localStorage.setItem("suara_token", authToken);
      localStorage.setItem("suara_user", JSON.stringify(currentUser));

      closeAuth();
      e.target.reset();
      renderAuthUI();
      switchTab("reports");
      await loadAllData();
      $("workspace")?.scrollIntoView({ behavior: "smooth" });
      showToast(`Login berhasil! Selamat datang, ${currentUser.full_name}.`, "success");
    } catch (err) {
      showAuthAlert(err.message, "error");
    } finally {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Masuk";
      }
    }
  });

  // ============ LOAD DATA ============
  async function loadPublicSummary() {
    try {
      const summary = await apiFetch("/api/v1/dashboard/summary");
      $("kpi-buildings").textContent = summary.total_buildings;
      $("kpi-facilities").textContent = summary.total_facilities;
      $("kpi-open").textContent = summary.open_reports;
      $("kpi-damaged").textContent = summary.damaged_facilities;
    } catch (err) {
      showToast(`Gagal memuat ringkasan: ${err.message}`, "error");
    }
  }

  async function loadAllData() {
    await loadPublicSummary();
    if (!currentUser || !authToken) return;
    try {
      const [buildings, facilities, reports] = await Promise.all([
        apiFetch("/api/v1/buildings"),
        apiFetch("/api/v1/facilities"),
        apiFetch("/api/v1/reports"),
      ]);
      buildingsCache = buildings;
      facilitiesCache = facilities;
      populateSelects();
      renderFacilitiesTable(facilities);
      renderReportsTable(reports);
      if (currentUser.role === "admin") {
        await loadAuditLogs();
      }
    } catch (err) {
      showToast(`Gagal memuat data ruang kerja: ${err.message}`, "error");
    }
  }

  function populateSelects() {
    const bSelect = $("fac-building");
    if (bSelect) {
      bSelect.innerHTML = buildingsCache.length
        ? buildingsCache.map((b) => `<option value="${b.id}">${b.code} — ${b.name}</option>`).join("")
        : '<option value="">Belum ada data gedung</option>';
    }
    const fSelect = $("rep-facility");
    if (fSelect) {
      fSelect.innerHTML = facilitiesCache.length
        ? facilitiesCache.map((f) => `<option value="${f.id}">${f.code} — ${f.name} (${f.room_number})</option>`).join("")
        : '<option value="">Belum ada data fasilitas</option>';
    }
  }

  function renderFacilitiesTable(rows) {
    const tbody = $("facilities-tbody");
    if (!tbody) return;
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">Belum ada fasilitas terdaftar.</td></tr>';
      return;
    }
    tbody.innerHTML = rows
      .map(
        (f) => `
      <tr>
        <td><code>${f.code}</code></td>
        <td><strong>${f.name}</strong></td>
        <td>${f.building_name || "-"}</td>
        <td>${f.category}</td>
        <td>${f.room_number}</td>
        <td><span class="pill pill-${f.condition_status}">${f.condition_status.replace(/_/g, " ")}</span></td>
        <td>
          <button type="button" class="btn btn-sm btn-danger" data-del-fac="${f.id}">Hapus</button>
        </td>
      </tr>`
      )
      .join("");

    tbody.querySelectorAll("[data-del-fac]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Hapus fasilitas ini beserta laporan terkait?")) return;
        try {
          await apiFetch(`/api/v1/facilities/${btn.dataset.delFac}`, { method: "DELETE" });
          showToast("Fasilitas berhasil dihapus dari database.", "success");
          await loadAllData();
        } catch (err) {
          showToast(`Gagal menghapus fasilitas: ${err.message}`, "error");
        }
      });
    });
  }

  function renderReportsTable(rows) {
    const tbody = $("reports-tbody");
    if (!tbody) return;
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">Belum ada laporan untuk ditampilkan.</td></tr>';
      return;
    }
    const isAdmin = currentUser?.role === "admin";
    const isStaff = isAdmin || currentUser?.role === "teknisi";

    tbody.innerHTML = rows
      .map((r) => {
        const ev = r.latest_evaluation;
        const aiText = ev
          ? `<span class="badge ${ev.is_fallback ? "badge-gold" : "badge-green"}">Grade ${ev.grade} (${ev.similarity_score.toFixed(2)})${ev.is_fallback ? " • Fallback" : ""}</span><br><small style="color:#5a6b62;">${ev.priority_label}</small>`
          : '<span class="muted-sm">Belum dievaluasi</span>';

        const imgUrl = r.evidence_image
          ? (r.evidence_image.startsWith("http") ? r.evidence_image : `${API_URL}${r.evidence_image}`)
          : null;
        const evidenceCell = imgUrl
          ? `<button type="button" class="btn btn-sm btn-outline" data-view-img="${imgUrl}" data-view-title="Bukti ${r.ticket_code}" style="padding:4px;">
               <img src="${imgUrl}" alt="Bukti" style="width:46px; height:36px; object-fit:cover; border-radius:6px; display:block;" />
             </button>`
          : '<span class="muted-sm" style="color:#8a9891;">Tidak ada</span>';

        let actions = `<div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm btn-outline" data-edit-rep="${r.id}">Edit</button>
          <button type="button" class="btn btn-sm btn-danger" data-del-rep="${r.id}">Hapus</button>
        </div>`;
        if (isStaff) {
          actions = `<div style="display:flex; flex-direction:column; gap:6px; min-width:190px;">
            <div style="display:flex; gap:6px; align-items:center;">
              <select data-select-status="${r.id}" style="padding:5px 8px; font-size:0.78rem; flex:1;">
                <option value="baru" ${r.status === "baru" ? "selected" : ""}>Baru</option>
                <option value="diverifikasi" ${r.status === "diverifikasi" ? "selected" : ""}>Diverifikasi</option>
                <option value="diproses" ${r.status === "diproses" ? "selected" : ""}>Diproses</option>
                <option value="selesai" ${r.status === "selesai" ? "selected" : ""}>Selesai</option>
                <option value="ditolak" ${r.status === "ditolak" ? "selected" : ""}>Ditolak</option>
              </select>
              <button type="button" class="btn btn-sm btn-green" data-save-status="${r.id}">Simpan</button>
            </div>
            <div style="display:flex; gap:5px; flex-wrap:wrap;">
              <button type="button" class="btn btn-sm btn-outline" data-eval-rep="${r.id}" data-mode="none">Evaluasi AI</button>
              <button type="button" class="btn btn-sm btn-gold" data-eval-rep="${r.id}" data-mode="always_fail">Uji Fallback</button>
              ${isAdmin ? `<button type="button" class="btn btn-sm btn-danger" data-del-rep="${r.id}">Hapus</button>` : ""}
            </div>
          </div>`;
        }

        return `
      <tr>
        <td><code>${r.ticket_code}</code><br><small>${r.reporter_name}</small></td>
        <td><strong>${r.title}</strong><br><small style="color:#5a6b62;">${r.facility_name || "-"} &bull; ${r.building_name || ""}</small><br><small style="color:#6d7d74;">${r.description.slice(0, 90)}${r.description.length > 90 ? "..." : ""}</small></td>
        <td>${evidenceCell}</td>
        <td><span class="pill pill-${r.severity}">${r.severity}</span></td>
        <td><span class="pill pill-${r.status}">${r.status}</span></td>
        <td>${aiText}</td>
        <td>${actions}</td>
      </tr>`;
      })
      .join("");

    tbody.querySelectorAll("[data-view-img]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openImagePreview(btn.dataset.viewImg, btn.dataset.viewTitle);
      });
    });

    tbody.querySelectorAll("[data-save-status]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.saveStatus;
        const select = tbody.querySelector(`[data-select-status="${id}"]`);
        const nextStatus = select ? select.value : "";
        if (!nextStatus) return;
        try {
          await apiFetch(`/api/v1/reports/${id}`, {
            method: "PATCH",
            body: JSON.stringify({ status: nextStatus }),
          });
          showToast(`Status laporan berhasil diubah menjadi '${nextStatus}'.`, "success");
          sendWsChat(`Status tiket #${id} diperbarui menjadi '${nextStatus}'.`);
          await loadAllData();
        } catch (err) {
          showToast(`Gagal mengubah status: ${err.message}`, "error");
        }
      });
    });

    tbody.querySelectorAll("[data-eval-rep]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const ev = await apiFetch(`/api/v1/reports/${btn.dataset.evalRep}/evaluate`, {
            method: "POST",
            body: JSON.stringify({
              simulate_failure_mode: btn.dataset.mode,
              provider: $("ai-provider-select")?.value || "mock",
            }),
          });
          showToast(
            `Evaluasi selesai: Grade ${ev.grade}, Skor ${ev.similarity_score}, Provider ${ev.provider}${ev.is_fallback ? " (FALLBACK AKTIF)" : ""}.`,
            ev.is_fallback ? "info" : "success"
          );
          await loadAllData();
        } catch (err) {
          showToast(`Gagal menjalankan evaluasi AI: ${err.message}`, "error");
        }
      });
    });

    tbody.querySelectorAll("[data-edit-rep]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const rep = rows.find((item) => String(item.id) === btn.dataset.editRep);
        if (!rep) return;
        $("edit-rep-id").value = rep.id;
        $("edit-rep-title").value = rep.title;
        $("edit-rep-severity").value = rep.severity;
        $("edit-rep-desc").value = rep.description;
        const alertEl = $("edit-rep-alert");
        if (alertEl) alertEl.style.display = "none";
        $("edit-report-modal")?.classList.add("open");
      });
    });

    tbody.querySelectorAll("[data-del-rep]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Hapus laporan ini secara permanen?")) return;
        try {
          await apiFetch(`/api/v1/reports/${btn.dataset.delRep}`, { method: "DELETE" });
          showToast("Laporan berhasil dihapus.", "success");
          await loadAllData();
        } catch (err) {
          showToast(`Gagal menghapus laporan: ${err.message}`, "error");
        }
      });
    });
  }

  // ============ EDIT REPORT MODAL (MAHASISWA) ============
  const editRepModal = $("edit-report-modal");
  function closeEditRepModal() { editRepModal?.classList.remove("open"); }
  $("btn-close-edit-rep")?.addEventListener("click", closeEditRepModal);
  $("btn-cancel-edit-rep")?.addEventListener("click", closeEditRepModal);
  editRepModal?.addEventListener("click", (e) => {
    if (e.target === editRepModal) closeEditRepModal();
  });

  $("edit-report-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = $("edit-rep-id").value;
    const title = ($("edit-rep-title")?.value || "").trim();
    const severity = $("edit-rep-severity")?.value || "sedang";
    const description = ($("edit-rep-desc")?.value || "").trim();
    const alertEl = $("edit-rep-alert");

    const showEditErr = (msg) => {
      if (alertEl) {
        alertEl.className = "alert alert-error";
        alertEl.textContent = msg;
        alertEl.style.display = "block";
      } else {
        showToast(msg, "error");
      }
    };

    if (title.length < 5) return showEditErr("Judul laporan minimal 5 karakter.");
    if (description.length < 15) return showEditErr("Deskripsi kerusakan minimal 15 karakter.");

    const saveBtn = $("btn-save-edit-rep");
    if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = "Menyimpan..."; }
    try {
      await apiFetch(`/api/v1/reports/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title, severity, description }),
      });
      closeEditRepModal();
      showToast("Laporan berhasil diperbarui.", "success");
      await loadAllData();
    } catch (err) {
      showEditErr(err.message);
    } finally {
      if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = "Simpan Perubahan"; }
    }
  });

  // ============ CREATE REPORT (PENGGUNA) ============
  $("report-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = ($("rep-title")?.value || "").trim();
    const desc = ($("rep-desc")?.value || "").trim();
    const name = ($("rep-name")?.value || "").trim();
    const nim = ($("rep-nim")?.value || "").trim();
    const facilityId = Number($("rep-facility")?.value);

    if (!facilityId) return showToast("Pilih fasilitas terlebih dahulu.", "error");
    if (title.length < 5) return showToast("Judul laporan minimal 5 karakter.", "error");
    if (name.length < 3) return showToast("Nama pelapor minimal 3 karakter.", "error");
    if (!/^[0-9]{8,20}$/.test(nim)) return showToast("NIM/NIP harus berupa angka 8–20 digit.", "error");
    if (desc.length < 15) return showToast("Deskripsi kerusakan minimal 15 karakter.", "error");

    try {
      const created = await apiFetch("/api/v1/reports", {
        method: "POST",
        body: JSON.stringify({
          title,
          description: desc,
          severity: $("rep-severity").value,
          facility_id: facilityId,
          reporter_name: name,
          reporter_nim: nim,
          evidence_image_data: pendingEvidenceDataUrl,
        }),
      });
      e.target.reset();
      pendingEvidenceDataUrl = null;
      if ($("rep-image-preview-wrap")) $("rep-image-preview-wrap").style.display = "none";
      if (currentUser) {
        $("rep-name").value = currentUser.full_name;
        $("rep-nim").value = currentUser.nim_nip;
      }
      showToast(`Laporan berhasil dikirim! Kode Tiket: ${created.ticket_code}`, "success");
      sendWsChat(`Laporan baru masuk: ${created.ticket_code} — ${created.title}`);
      await loadAllData();
    } catch (err) {
      showToast(`Gagal mengirim laporan: ${err.message}`, "error");
    }
  });

  // ============ CREATE FACILITY (ADMIN) ============
  $("facility-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = ($("fac-code")?.value || "").trim().toUpperCase();
    const name = ($("fac-name")?.value || "").trim();
    const room = ($("fac-room")?.value || "").trim();
    const buildingId = Number($("fac-building")?.value);

    if (code.length < 3) return showToast("Kode fasilitas minimal 3 karakter.", "error");
    if (name.length < 3) return showToast("Nama fasilitas minimal 3 karakter.", "error");
    if (room.length < 2) return showToast("Nomor ruang minimal 2 karakter.", "error");
    if (!buildingId) return showToast("Pilih gedung terlebih dahulu.", "error");

    try {
      await apiFetch("/api/v1/facilities", {
        method: "POST",
        body: JSON.stringify({
          code,
          name,
          category: $("fac-category").value,
          room_number: room,
          condition_status: $("fac-condition").value,
          building_id: buildingId,
        }),
      });
      e.target.reset();
      showToast("Fasilitas baru berhasil ditambahkan ke database MySQL.", "success");
      await loadAllData();
    } catch (err) {
      showToast(`Gagal menambah fasilitas: ${err.message}`, "error");
    }
  });

  // ============ AUDIT LOG (ADMIN) ============
  async function loadAuditLogs() {
    if (currentUser?.role !== "admin") return;
    try {
      const audit = await apiFetch("/api/v1/audit-logs");
      $("audit-total").textContent = audit.total_requests;
      $("audit-ips").textContent = audit.unique_ip_count;
      $("audit-200").textContent = audit.frequency_by_status["200"] || 0;
      $("audit-404").textContent = (audit.frequency_by_status["404"] || 0) + (audit.frequency_by_status["422"] || 0);

      const tbody = $("audit-tbody");
      tbody.innerHTML = (audit.recent_db_logs || [])
        .map(
          (l) => `
        <tr>
          <td><code>${l.correlation_id || "-"}</code></td>
          <td>${l.ip_address}</td>
          <td><strong>${l.method}</strong> <code>${l.endpoint}</code></td>
          <td><span class="badge ${l.status_code < 400 ? "badge-green" : "badge-gold"}">${l.status_code}</span></td>
          <td>${l.action_note || "-"}</td>
        </tr>`
        )
        .join("");
    } catch (err) {
      showToast(`Gagal memuat audit log: ${err.message}`, "error");
    }
  }

  $("btn-refresh-audit")?.addEventListener("click", async () => {
    await loadAuditLogs();
    showToast("Audit log diperbarui.", "success");
  });

  // ============ WEBSOCKET ============
  function appendWsLine(timeLabel, text, isPush = false) {
    const feed = $("ws-feed");
    if (!feed) return;
    const div = document.createElement("div");
    div.className = "ws-line" + (isPush ? " ws-push" : "");
    div.innerHTML = `<span class="ws-time">[${timeLabel}]</span> ${text}`;
    feed.appendChild(div);
    feed.scrollTop = feed.scrollHeight;
  }

  function connectWebSocket() {
    const badge = $("ws-status-badge");
    const onlineEl = $("ws-online-count");
    try {
      ws = new WebSocket(`${WS_URL}?ticket=demo-client`);
    } catch {
      if (badge) badge.textContent = "Terputus";
      return;
    }

    ws.onopen = () => {
      wsReconnectDelay = 1000;
      if (badge) {
        badge.textContent = "Terhubung (Live)";
        badge.className = "badge badge-green";
      }
    };

    ws.onmessage = (evt) => {
      try {
        const env = JSON.parse(evt.data);
        const t = env.time_label || new Date().toTimeString().slice(0, 8);
        if (env.event === "presence.update" || env.event === "connection.welcome") {
          if (onlineEl && env.data.online_users !== undefined) onlineEl.textContent = env.data.online_users;
          if ($("hero-online-count") && env.data.online_users !== undefined) $("hero-online-count").textContent = env.data.online_users;
          if (env.data.message) appendWsLine(t, env.data.message);
        } else if (env.event === "telemetry.push") {
          const d = env.data;
          appendWsLine(t, `[AUTO-PUSH #${d.tick}] ${d.building} — ${d.facility}: ${d.status} (Online: ${d.online_users}, Latency: ${d.avg_response_ms}ms)`, true);
          if ($("ws-last-push")) $("ws-last-push").textContent = `${d.building}: ${d.status}`;
        } else if (env.event === "chat.message") {
          appendWsLine(t, `<strong>${env.data.user}:</strong> ${env.data.text}`);
        }
      } catch {
        appendWsLine(new Date().toTimeString().slice(0, 8), evt.data);
      }
    };

    ws.onclose = () => {
      if (badge) {
        badge.textContent = "Offline (Reconnecting...)";
        badge.className = "badge badge-gold";
      }
      setTimeout(connectWebSocket, wsReconnectDelay);
      wsReconnectDelay = Math.min(wsReconnectDelay * 2, 10000);
    };
  }

  function sendWsChat(text) {
    if (ws && ws.readyState === WebSocket.OPEN && text.trim()) {
      ws.send(JSON.stringify({ event: "chat.message", data: { text: text.trim() } }));
      return true;
    }
    return false;
  }

  $("ws-send-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("ws-message-input");
    const msg = (input?.value || "").trim();
    if (!msg) {
      showToast("Pesan monitor real-time tidak boleh kosong.", "error");
      return;
    }
    if (!sendWsChat(msg)) {
      showToast("Koneksi WebSocket sedang terputus. Tunggu hingga terhubung kembali.", "error");
      return;
    }
    input.value = "";
  });

  // Init
  renderAuthUI();
  loadAllData();
  connectWebSocket();
})();
