-- AWRI Processing Database Schema
-- Separate schemas for each conflict to prevent data mixing

-- Create database (run as superuser)
-- CREATE DATABASE awri_processing;

-- Shared schema for cross-conflict resources
CREATE SCHEMA IF NOT EXISTS shared;

-- Conflict-specific schemas
CREATE SCHEMA IF NOT EXISTS wwii;
CREATE SCHEMA IF NOT EXISTS korea;
CREATE SCHEMA IF NOT EXISTS vietnam;
CREATE SCHEMA IF NOT EXISTS civil_war;

-- Staging schema for raw data
CREATE SCHEMA IF NOT EXISTS staging;

-- =====================================================
-- SHARED SCHEMA - Cross-conflict resources
-- =====================================================

-- Data sources tracking
CREATE TABLE IF NOT EXISTS shared.data_sources (
    source_id SERIAL PRIMARY KEY,
    source_name VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) NOT NULL, -- 'OCR', 'API', 'IMPORT', 'MANUAL'
    source_description TEXT,
    nara_record_group VARCHAR(50),
    nara_series VARCHAR(50),
    nara_url TEXT,
    date_acquired TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Users for tracking who made corrections
CREATE TABLE IF NOT EXISTS shared.users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255),
    role VARCHAR(50) DEFAULT 'validator', -- 'admin', 'validator', 'viewer'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Processing status tracking
CREATE TABLE IF NOT EXISTS shared.processing_queue (
    queue_id SERIAL PRIMARY KEY,
    file_path TEXT NOT NULL,
    file_type VARCHAR(50),
    conflict VARCHAR(50),
    status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'processing', 'completed', 'error'
    error_message TEXT,
    retry_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- =====================================================
-- STAGING SCHEMA - Raw OCR and import data
-- =====================================================

-- Raw OCR output
CREATE TABLE IF NOT EXISTS staging.ocr_raw (
    ocr_id SERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    page_number INT,
    word_text TEXT,
    confidence DECIMAL(3,2),
    x_min INT,
    y_min INT,
    x_max INT,
    y_max INT,
    line_number INT,
    column_number INT,
    processing_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    azure_response JSONB -- Store full Azure response
);

-- Validation tracking
CREATE TABLE IF NOT EXISTS staging.validations (
    validation_id SERIAL PRIMARY KEY,
    record_type VARCHAR(50), -- 'wwii_casualty', 'korea_missing', etc.
    record_id INT,
    field_name VARCHAR(100),
    original_value TEXT,
    corrected_value TEXT,
    confidence_before DECIMAL(3,2),
    confidence_after DECIMAL(3,2),
    validated_by INT REFERENCES shared.users(user_id),
    validation_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    notes TEXT
);

-- =====================================================
-- WWII SCHEMA - World War II specific data
-- =====================================================

-- WWII Casualties from 1946 lists
CREATE TABLE IF NOT EXISTS wwii.casualties_1946 (
    casualty_id SERIAL PRIMARY KEY,
    -- Identity fields
    last_name VARCHAR(100),
    first_name VARCHAR(100),
    middle_name VARCHAR(100),
    serial_number VARCHAR(50),
    
    -- Military info
    grade VARCHAR(20),
    branch VARCHAR(50), -- 'ARMY', 'AAF', 'NAVY', 'MARINES', 'COAST_GUARD'
    unit TEXT,
    
    -- Geographic info
    state VARCHAR(50),
    county VARCHAR(100),
    city VARCHAR(100),
    
    -- Death info
    theater VARCHAR(100),
    date_of_death DATE,
    
    -- Source tracking
    source_id INT REFERENCES shared.data_sources(source_id),
    source_page INT,
    source_line INT,
    source_column INT,
    
    -- Data quality
    confidence_score DECIMAL(3,2),
    needs_review BOOLEAN DEFAULT FALSE,
    reviewed_by INT REFERENCES shared.users(user_id),
    reviewed_date TIMESTAMP,
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP -- Soft delete
);

-- WWII IDPFs
CREATE TABLE IF NOT EXISTS wwii.idpfs (
    idpf_id SERIAL PRIMARY KEY,
    file_path TEXT NOT NULL,
    last_name VARCHAR(100),
    first_name VARCHAR(100),
    middle_name VARCHAR(100),
    serial_number VARCHAR(50),
    branch VARCHAR(50),
    date_of_death DATE,
    place_of_death TEXT,
    home_of_record TEXT,
    
    -- IDPF specific
    idpf_control_number VARCHAR(50),
    total_pages INT,
    file_size_mb DECIMAL(10,2),
    
    -- Source tracking
    source_id INT REFERENCES shared.data_sources(source_id),
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for faster searches
CREATE INDEX IF NOT EXISTS idx_wwii_casualties_name ON wwii.casualties_1946(last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_wwii_casualties_serial ON wwii.casualties_1946(serial_number);
CREATE INDEX IF NOT EXISTS idx_wwii_casualties_state ON wwii.casualties_1946(state, county);

-- =====================================================
-- KOREA SCHEMA - Korean War specific data
-- =====================================================

-- Korean War casualties/missing
CREATE TABLE IF NOT EXISTS korea.casualties (
    casualty_id SERIAL PRIMARY KEY,
    -- Identity fields (different from WWII)
    name VARCHAR(255),
    service_number VARCHAR(50),
    
    -- Military info
    rank VARCHAR(50),
    branch VARCHAR(50),
    unit TEXT,
    
    -- Status info
    casualty_type VARCHAR(50), -- 'KIA', 'MIA', 'POW'
    
    -- Geographic
    home_state VARCHAR(50),
    home_city VARCHAR(100),
    
    -- Incident info
    incident_date DATE,
    incident_location TEXT,
    
    -- Recovery info
    remains_recovered BOOLEAN,
    identified BOOLEAN,
    
    -- Source tracking
    source_id INT REFERENCES shared.data_sources(source_id),
    dpaa_case_number VARCHAR(50),
    
    -- Data quality
    confidence_score DECIMAL(3,2),
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_korea_casualties_name ON korea.casualties(name);
CREATE INDEX IF NOT EXISTS idx_korea_casualties_service ON korea.casualties(service_number);

-- =====================================================
-- FUNCTIONS
-- =====================================================

-- Update timestamp trigger
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply update trigger to all tables with updated_at
CREATE TRIGGER update_wwii_casualties_timestamp 
    BEFORE UPDATE ON wwii.casualties_1946 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_korea_casualties_timestamp 
    BEFORE UPDATE ON korea.casualties 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- Grant permissions (adjust as needed)
GRANT USAGE ON SCHEMA shared, staging, wwii, korea TO PUBLIC;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, staging, wwii, korea TO PUBLIC;

-- Comments for documentation
COMMENT ON SCHEMA wwii IS 'World War II specific data - DO NOT MIX with other conflicts';
COMMENT ON SCHEMA korea IS 'Korean War specific data - DO NOT MIX with other conflicts';
COMMENT ON TABLE wwii.casualties_1946 IS 'OCR extracted data from 1946 War Department casualty lists';
COMMENT ON TABLE korea.casualties IS 'Korean War casualties from DPAA and other sources';