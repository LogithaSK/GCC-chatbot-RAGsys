-- Migration: Add user_refresh_tokens table for 7-day HttpOnly refresh-token sessions.
-- Safe, additive-only migration: preserves all existing tables and data.
-- Run with a MySQL account that has CREATE privileges on `gcc_chatbot`, e.g.:
--   mysql -u root -p gcc_chatbot < backend/database/migrations/002_add_user_refresh_tokens.sql

CREATE TABLE IF NOT EXISTS `user_refresh_tokens` (
  `token_id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `token_hash` varchar(128) NOT NULL,
  `expires_at` datetime NOT NULL,
  `revoked_at` datetime DEFAULT NULL,
  `replaced_by_hash` varchar(128) DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`token_id`),
  UNIQUE KEY `uq_refresh_token_hash` (`token_hash`),
  KEY `idx_refresh_user` (`user_id`),
  KEY `idx_refresh_expires` (`expires_at`),
  CONSTRAINT `fk_refresh_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
