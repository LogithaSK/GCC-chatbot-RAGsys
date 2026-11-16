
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


CREATE TABLE IF NOT EXISTS chat_conversations (
    conversation_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    session_id VARCHAR(100) NOT NULL,

    user_question TEXT NOT NULL,
    resolved_question TEXT,

    chatbot_answer TEXT NOT NULL,

    faq_id VARCHAR(100),
    retrieval_score FLOAT,

    answer_status VARCHAR(30) NOT NULL DEFAULT 'answered',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_session_id (session_id),
    INDEX idx_created_at (created_at),
    INDEX idx_answer_status (answer_status)
);
