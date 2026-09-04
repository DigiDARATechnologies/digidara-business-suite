-- Pre-generated campaign Q&A bank: an LLM writes a bank of likely
-- question/answer pairs once, when a campaign is saved, grounded only in
-- that organization's own approved knowledge. A live call matches the
-- caller's actual question against this bank and speaks the pre-written
-- answer directly on a good match, skipping live LLM generation for the
-- questions campaigns see over and over -- live generation remains the
-- fallback for anything that doesn't match well.
CREATE TABLE IF NOT EXISTS campaign_qa_pairs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    organization_id INT NOT NULL,
    campaign_id INT NOT NULL,
    question_ta MEDIUMTEXT NOT NULL,
    question_en MEDIUMTEXT NOT NULL,
    answer_ta MEDIUMTEXT NOT NULL,
    answer_en MEDIUMTEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_campaign_qa_campaign (organization_id, campaign_id)
);
