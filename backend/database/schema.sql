
CREATE DATABASE IF NOT EXISTS gcc_chatbot;

USE gcc_chatbot;

CREATE TABLE IF NOT EXISTS unanswered_queries (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(100),
    original_question TEXT NOT NULL,
    resolved_question TEXT,
    retrieved_faq_id VARCHAR(50),
    retrieval_score FLOAT,
    fallback_reason VARCHAR(100),
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL
);
