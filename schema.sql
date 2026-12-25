-- Skema basis data NefroScreen (MySQL 8 / MariaDB 10.5+). Dibuat dari app/models.py.
-- Aplikasi juga membuat tabel otomatis saat pertama start (create_all); berkas ini untuk pembuatan manual.
CREATE DATABASE IF NOT EXISTS nefroscreen CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE nefroscreen;

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	username VARCHAR(30) NOT NULL, 
	nama VARCHAR(120) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	`role` VARCHAR(10) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	profesi VARCHAR(40) NOT NULL, 
	faskes VARCHAR(150) NOT NULL, 
	str_no VARCHAR(40) NOT NULL, 
	password_hash VARCHAR(100) NOT NULL, 
	alasan_penolakan VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	last_login DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE TABLE audit_log (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	created_at DATETIME NOT NULL, 
	user_id INTEGER, 
	user_name VARCHAR(120) NOT NULL, 
	tipe VARCHAR(20) NOT NULL, 
	pesan VARCHAR(500) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE INDEX ix_audit_log_created_at ON audit_log (created_at);
CREATE INDEX ix_audit_log_tipe ON audit_log (tipe);

CREATE TABLE screenings (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	patient_code VARCHAR(12) NOT NULL, 
	owner_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	inputs JSON NOT NULL, 
	display JSON NOT NULL, 
	summary JSON NOT NULL, 
	probability FLOAT NOT NULL, 
	category VARCHAR(10) NOT NULL, 
	threshold FLOAT NOT NULL, 
	model_version VARCHAR(80) NOT NULL, 
	model_mode VARCHAR(12) NOT NULL, 
	contributions JSON NOT NULL, 
	warnings JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE INDEX ix_screenings_owner_id ON screenings (owner_id);
CREATE INDEX ix_screenings_patient_code ON screenings (patient_code);
CREATE INDEX ix_screenings_created_at ON screenings (created_at);
