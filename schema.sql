-- Use this if you prefer raw SQL initialization (MySQL flavor). For SQLite, app creates tables automatically.

CREATE TABLE IF NOT EXISTS admin (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(80) UNIQUE NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS donors (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  age INT NOT NULL,
  weight FLOAT NOT NULL,
  blood_group VARCHAR(4) NOT NULL,
  phone VARCHAR(20) NOT NULL,
  address TEXT,
  last_donation_date DATE
);

CREATE TABLE IF NOT EXISTS donations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  donor_id INT NOT NULL,
  units INT NOT NULL DEFAULT 1,
  donated_at DATETIME NOT NULL,
  FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS blood_stock (
  id INT AUTO_INCREMENT PRIMARY KEY,
  blood_group VARCHAR(4) UNIQUE NOT NULL,
  units INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS emergency_requests (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(160),
  phone VARCHAR(20) NOT NULL,
  blood_group VARCHAR(4) NOT NULL,
  units INT NOT NULL DEFAULT 1,
  status VARCHAR(20) NOT NULL DEFAULT 'pending',
  request_date DATETIME NOT NULL
);

-- Seed blood_stock for all groups
INSERT INTO blood_stock (blood_group, units) VALUES
('A+',0),('A-',0),('B+',0),('B-',0),('O+',0),('O-',0),('AB+',0),('AB-',0)
ON DUPLICATE KEY UPDATE units=units;