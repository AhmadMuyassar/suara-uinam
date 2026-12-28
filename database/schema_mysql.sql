-- ============================================================
-- SUARA UINAM - Sistem Pemantauan dan Pelaporan Fasilitas Kampus
-- Skema Database MySQL 8.0+ (6 Tabel Relasional Ternormalisasi)
-- Siap di-import via phpMyAdmin / Laragon / MySQL Workbench / CLI
-- ============================================================

CREATE DATABASE IF NOT EXISTS suara_uinam
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE suara_uinam;

-- 1. Tabel users
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nim_nip VARCHAR(20) NOT NULL UNIQUE,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(120) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'mahasiswa',
  faculty VARCHAR(100) NOT NULL DEFAULT 'Sains dan Teknologi',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_users_role (role)
) ENGINE=InnoDB;

-- 2. Tabel buildings (Gedung Kampus UIN Alauddin Makassar)
CREATE TABLE IF NOT EXISTS buildings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(20) NOT NULL UNIQUE,
  name VARCHAR(120) NOT NULL,
  faculty_zone VARCHAR(100) NOT NULL,
  floors INT NOT NULL DEFAULT 1,
  description TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3. Tabel facilities (Inventaris Fasilitas)
CREATE TABLE IF NOT EXISTS facilities (
  id INT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(30) NOT NULL UNIQUE,
  name VARCHAR(140) NOT NULL,
  category VARCHAR(50) NOT NULL,
  room_number VARCHAR(40) NOT NULL,
  condition_status VARCHAR(30) NOT NULL DEFAULT 'baik',
  building_id INT NOT NULL,
  last_checked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_facilities_building
    FOREIGN KEY (building_id) REFERENCES buildings(id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  INDEX idx_facilities_condition (condition_status),
  INDEX idx_facilities_category (category)
) ENGINE=InnoDB;

-- 4. Tabel reports (Laporan Kerusakan / Keluhan Fasilitas)
CREATE TABLE IF NOT EXISTS reports (
  id INT AUTO_INCREMENT PRIMARY KEY,
  ticket_code VARCHAR(40) NOT NULL UNIQUE,
  title VARCHAR(160) NOT NULL,
  description TEXT NOT NULL,
  severity VARCHAR(20) NOT NULL DEFAULT 'sedang',
  status VARCHAR(25) NOT NULL DEFAULT 'baru',
  technician_notes TEXT NULL,
  facility_id INT NOT NULL,
  reporter_id INT NULL,
  reporter_name VARCHAR(120) NOT NULL,
  reporter_nim VARCHAR(20) NOT NULL,
  evidence_image VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_reports_facility
    FOREIGN KEY (facility_id) REFERENCES facilities(id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_reports_reporter
    FOREIGN KEY (reporter_id) REFERENCES users(id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  INDEX idx_reports_status (status),
  INDEX idx_reports_severity (severity)
) ENGINE=InnoDB;

-- 5. Tabel ai_evaluations (Hasil AI Evaluator & Resilience)
CREATE TABLE IF NOT EXISTS ai_evaluations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  report_id INT NOT NULL,
  provider VARCHAR(60) NOT NULL,
  grade VARCHAR(2) NOT NULL,
  similarity_score FLOAT NOT NULL,
  priority_label VARCHAR(30) NOT NULL,
  notes TEXT NOT NULL,
  is_fallback TINYINT(1) NOT NULL DEFAULT 0,
  attempts INT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_ai_eval_report
    FOREIGN KEY (report_id) REFERENCES reports(id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 6. Tabel audit_logs (Penyimpanan Permanen Audit Log)
CREATE TABLE IF NOT EXISTS audit_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  correlation_id VARCHAR(64) NULL,
  ip_address VARCHAR(64) NOT NULL,
  endpoint VARCHAR(200) NOT NULL,
  method VARCHAR(10) NOT NULL DEFAULT 'GET',
  status_code INT NOT NULL,
  action_note VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_status (status_code),
  INDEX idx_audit_ip (ip_address)
) ENGINE=InnoDB;

-- Seed Data Master Gedung Kampus II Samata UINAM
INSERT IGNORE INTO buildings (code, name, faculty_zone, floors, description) VALUES
('GD-FST', 'Gedung Fakultas Sains dan Teknologi', 'Zona Barat Kampus II', 4, 'Pusat perkuliahan dan laboratorium Program Studi Sistem Informasi, TI, dan Sains.'),
('GD-PERPUS', 'Gedung Perpustakaan Pusat', 'Zona Tengah Kampus II', 4, 'Perpustakaan utama, ruang baca digital, dan ruang diskusi mahasiswa.'),
('GD-AUD', 'Auditorium Alauddin', 'Zona Timur Kampus II', 2, 'Gedung kegiatan akademik, seminar nasional, dan wisuda universitas.'),
('GD-REK', 'Gedung Rektorat & Pusat Informasi', 'Zona Utara Kampus II', 4, 'Layanan akademik pusat, kemahasiswaan, dan administrasi universitas.');

-- Seed Data Fasilitas
INSERT IGNORE INTO facilities (code, name, category, room_number, condition_status, building_id) VALUES
('FST-AC-301', 'AC Split Ruang Kuliah 301', 'AC', 'R.301', 'rusak_ringan', 1),
('FST-PRJ-204', 'Proyektor LCD Ruang 204', 'Proyektor', 'R.204', 'baik', 1),
('FST-LAB-SI2', 'Lab Komputer Sistem Informasi 2', 'Lab', 'Lab.SI-2', 'perlu_perawatan', 1),
('FST-WIFI-LT3', 'Access Point WiFi Lantai 3', 'Jaringan', 'Koridor Lt.3', 'rusak_berat', 1),
('PRP-AC-LT2', 'AC Sentral Ruang Baca Lt.2', 'AC', 'Baca Lt.2', 'baik', 2),
('PRP-SAN-LT1', 'Toilet Pria Lantai 1', 'Sanitasi', 'WC-P1', 'rusak_ringan', 2),
('AUD-LST-01', 'Panel Listrik Panggung Utama', 'Listrik', 'Panggung', 'baik', 3),
('REK-WIFI-01', 'Access Point Lobby Utama', 'Jaringan', 'Lobby', 'baik', 4);
