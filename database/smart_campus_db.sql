-- ============================================================================
-- STU Smart Campus - MySQL schema and illustrative sample data
-- Database: smart_campus_db
-- Target: MySQL 8.0+ / XAMPP MySQL 8.0+ (phpMyAdmin import)
--
-- SAFETY: This file contains no DROP, TRUNCATE, or destructive ALTER statements.
-- CREATE DATABASE/TABLE IF NOT EXISTS preserves existing objects and rows.
-- It is not an automatic migration for a same-named but different schema:
-- inspect/back up such a database and reconcile schemas before importing.
--
-- SAMPLE DATA: Sample people use reserved @example.org addresses and names that
-- start with "SAMPLE"; sample course/document/announcement titles are prefixed
-- "SAMPLE". These are fictional test fixtures, not STU records. Sample user
-- password_hash values are intentionally unusable placeholders.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS smart_campus_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smart_campus_db;

SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci;
SET time_zone = '+00:00';

-- Roles are seeded below with stable string codes; names can be changed without
-- changing application authorization keys.

CREATE TABLE IF NOT EXISTS departments (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_code VARCHAR(32) NOT NULL,
  name VARCHAR(160) NOT NULL,
  description TEXT NULL,
  head_user_id BIGINT UNSIGNED NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_departments_code (department_code),
  UNIQUE KEY uq_departments_head_user (head_user_id),
  KEY ix_departments_active_name (is_active, name)
) ENGINE=InnoDB;

SET @department_head_column_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'departments' AND COLUMN_NAME = 'head_user_id'
);
SET @department_head_column_sql = IF(
  @department_head_column_exists = 0,
  'ALTER TABLE departments ADD COLUMN head_user_id BIGINT UNSIGNED NULL',
  'SELECT 1'
);
PREPARE department_head_column_stmt FROM @department_head_column_sql;
EXECUTE department_head_column_stmt;
DEALLOCATE PREPARE department_head_column_stmt;

SET @department_head_index_exists = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'departments' AND INDEX_NAME = 'uq_departments_head_user'
);
SET @department_head_index_sql = IF(
  @department_head_index_exists = 0,
  'ALTER TABLE departments ADD UNIQUE KEY uq_departments_head_user (head_user_id)',
  'SELECT 1'
);
PREPARE department_head_index_stmt FROM @department_head_index_sql;
EXECUTE department_head_index_stmt;
DEALLOCATE PREPARE department_head_index_stmt;

CREATE TABLE IF NOT EXISTS roles (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  role_code VARCHAR(48) NOT NULL,
  display_name VARCHAR(100) NOT NULL,
  description VARCHAR(255) NULL,
  is_system_role TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_roles_code (role_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  email VARCHAR(254) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  first_name VARCHAR(100) NOT NULL,
  last_name VARCHAR(100) NOT NULL,
  phone VARCHAR(32) NULL,
  account_status ENUM('pending','active','suspended','disabled') NOT NULL DEFAULT 'pending',
  email_verified_at DATETIME NULL,
  is_sample_data TINYINT(1) NOT NULL DEFAULT 0,
  token_version SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  last_login_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  KEY ix_users_status (account_status),
  KEY ix_users_name (last_name, first_name),
  KEY ix_users_sample (is_sample_data)
) ENGINE=InnoDB;

SET @department_head_fk_exists = (
  SELECT COUNT(*) FROM information_schema.REFERENTIAL_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE() AND CONSTRAINT_NAME = 'fk_departments_head_user'
);
SET @department_head_fk_sql = IF(
  @department_head_fk_exists = 0,
  'ALTER TABLE departments ADD CONSTRAINT fk_departments_head_user FOREIGN KEY (head_user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL',
  'SELECT 1'
);
PREPARE department_head_fk_stmt FROM @department_head_fk_sql;
EXECUTE department_head_fk_stmt;
DEALLOCATE PREPARE department_head_fk_stmt;

CREATE TABLE IF NOT EXISTS user_roles (
  user_id BIGINT UNSIGNED NOT NULL,
  role_id BIGINT UNSIGNED NOT NULL,
  granted_by_user_id BIGINT UNSIGNED NULL,
  granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, role_id),
  KEY ix_user_roles_role_user (role_id, user_id),
  KEY ix_user_roles_granted_by (granted_by_user_id),
  CONSTRAINT fk_user_roles_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_user_roles_role FOREIGN KEY (role_id) REFERENCES roles(id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_user_roles_grantor FOREIGN KEY (granted_by_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS programmes (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_id BIGINT UNSIGNED NOT NULL,
  programme_code VARCHAR(40) NOT NULL,
  name VARCHAR(180) NOT NULL,
  award_level VARCHAR(80) NULL,
  duration_years TINYINT UNSIGNED NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_programmes_code (programme_code),
  KEY ix_programmes_department_active (department_id, is_active),
  CONSTRAINT fk_programmes_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS students (
  user_id BIGINT UNSIGNED NOT NULL,
  student_number VARCHAR(40) NOT NULL,
  programme_id BIGINT UNSIGNED NULL,
  current_level TINYINT UNSIGNED NULL,
  enrollment_status ENUM('applicant','active','deferred','graduated','withdrawn') NOT NULL DEFAULT 'applicant',
  enrollment_year YEAR NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_students_number (student_number),
  KEY ix_students_programme_status (programme_id, enrollment_status),
  CONSTRAINT fk_students_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_students_programme FOREIGN KEY (programme_id) REFERENCES programmes(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS lecturers (
  user_id BIGINT UNSIGNED NOT NULL,
  staff_number VARCHAR(40) NOT NULL,
  department_id BIGINT UNSIGNED NOT NULL,
  job_title VARCHAR(120) NULL,
  employment_status ENUM('active','on_leave','inactive') NOT NULL DEFAULT 'active',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_lecturers_staff_number (staff_number),
  KEY ix_lecturers_department_status (department_id, employment_status),
  CONSTRAINT fk_lecturers_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_lecturers_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS courses (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_id BIGINT UNSIGNED NOT NULL,
  programme_id BIGINT UNSIGNED NULL,
  course_code VARCHAR(40) NOT NULL,
  title VARCHAR(180) NOT NULL,
  description TEXT NULL,
  credit_units DECIMAL(4,1) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_courses_code (course_code),
  KEY ix_courses_department_active (department_id, is_active),
  KEY ix_courses_programme (programme_id),
  CONSTRAINT fk_courses_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_courses_programme FOREIGN KEY (programme_id) REFERENCES programmes(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS documents (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_id BIGINT UNSIGNED NULL,
  course_id BIGINT UNSIGNED NULL,
  uploaded_by_user_id BIGINT UNSIGNED NULL,
  title VARCHAR(255) NOT NULL,
  description TEXT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'general',
  original_filename VARCHAR(255) NOT NULL,
  storage_key VARCHAR(512) NOT NULL,
  mime_type VARCHAR(127) NOT NULL,
  file_size_bytes BIGINT UNSIGNED NOT NULL,
  sha256_checksum CHAR(64) NULL,
  document_status ENUM('pending_review','published','rejected','archived') NOT NULL DEFAULT 'pending_review',
  processing_status VARCHAR(20) NOT NULL DEFAULT 'pending',
  processing_error TEXT NULL,
  access_scope ENUM('public','authenticated','department','course','restricted') NOT NULL DEFAULT 'authenticated',
  version_number INT UNSIGNED NOT NULL DEFAULT 1,
  published_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_documents_storage_key (storage_key),
  KEY ix_documents_status_scope (document_status, access_scope),
  KEY ix_documents_department_status (department_id, document_status),
  KEY ix_documents_course_status (course_id, document_status),
  KEY ix_documents_uploader (uploaded_by_user_id),
  KEY ix_documents_category (category),
  KEY ix_documents_processing_status (processing_status),
  CONSTRAINT fk_documents_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_documents_course FOREIGN KEY (course_id) REFERENCES courses(id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_documents_uploader FOREIGN KEY (uploaded_by_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

SET @document_category_column_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND COLUMN_NAME = 'category'
);
SET @document_category_column_sql = IF(
  @document_category_column_exists = 0,
  'ALTER TABLE documents ADD COLUMN category VARCHAR(80) NOT NULL DEFAULT ''general''',
  'SELECT 1'
);
PREPARE document_category_column_stmt FROM @document_category_column_sql;
EXECUTE document_category_column_stmt;
DEALLOCATE PREPARE document_category_column_stmt;

SET @document_category_index_exists = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND INDEX_NAME = 'ix_documents_category'
);
SET @document_category_index_sql = IF(
  @document_category_index_exists = 0,
  'CREATE INDEX ix_documents_category ON documents (category)',
  'SELECT 1'
);
PREPARE document_category_index_stmt FROM @document_category_index_sql;
EXECUTE document_category_index_stmt;
DEALLOCATE PREPARE document_category_index_stmt;

SET @document_processing_status_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND COLUMN_NAME = 'processing_status'
);
SET @document_processing_status_sql = IF(@document_processing_status_exists = 0,
  'ALTER TABLE documents ADD COLUMN processing_status VARCHAR(20) NOT NULL DEFAULT ''pending''', 'SELECT 1');
PREPARE document_processing_status_stmt FROM @document_processing_status_sql;
EXECUTE document_processing_status_stmt;
DEALLOCATE PREPARE document_processing_status_stmt;

SET @document_processing_error_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND COLUMN_NAME = 'processing_error'
);
SET @document_processing_error_sql = IF(@document_processing_error_exists = 0,
  'ALTER TABLE documents ADD COLUMN processing_error TEXT NULL', 'SELECT 1');
PREPARE document_processing_error_stmt FROM @document_processing_error_sql;
EXECUTE document_processing_error_stmt;
DEALLOCATE PREPARE document_processing_error_stmt;

SET @document_processing_index_exists = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND INDEX_NAME = 'ix_documents_processing_status'
);
SET @document_processing_index_sql = IF(@document_processing_index_exists = 0,
  'CREATE INDEX ix_documents_processing_status ON documents (processing_status)', 'SELECT 1');
PREPARE document_processing_index_stmt FROM @document_processing_index_sql;
EXECUTE document_processing_index_stmt;
DEALLOCATE PREPARE document_processing_index_stmt;

CREATE TABLE IF NOT EXISTS document_chunks (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  document_id BIGINT UNSIGNED NOT NULL,
  chunk_index INT UNSIGNED NOT NULL,
  page_number INT UNSIGNED NULL,
  section_title VARCHAR(255) NULL,
  chunk_text MEDIUMTEXT NOT NULL,
  text_sha256 CHAR(64) NULL,
  embedding_provider VARCHAR(80) NULL,
  embedding_model VARCHAR(120) NULL,
  vector_reference VARCHAR(255) NULL,
  embedding_vector JSON NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_document_chunks_position (document_id, chunk_index),
  KEY ix_document_chunks_vector_ref (vector_reference),
  FULLTEXT KEY ft_document_chunks_text (chunk_text),
  CONSTRAINT fk_document_chunks_document FOREIGN KEY (document_id) REFERENCES documents(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

SET @document_embedding_vector_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'document_chunks' AND COLUMN_NAME = 'embedding_vector'
);
SET @document_embedding_vector_sql = IF(@document_embedding_vector_exists = 0,
  'ALTER TABLE document_chunks ADD COLUMN embedding_vector JSON NULL', 'SELECT 1');
PREPARE document_embedding_vector_stmt FROM @document_embedding_vector_sql;
EXECUTE document_embedding_vector_stmt;
DEALLOCATE PREPARE document_embedding_vector_stmt;

CREATE TABLE IF NOT EXISTS email_verifications (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  token_hash CHAR(64) NOT NULL,
  purpose VARCHAR(30) NOT NULL DEFAULT 'email_verification',
  attempts SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  expires_at DATETIME NOT NULL,
  consumed_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_email_verifications_token_hash (token_hash),
  KEY ix_email_verifications_user_expiry (user_id, expires_at),
  KEY ix_email_verifications_user_purpose (user_id, purpose, created_at),
  CONSTRAINT fk_email_verifications_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS conversations (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(180) NULL,
  conversation_status ENUM('active','archived') NOT NULL DEFAULT 'active',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_conversations_user_updated (user_id, updated_at),
  CONSTRAINT fk_conversations_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS messages (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  sender_user_id BIGINT UNSIGNED NULL,
  sender_type ENUM('user','assistant','system') NOT NULL,
  message_text MEDIUMTEXT NOT NULL,
  model_name VARCHAR(120) NULL,
  token_count INT UNSIGNED NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_messages_conversation_created (conversation_id, created_at),
  KEY ix_messages_sender (sender_user_id),
  CONSTRAINT fk_messages_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_messages_sender FOREIGN KEY (sender_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

-- Normalized join table: an assistant answer can cite multiple source chunks.
CREATE TABLE IF NOT EXISTS message_citations (
  message_id BIGINT UNSIGNED NOT NULL,
  document_chunk_id BIGINT UNSIGNED NOT NULL,
  relevance_score DECIMAL(8,6) NULL,
  PRIMARY KEY (message_id, document_chunk_id),
  KEY ix_message_citations_chunk (document_chunk_id),
  CONSTRAINT fk_message_citations_message FOREIGN KEY (message_id) REFERENCES messages(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_message_citations_chunk FOREIGN KEY (document_chunk_id) REFERENCES document_chunks(id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS announcements (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_id BIGINT UNSIGNED NULL,
  author_user_id BIGINT UNSIGNED NULL,
  title VARCHAR(255) NOT NULL,
  body MEDIUMTEXT NOT NULL,
  audience_scope VARCHAR(40) NOT NULL DEFAULT 'authenticated',
  announcement_type VARCHAR(32) NOT NULL DEFAULT 'general',
  announcement_status ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  publish_at DATETIME NULL,
  expires_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_announcements_status_publish_expiry (announcement_status, publish_at, expires_at),
  KEY ix_announcements_department (department_id, announcement_status),
  KEY ix_announcements_author (author_user_id),
  CONSTRAINT fk_announcements_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_announcements_author FOREIGN KEY (author_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS appointments (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_user_id BIGINT UNSIGNED NOT NULL,
  staff_user_id BIGINT UNSIGNED NULL,
  department_id BIGINT UNSIGNED NULL,
  subject VARCHAR(180) NOT NULL,
  student_note TEXT NULL,
  staff_note TEXT NULL,
  scheduled_start DATETIME NOT NULL,
  scheduled_end DATETIME NOT NULL,
  appointment_status ENUM('requested','confirmed','rejected','completed','cancelled','no_show') NOT NULL DEFAULT 'requested',
  cancellation_reason VARCHAR(500) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_appointments_student_start (student_user_id, scheduled_start),
  KEY ix_appointments_staff_start (staff_user_id, scheduled_start),
  KEY ix_appointments_department_status (department_id, appointment_status),
  CONSTRAINT fk_appointments_student FOREIGN KEY (student_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_appointments_staff FOREIGN KEY (staff_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_appointments_department FOREIGN KEY (department_id) REFERENCES departments(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  notification_type VARCHAR(64) NOT NULL,
  title VARCHAR(180) NOT NULL,
  body VARCHAR(1000) NOT NULL,
  resource_type VARCHAR(64) NULL,
  resource_id BIGINT UNSIGNED NULL,
  read_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_notifications_user_unread (user_id, read_at, created_at),
  CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  actor_user_id BIGINT UNSIGNED NULL,
  action_code VARCHAR(100) NOT NULL,
  entity_type VARCHAR(80) NOT NULL,
  entity_id BIGINT UNSIGNED NULL,
  request_id VARCHAR(80) NULL,
  ip_address VARBINARY(16) NULL,
  user_agent VARCHAR(500) NULL,
  details JSON NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_audit_actor_created (actor_user_id, created_at),
  KEY ix_audit_entity (entity_type, entity_id, created_at),
  KEY ix_audit_action_created (action_code, created_at),
  CONSTRAINT fk_audit_logs_actor FOREIGN KEY (actor_user_id) REFERENCES users(id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

-- Five system roles. Upsert only changes descriptive labels; no user assignments
-- or other records are deleted.
INSERT INTO roles (role_code, display_name, description, is_system_role) VALUES
  ('student', 'Student', 'Student-facing campus information and assistance.', 1),
  ('lecturer', 'Lecturer', 'Teaching staff with assigned academic content access.', 1),
  ('department_admin', 'Department Administrator', 'Department-scoped content and service administration.', 1),
  ('student_support_officer', 'Student Support Officer', 'Assigned student support case handling.', 1),
  ('system_admin', 'System Administrator', 'Platform account, role and configuration administration.', 1)
ON DUPLICATE KEY UPDATE
  display_name = VALUES(display_name),
  description = VALUES(description),
  is_system_role = VALUES(is_system_role);

-- ============================================================================
-- Fictional sample fixtures for development/demo only; not actual STU records.
-- Sample passwords below cannot be used to sign in. Replace via the application's
-- password-hashing flow before testing authentication.
-- ============================================================================

INSERT INTO departments (id, department_code, name, description) VALUES
  (900000001, 'SAMPLE-COMP', 'SAMPLE Department of Computing', 'Fictional test department.'),
  (900000002, 'SAMPLE-BUS', 'SAMPLE Department of Business', 'Fictional test department.')
ON DUPLICATE KEY UPDATE id = departments.id;

-- Common Ghanaian university department examples for development; confirm names
-- and structure with Sunyani Technical University before treating them as official.
INSERT INTO departments (department_code, name, description) VALUES
  ('DCS', 'Computer Science', 'Sample department example; confirm with STU before official use.'),
  ('DIT', 'Information Technology', 'Sample department example; confirm with STU before official use.'),
  ('DEEE', 'Electrical and Electronic Engineering', 'Sample department example; confirm with STU before official use.'),
  ('DME', 'Mechanical Engineering', 'Sample department example; confirm with STU before official use.'),
  ('DCE', 'Civil Engineering', 'Sample department example; confirm with STU before official use.'),
  ('DBT', 'Building Technology', 'Sample department example; confirm with STU before official use.'),
  ('DAF', 'Accounting and Finance', 'Sample department example; confirm with STU before official use.'),
  ('DMKT', 'Marketing', 'Sample department example; confirm with STU before official use.'),
  ('DBA', 'Business Administration', 'Sample department example; confirm with STU before official use.'),
  ('DHTM', 'Hospitality and Tourism Management', 'Sample department example; confirm with STU before official use.'),
  ('DPSCM', 'Procurement and Supply Chain Management', 'Sample department example; confirm with STU before official use.')
ON DUPLICATE KEY UPDATE id = departments.id;

INSERT INTO programmes (id, department_id, programme_code, name, award_level, duration_years) VALUES
  (900000001, 900000001, 'SAMPLE-BTECH-CS', 'SAMPLE BTech Computer Science', 'Bachelor of Technology', 4),
  (900000002, 900000002, 'SAMPLE-HND-BUS', 'SAMPLE HND Business', 'Higher National Diploma', 3)
ON DUPLICATE KEY UPDATE id = programmes.id;

INSERT INTO courses (id, department_id, programme_id, course_code, title, description, credit_units) VALUES
  (900000001, 900000001, 900000001, 'SAMPLE-CS101', 'SAMPLE Introduction to Computing', 'Fictional course for database demonstrations.', 3.0),
  (900000002, 900000002, 900000002, 'SAMPLE-BUS101', 'SAMPLE Business Communication', 'Fictional course for database demonstrations.', 2.0)
ON DUPLICATE KEY UPDATE id = courses.id;

INSERT INTO users
  (id, email, password_hash, first_name, last_name, account_status, email_verified_at, is_sample_data)
VALUES
  (900000001, 'sample.student@example.org', '!SAMPLE-NOT-A-VALID-PASSWORD-HASH!', 'SAMPLE Ama', 'Student', 'active', UTC_TIMESTAMP(), 1),
  (900000002, 'sample.lecturer@example.org', '!SAMPLE-NOT-A-VALID-PASSWORD-HASH!', 'SAMPLE Kofi', 'Lecturer', 'active', UTC_TIMESTAMP(), 1),
  (900000003, 'sample.department-admin@example.org', '!SAMPLE-NOT-A-VALID-PASSWORD-HASH!', 'SAMPLE Esi', 'DepartmentAdmin', 'active', UTC_TIMESTAMP(), 1),
  (900000004, 'sample.support@example.org', '!SAMPLE-NOT-A-VALID-PASSWORD-HASH!', 'SAMPLE Kojo', 'SupportOfficer', 'active', UTC_TIMESTAMP(), 1),
  (900000005, 'sample.system-admin@example.org', '!SAMPLE-NOT-A-VALID-PASSWORD-HASH!', 'SAMPLE Abena', 'SystemAdmin', 'active', UTC_TIMESTAMP(), 1)
ON DUPLICATE KEY UPDATE id = users.id;

INSERT INTO students (user_id, student_number, programme_id, current_level, enrollment_status, enrollment_year)
VALUES (900000001, 'SAMPLE-STU-0001', 900000001, 1, 'active', 2026)
ON DUPLICATE KEY UPDATE user_id = students.user_id;

INSERT INTO lecturers (user_id, staff_number, department_id, job_title, employment_status)
VALUES
  (900000002, 'SAMPLE-STAFF-0001', 900000001, 'Sample Lecturer', 'active'),
  (900000003, 'SAMPLE-STAFF-HEAD-0002', 900000001, 'Sample Department Head', 'active')
ON DUPLICATE KEY UPDATE user_id = lecturers.user_id;

INSERT INTO user_roles (user_id, role_id, granted_by_user_id)
SELECT seed.user_id, r.id, 900000005
FROM (
  SELECT 900000001 AS user_id, 'student' AS role_code UNION ALL
  SELECT 900000002, 'lecturer' UNION ALL
  SELECT 900000003, 'department_admin' UNION ALL
  SELECT 900000003, 'lecturer' UNION ALL
  SELECT 900000004, 'student_support_officer' UNION ALL
  SELECT 900000005, 'system_admin'
) AS seed
JOIN roles r ON r.role_code = seed.role_code
ON DUPLICATE KEY UPDATE granted_at = user_roles.granted_at;

UPDATE departments
SET head_user_id = 900000003
WHERE id = 900000001 AND head_user_id IS NULL;

INSERT INTO documents
  (id, department_id, course_id, uploaded_by_user_id, title, description, original_filename,
   storage_key, mime_type, file_size_bytes, document_status, access_scope, published_at)
VALUES
  (900000001, 900000001, NULL, 900000003, 'SAMPLE Student handbook excerpt', 'Fictional source for retrieval demonstrations.', 'sample-handbook.txt', 'sample-only/handbook.txt', 'text/plain', 1200, 'published', 'authenticated', UTC_TIMESTAMP()),
  (900000002, 900000001, 900000001, 900000002, 'SAMPLE CS101 course guide', 'Fictional course source.', 'sample-cs101.txt', 'sample-only/cs101.txt', 'text/plain', 800, 'published', 'course', UTC_TIMESTAMP())
ON DUPLICATE KEY UPDATE id = documents.id;

INSERT INTO document_chunks
  (id, document_id, chunk_index, page_number, section_title, chunk_text, text_sha256, vector_reference)
VALUES
  (900000001, 900000001, 0, 1, 'SAMPLE Demonstration', 'SAMPLE DATA ONLY: This fictional paragraph exists only to demonstrate document chunk storage and citation relationships.', SHA2('sample handbook chunk', 256), 'sample-vector-900000001'),
  (900000002, 900000002, 0, 1, 'SAMPLE Course overview', 'SAMPLE DATA ONLY: This fictional course description is not an official university course outline.', SHA2('sample course chunk', 256), 'sample-vector-900000002')
ON DUPLICATE KEY UPDATE id = document_chunks.id;

INSERT INTO email_verifications (id, user_id, token_hash, expires_at, consumed_at)
VALUES (900000001, 900000001, SHA2('sample-verification-token', 256), DATE_ADD(UTC_TIMESTAMP(), INTERVAL 1 DAY), UTC_TIMESTAMP())
ON DUPLICATE KEY UPDATE id = email_verifications.id;

INSERT INTO conversations (id, user_id, title) VALUES
  (900000001, 900000001, 'SAMPLE campus information conversation')
ON DUPLICATE KEY UPDATE id = conversations.id;

INSERT INTO messages (id, conversation_id, sender_user_id, sender_type, message_text, model_name)
VALUES
  (900000001, 900000001, 900000001, 'user', 'SAMPLE DATA ONLY: Where can I find the demonstration handbook?', NULL),
  (900000002, 900000001, NULL, 'assistant', 'SAMPLE DATA ONLY: Consult the cited fictional handbook excerpt.', 'sample-model')
ON DUPLICATE KEY UPDATE id = messages.id;

INSERT INTO message_citations (message_id, document_chunk_id, relevance_score)
VALUES (900000002, 900000001, 0.950000)
ON DUPLICATE KEY UPDATE message_id = message_citations.message_id;

INSERT INTO announcements
  (id, department_id, author_user_id, title, body, audience_scope, announcement_status, publish_at, expires_at)
VALUES
  (900000001, 900000001, 900000003, 'SAMPLE Notice: database demonstration', 'Fictional test announcement. Not an official STU notice.', 'authenticated', 'published', UTC_TIMESTAMP(), DATE_ADD(UTC_TIMESTAMP(), INTERVAL 30 DAY))
ON DUPLICATE KEY UPDATE id = announcements.id;

INSERT INTO appointments
  (id, student_user_id, staff_user_id, department_id, subject, student_note,
   scheduled_start, scheduled_end, appointment_status)
VALUES
  (900000001, 900000001, 900000002, 900000001, 'SAMPLE Academic guidance', 'Fictional appointment for testing only.', DATE_ADD(UTC_TIMESTAMP(), INTERVAL 7 DAY), DATE_ADD(UTC_TIMESTAMP(), INTERVAL 7 DAY) + INTERVAL 30 MINUTE, 'requested')
ON DUPLICATE KEY UPDATE id = appointments.id;

INSERT INTO notifications (id, user_id, notification_type, title, body, resource_type, resource_id)
VALUES
  (900000001, 900000001, 'sample', 'SAMPLE Welcome notification', 'Fictional test notification; not an official university message.', 'announcement', 900000001)
ON DUPLICATE KEY UPDATE id = notifications.id;

INSERT INTO audit_logs (id, actor_user_id, action_code, entity_type, entity_id, details)
VALUES
  (900000001, 900000005, 'sample.seeded', 'sample_dataset', 900000001, JSON_OBJECT('sample_data', TRUE, 'note', 'Fictional test fixture; not an STU record'))
ON DUPLICATE KEY UPDATE id = audit_logs.id;

-- ============================================================================
-- Example verification queries (run manually in phpMyAdmin after import).
-- These are read-only and only show the fictional sample records.
-- ============================================================================
-- SELECT u.email, r.role_code
-- FROM users u JOIN user_roles ur ON ur.user_id = u.id
-- JOIN roles r ON r.id = ur.role_id
-- WHERE u.is_sample_data = 1 ORDER BY u.email, r.role_code;
--
-- SELECT d.title, dc.chunk_index, dc.page_number, dc.chunk_text
-- FROM documents d JOIN document_chunks dc ON dc.document_id = d.id
-- WHERE d.document_status = 'published' AND d.access_scope IN ('public','authenticated');
--
-- SELECT s.student_number, p.name AS programme, dep.name AS department
-- FROM students s JOIN programmes p ON p.id = s.programme_id
-- JOIN departments dep ON dep.id = p.department_id
-- WHERE s.student_number LIKE 'SAMPLE-%';
