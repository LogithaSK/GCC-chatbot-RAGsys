
-- =====================================================
-- GCC HYBRID RAG CHATBOT
-- Synthetic Complaint Database
-- Stage 1: Database Schema
-- =====================================================

CREATE DATABASE IF NOT EXISTS gcc_chatbot;

USE gcc_chatbot;


-- 1. USERS TABLE
-- Stores fictional citizens for demonstration.

CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_ref VARCHAR(30) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- 2. SECTORS TABLE
-- Categories of civic complaints.

CREATE TABLE IF NOT EXISTS sectors (
    sector_id INT AUTO_INCREMENT PRIMARY KEY,
    sector_code VARCHAR(30) NOT NULL UNIQUE,
    sector_name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT
);


-- 3. DEPARTMENTS TABLE
-- Sample departments linked to sectors.

CREATE TABLE IF NOT EXISTS departments (
    department_id INT AUTO_INCREMENT PRIMARY KEY,
    department_name VARCHAR(120) NOT NULL,
    sector_id INT NOT NULL,

    CONSTRAINT fk_department_sector
        FOREIGN KEY (sector_id)
        REFERENCES sectors(sector_id),

    UNIQUE KEY uq_department_sector (
        department_name,
        sector_id
    )
);


-- 4. COMPLAINTS TABLE
-- Main synthetic complaint records.

CREATE TABLE IF NOT EXISTS complaints (
    complaint_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    complaint_number VARCHAR(40) NOT NULL UNIQUE,

    user_id BIGINT NOT NULL,
    sector_id INT NOT NULL,
    department_id INT NULL,

    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,

    location_text VARCHAR(255),
    zone VARCHAR(50),
    ward VARCHAR(50),

    priority VARCHAR(20) NOT NULL DEFAULT 'Medium',

    status VARCHAR(30) NOT NULL DEFAULT 'Submitted',

    source_channel VARCHAR(30) DEFAULT 'Demo',

    submitted_at DATETIME NOT NULL,
    last_updated_at DATETIME NOT NULL,
    resolved_at DATETIME NULL,

    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_complaint_user
        FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    CONSTRAINT fk_complaint_sector
        FOREIGN KEY (sector_id)
        REFERENCES sectors(sector_id),

    CONSTRAINT fk_complaint_department
        FOREIGN KEY (department_id)
        REFERENCES departments(department_id),

    CONSTRAINT chk_complaint_priority
        CHECK (
            priority IN ('Low', 'Medium', 'High', 'Critical')
        ),

    CONSTRAINT chk_complaint_status
        CHECK (
            status IN (
                'Submitted',
                'Acknowledged',
                'Assigned',
                'In Progress',
                'Resolved',
                'Rejected',
                'Closed'
            )
        ),

    INDEX idx_complaint_user (user_id),
    INDEX idx_complaint_sector (sector_id),
    INDEX idx_complaint_status (status),
    INDEX idx_complaint_submitted (submitted_at)
);


-- 5. COMPLAINT STATUS HISTORY
-- Stores every status transition.

CREATE TABLE IF NOT EXISTS complaint_status_history (
    history_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    complaint_id BIGINT NOT NULL,

    old_status VARCHAR(30) NULL,
    new_status VARCHAR(30) NOT NULL,

    changed_by_role VARCHAR(30) NOT NULL DEFAULT 'System',

    remarks TEXT,

    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_history_complaint
        FOREIGN KEY (complaint_id)
        REFERENCES complaints(complaint_id),

    INDEX idx_history_complaint (complaint_id),
    INDEX idx_history_changed_at (changed_at)
);


-- =====================================================
-- END OF COMPLAINT DATABASE SCHEMA
-- =====================================================
