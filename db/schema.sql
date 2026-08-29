-- db/schema.sql
-- Core scheme table
CREATE TABLE IF NOT EXISTS schemes (
    scheme_id VARCHAR(10) PRIMARY KEY,
    name_en VARCHAR(255) NOT NULL,
    name_ta VARCHAR(255),
    department VARCHAR(255),
    category VARCHAR(100),
    description_en TEXT,
    benefit_amount VARCHAR(100),
    application_url VARCHAR(500)
);

-- Structured eligibility rules. Rows sharing (scheme_id, logic_group) are OR'd;
-- different logic_group numbers for the same scheme are AND'd together.
CREATE TABLE IF NOT EXISTS eligibility_rules (
    rule_id VARCHAR(10) PRIMARY KEY,
    scheme_id VARCHAR(10) NOT NULL REFERENCES schemes(scheme_id),
    attribute VARCHAR(50) NOT NULL,
    operator VARCHAR(5) NOT NULL,       -- >=, <=, =, IN
    value VARCHAR(255) NOT NULL,
    logic_group INTEGER NOT NULL DEFAULT 1
);

-- Documents required per scheme (populate later)
CREATE TABLE IF NOT EXISTS required_documents (
    doc_id SERIAL PRIMARY KEY,
    scheme_id VARCHAR(10) REFERENCES schemes(scheme_id),
    document_name_en VARCHAR(255),
    document_name_ta VARCHAR(255)
);

-- Query log, for evaluation metrics later
CREATE TABLE IF NOT EXISTS query_logs (
    log_id SERIAL PRIMARY KEY,
    query_text TEXT,
    detected_language VARCHAR(10),
    extracted_attributes TEXT,   -- JSON stored as text (JSONB on real Postgres)
    matched_schemes TEXT,        -- comma-separated scheme_ids
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
