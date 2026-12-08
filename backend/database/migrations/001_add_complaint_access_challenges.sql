-- Migration: Add complaint_access_challenges table for single-complaint scoped cross-user OTP authorization.
-- Safe, additive-only migration: preserves all existing tables and data.
-- Run with a MySQL account that has CREATE privileges on `gcc_chatbot`, e.g.:
--   mysql -u root -p gcc_chatbot < backend/database/migrations/001_add_complaint_access_challenges.sql

CREATE TABLE IF NOT EXISTS `complaint_access_challenges` (
  `challenge_id` varchar(64) NOT NULL,
  `session_id` varchar(100) NOT NULL,
  `requesting_user_id` bigint NOT NULL,
  `target_user_id` bigint NOT NULL,
  `complaint_id` bigint NOT NULL,
  `complaint_number` varchar(40) NOT NULL,
  `target_mobile_number` varchar(20) NOT NULL,
  `otp_hash` varchar(255) DEFAULT NULL,
  `status` varchar(30) NOT NULL DEFAULT 'pending_confirmation',
  `attempts` smallint unsigned NOT NULL DEFAULT '0',
  `max_attempts` smallint unsigned NOT NULL DEFAULT '5',
  `resend_count` smallint unsigned NOT NULL DEFAULT '0',
  `max_resends` smallint unsigned NOT NULL DEFAULT '3',
  `last_sent_at` datetime DEFAULT NULL,
  `expires_at` datetime NOT NULL,
  `verified_at` datetime DEFAULT NULL,
  `consumed_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`challenge_id`),
  KEY `idx_cac_session_complaint` (`session_id`, `complaint_number`),
  KEY `idx_cac_req_user` (`requesting_user_id`),
  KEY `idx_cac_expires` (`expires_at`),
  CONSTRAINT `fk_cac_req_user` FOREIGN KEY (`requesting_user_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_cac_target_user` FOREIGN KEY (`target_user_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_cac_complaint` FOREIGN KEY (`complaint_id`) REFERENCES `complaints` (`complaint_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
