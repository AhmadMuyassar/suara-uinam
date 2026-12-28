/**
 * SUARA UINAM - Frontend Application Logic
 * Terintegrasi dengan REST API FastAPI & WebSocket Server Node.js
 */

(function () {
  const cfg = window.SUARA_CONFIG || {};
  const API_URL = (cfg.API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  const WS_URL = cfg.WS_URL || "ws://localhost:3001";

  let authToken = localStorage.getItem("suara_token") || null;
  let currentUser = JSON.parse(localStorage.getItem("suara_user") || "null");
  let ws = null;
  let wsReconnectDelay = 1000;
  let buildingsCache = [];
  let facilitiesCache = [];

  const $ = (id) => document.getElementById(id);

  function showToast(message, type = "info") {
    const el = $("global-alert");
    if (!el) return;
    el.className = `alert alert-${type}`;
    el.textContent = message;
    el.style.display = "block";
    clearTimeout(el._timer);
    el._timer = setTimeout(() => { el.style.display = "none"; }, 5500);
  }

  async function apiFetch(endpoint, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
    const res = await fetch(`${API_URL}${endpoint}`, Object.assign({}, options, { headers }));
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data.message || data.detail || `Error HTTP ${res.status}`;
      throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
    return data;
  }

  // ============ TABS ============
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = $(`tab-${target}`);
      if (panel) panel.classList.add("active");
      if (target === "audit") loadAuditLogs();
    });
  });

  // ============ AUTH ============
  function renderAuthUI() {
    const btnOpen = $("btn-open-auth");
    const userBadge = $("user-badge");
    const btnLogout = $("btn-logout");
    if (currentUser && authToken) {
      if (btnOpen) btnOpen.style.display = "none";
      if (userBadge) {
        userBadge.style.display = "inline-flex";
        userBadge.textContent = `${currentUser.full_name} (${currentUser.role})`;
      }
      if (btnLogout) btnLogout.style.display = "inline-flex";
    } else {
      if (btnOpen) btnOpen.style.display = "inline-flex";
      if (userBadge) userBadge.style.display = "none";
      if (btnLogout) btnLogout.style.display = "none";
    }
  }

  const authModal = $("auth-modal");
  $("btn-open-auth")?.addEventListener("click", () => authModal.classList.add("open"));
  $("btn-close-auth")?.addEventListener("click", () => authModal.classList.remove("open"));
  $("btn-logout")?.addEventListener("click", () => {
    authToken = null;
    currentUser = null;
    localStorage.removeItem("suara_token");
    localStorage.removeItem("suara_user");
    renderAuthUI();
    showToast("Anda telah logout.", "info");
  });

  $("login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiFetch("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: $("login-email").value.trim(),
          password: $("login-password").value,
        }),
      });
      authToken = data.access_token;
      currentUser = data.user;
      localStorage.setItem("suara_token", authToken);
      localStorage.setItem("suara_user", JSON.stringify(currentUser));
      authModal.classList.remove("open");
      renderAuthUI();
      showToast(`Selamat datang, ${currentUser.full_name}!`, "success");
    } catch (err) {
      showToast(`Login gagal: ${err.message}`, "error");
    }
  });

  // ============ LOAD DATA ============
  async function loadAllData() {
    try {
      const [summary, buildings, facilities, reports] = await Promise.all([
        apiFetch("/api/v1/dashboard/summary"),
        apiFetch("/api/v1/buildings"),
        apiFetch("/api/v1/facilities"),
        apiFetch("/api/v1/reports"),
      ]);
      buildingsCache = buildings;
      facilitiesCache = facilities;

      $("kpi-buildings").textContent = summary.total_buildings;
      $("kpi-facilities").textContent = summary.total_facilities;
      $("kpi-open").textContent = summary.open_reports;
      $("kpi-damaged").textContent = summary.damaged_facilities;

      populateSelects();
      renderFacilitiesTable(facilities);
      renderReportsTable(reports);
    } catch (err) {
      showToast(`Backend API belum terhubung (${API_URL}): ${err.message}`, "error");
    }
  }

  function populateSelects() {
    const bSelect = $("fac-building");
    if (bSelect) {
      bSelect.innerHTML = buildingsCache
        .map((b) => `<option value="${b.id}">${b.code} — ${b.name}</option>`)
        .join("");
    }
    const fSelect = $("rep-facility");
    if (fSelect) {
      fSelect.innerHTML = facilitiesCache
        .map((f) => `<option value="${f.id}">${f.code} — ${f.name} (${f.room_number})</option>`)
        .join("");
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
          <button class="btn btn-sm btn-danger" data-del-fac="${f.id}">Hapus</button>
        </td>
      </tr>`
      )
      .join("");

    tbody.querySelectorAll("[data-del-fac]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Hapus fasilitas ini beserta laporan terkait?")) return;
        try {
          await apiFetch(`/api/v1/facilities/${btn.dataset.delFac}`, { method: "DELETE" });
          showToast("Fasilitas berhasil dihapus.", "success");
          loadAllData();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  function renderReportsTable(rows) {
    const tbody = $("reports-tbody");
    if (!tbody) return;
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">Belum ada laporan kerusakan.</td></tr>';
      return;
    }
    tbody.innerHTML = rows
      .map((r) => {
        const ev = r.latest_evaluation;
        const aiText = ev
          ? `<span class="badge ${ev.is_fallback ? "badge-gold" : "badge-green"}">Grade ${ev.grade} (${ev.similarity_score.toFixed(2)})${ev.is_fallback ? " • Fallback" : ""}</span><br><small style="color:#5a6b62;">${ev.priority_label}</small>`
          : '<span class="muted-sm">Belum dievaluasi</span>';
        return `
      <tr>
        <td><code>${r.ticket_code}</code><br><small>${r.reporter_name}</small></td>
        <td><strong>${r.title}</strong><br><small style="color:#5a6b62;">${r.facility_name || "-"} &bull; ${r.building_name || ""}</small></td>
        <td><span class="pill pill-${r.severity}">${r.severity}</span></td>
        <td><span class="pill pill-${r.status}">${r.status}</span></td>
        <td>${aiText}</td>
        <td>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            ${r.status === "baru" ? `<button class="btn btn-sm btn-green" data-status-rep="${r.id}" data-next="diproses">Proses</button>` : ""}
            ${r.status === "diverifikasi" || r.status === "diproses" ? `<button class="btn btn-sm btn-green" data-status-rep="${r.id}" data-next="selesai">Selesai</button>` : ""}
            <button class="btn btn-sm btn-outline" data-eval-rep="${r.id}" data-mode="none">Evaluasi AI</button>
            <button class="btn btn-sm btn-gold" data-eval-rep="${r.id}" data-mode="always_fail">Uji Fallback</button>
          </div>
        </td>
      </tr>`;
      })
      .join("");

    tbody.querySelectorAll("[data-status-rep]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/v1/reports/${btn.dataset.statusRep}`, {
            method: "PATCH",
            body: JSON.stringify({ status: btn.dataset.next }),
          });
          showToast(`Status laporan diperbarui menjadi '${btn.dataset.next}'.`, "success");
          sendWsChat(`Status tiket #${btn.dataset.statusRep} diperbarui ke '${btn.dataset.next}'.`);
          loadAllData();
        } catch (err) {
          showToast(err.message, "error");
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
            `Evaluasi selesai: Grade ${ev.grade}, Skor ${ev.similarity_score}, Provider ${ev.provider}${ev.is_fallback ? " (FALLBACK AKTIF)" : ""}`,
            ev.is_fallback ? "info" : "success"
          );
          loadAllData();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  // ============ CREATE REPORT ============
  $("report-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const created = await apiFetch("/api/v1/reports", {
        method: "POST",
        body: JSON.stringify({
          title: $("rep-title").value.trim(),
          description: $("rep-desc").value.trim(),
          severity: $("rep-severity").value,
          facility_id: Number($("rep-facility").value),
          reporter_name: $("rep-name").value.trim(),
          reporter_nim: $("rep-nim").value.trim(),
        }),
      });
      e.target.reset();
      showToast(`Laporan berhasil dikirim dengan tiket ${created.ticket_code}!`, "success");
      sendWsChat(`Laporan baru masuk: ${created.ticket_code} — ${created.title}`);
      loadAllData();
    } catch (err) {
      showToast(`Validasi/Gagal kirim laporan: ${err.message}`, "error");
    }
  });

  // ============ CREATE FACILITY ============
  $("facility-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/facilities", {
        method: "POST",
        body: JSON.stringify({
          code: $("fac-code").value.trim().toUpperCase(),
          name: $("fac-name").value.trim(),
          category: $("fac-category").value,
          room_number: $("fac-room").value.trim(),
          condition_status: $("fac-condition").value,
          building_id: Number($("fac-building").value),
        }),
      });
      e.target.reset();
      showToast("Fasilitas baru berhasil ditambahkan ke database MySQL.", "success");
      loadAllData();
    } catch (err) {
      showToast(`Gagal menambah fasilitas: ${err.message}`, "error");
    }
  });

  // ============ AUDIT LOG ============
  async function loadAuditLogs() {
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

  $("btn-refresh-audit")?.addEventListener("click", loadAuditLogs);

  // ============ WEBSOCKET (Materi 9) ============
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
          if (onlineEl && env.data.online_users !== undefined) {
            onlineEl.textContent = env.data.online_users;
          }
          if ($("hero-online-count") && env.data.online_users !== undefined) {
            $("hero-online-count").textContent = env.data.online_users;
          }
          if (env.data.message) appendWsLine(t, env.data.message);
        } else if (env.event === "telemetry.push") {
          const d = env.data;
          appendWsLine(
            t,
            `[AUTO-PUSH #${d.tick}] ${d.building} — ${d.facility}: ${d.status} (Online: ${d.online_users}, Latency: ${d.avg_response_ms}ms)`,
            true
          );
          if ($("ws-last-push")) {
            $("ws-last-push").textContent = `${d.building}: ${d.status}`;
          }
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
    }
  }

  $("ws-send-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("ws-message-input");
    sendWsChat(input.value);
    input.value = "";
  });

  // Init
  renderAuthUI();
  loadAllData();
  connectWebSocket();
})();
