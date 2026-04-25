CREATE TABLE interactions (
    id UUID PRIMARY KEY,
    hcp_name VARCHAR(120) NOT NULL,
    organization VARCHAR(160) NOT NULL,
    specialty VARCHAR(120) NOT NULL,
    channel VARCHAR(20) NOT NULL,
    interaction_date TIMESTAMP NOT NULL,
    summary TEXT NOT NULL,
    products_discussed JSONB NOT NULL DEFAULT '[]'::jsonb,
    sentiment VARCHAR(20) NOT NULL,
    follow_up_required BOOLEAN NOT NULL DEFAULT FALSE,
    follow_up_date TIMESTAMP NULL,
    next_step VARCHAR(500) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_interactions_hcp_name ON interactions (hcp_name);
CREATE INDEX idx_interactions_interaction_date ON interactions (interaction_date DESC);

