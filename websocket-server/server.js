/**
 * SUARA UINAM - WebSocket Real-Time Monitoring Server (Materi 9)
 *
 * Fitur:
 * - Mengirim JSON Message Envelope standar (event, data, timestamp, correlation_id)
 * - Menghitung jumlah klien aktif (online) secara real-time saat connect/disconnect
 * - Heartbeat ping/pong tiap 15 detik untuk mendeteksi koneksi mati (zombie)
 * - Server Push berkala setiap 5 detik (setInterval) tanpa menunggu pesan klien
 * - Mendukung pesan chat/notifikasi laporan dari klien ke seluruh klien lain
 */

const http = require("http");
const crypto = require("crypto");
const { WebSocketServer } = require("ws");

const PORT = Number(process.env.PORT || process.env.WS_PORT || 3001);

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(
      JSON.stringify({
        status: "healthy",
        service: "suara-uinam-websocket",
        online_users: wss.clients.size,
      })
    );
    return;
  }
  res.writeHead(404);
  res.end("Not Found");
});

const wss = new WebSocketServer({ server });

let clientSeq = 0;
const sampleAreas = [
  { building: "Gedung FST", facility: "AC Ruang Kuliah 301", status: "Pemeriksaan teknisi berlangsung" },
  { building: "Perpustakaan Pusat", facility: "Toilet Pria Lt.1", status: "Menunggu penggantian keran" },
  { building: "Auditorium Alauddin", facility: "Panel Listrik Utama", status: "Tegangan stabil (Normal)" },
  { building: "Gedung Rektorat", facility: "Access Point Lobby", status: "Koneksi optimal 99.8%" },
  { building: "Gedung FST", facility: "WiFi Koridor Lt.3", status: "Restart perangkat AP terjadwal" },
];
let tickCount = 0;

function formatTime(date = new Date()) {
  return date.toTimeString().slice(0, 8);
}

function envelope(event, data, correlationId = crypto.randomUUID().slice(0, 12)) {
  return JSON.stringify({
    event,
    data,
    timestamp: new Date().toISOString(),
    time_label: formatTime(),
    correlation_id: correlationId,
  });
}

function broadcast(payload) {
  for (const client of wss.clients) {
    if (client.readyState === 1) {
      client.send(payload);
    }
  }
}

function broadcastOnlineCount(reason) {
  broadcast(
    envelope("presence.update", {
      online_users: wss.clients.size,
      reason,
      message: `Jumlah pengguna online saat ini: ${wss.clients.size}`,
    })
  );
}

wss.on("connection", (ws, req) => {
  clientSeq += 1;
  const userLabel = `Pengguna-${clientSeq}`;
  const url = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);
  const hasTicket = Boolean(url.searchParams.get("ticket"));

  ws.isAlive = true;
  ws.userLabel = userLabel;

  ws.on("pong", () => {
    ws.isAlive = true;
  });

  // Kirim sambutan ke klien baru
  ws.send(
    envelope("connection.welcome", {
      user: userLabel,
      online_users: wss.clients.size,
      ticket_verified: hasTicket,
      message: `[${formatTime()}] Terhubung sebagai ${userLabel} ke SUARA UINAM Real-Time Hub.`,
    })
  );

  // Perbarui seluruh klien bahwa ada pengguna baru masuk
  broadcastOnlineCount(`${userLabel} bergabung`);
  broadcast(
    envelope("chat.message", {
      user: "Sistem",
      text: `${userLabel} bergabung ke pemantauan real-time.`,
    })
  );

  ws.on("message", (raw) => {
    try {
      const parsed = JSON.parse(raw.toString());
      const event = parsed.event || "chat.message";
      if (event === "ping") {
        ws.send(envelope("pong", { user: userLabel }));
        return;
      }
      const text = String(parsed.data?.text || parsed.text || "").trim();
      if (!text) return;
      broadcast(
        envelope("chat.message", {
          user: parsed.data?.user || userLabel,
          text: text.slice(0, 300),
        })
      );
    } catch {
      ws.send(envelope("error", { message: "Format pesan harus berupa JSON envelope yang valid." }));
    }
  });

  ws.on("close", () => {
    broadcastOnlineCount(`${userLabel} terputus`);
    broadcast(
      envelope("chat.message", {
        user: "Sistem",
        text: `${userLabel} keluar dari pemantauan real-time.`,
      })
    );
  });
});

// Server Push Berkala setiap 5 detik (Materi 9)
setInterval(() => {
  if (wss.clients.size === 0) return;
  const item = sampleAreas[tickCount % sampleAreas.length];
  tickCount += 1;
  broadcast(
    envelope("telemetry.push", {
      tick: tickCount,
      online_users: wss.clients.size,
      building: item.building,
      facility: item.facility,
      status: item.status,
      active_alerts: (tickCount % 3) + 1,
      avg_response_ms: 140 + ((tickCount * 17) % 90),
    })
  );
}, 5000);

// Heartbeat Ping/Pong setiap 15 detik untuk mendeteksi zombie connection
setInterval(() => {
  for (const ws of wss.clients) {
    if (ws.isAlive === false) {
      ws.terminate();
      continue;
    }
    ws.isAlive = false;
    ws.ping();
  }
}, 15000);

server.listen(PORT, () => {
  console.log(`[SUARA UINAM WS] Berjalan di ws://localhost:${PORT}`);
});
