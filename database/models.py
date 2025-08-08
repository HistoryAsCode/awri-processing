"""
SQLAlchemy models for AWRI Processing database.

Defines all database models with proper relationships and constraints.
Models are organized by schema to maintain conflict separation.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer, 
    String, Text, Date, JSON, Index, UniqueConstraint
)
from sqlalchemy.types import DECIMAL as Decimal
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, backref
from sqlalchemy.sql import func

Base = declarative_base()


# =====================================================
# SHARED SCHEMA - Cross-conflict resources
# =====================================================

class DataSource(Base):
    """Tracks all data sources across conflicts."""
    __tablename__ = 'data_sources'
    __table_args__ = {'schema': 'shared'}
    
    source_id = Column(Integer, primary_key=True)
    source_name = Column(String(255), nullable=False)
    source_type = Column(String(50), nullable=False)  # OCR, API, IMPORT, MANUAL
    source_description = Column(Text)
    nara_record_group = Column(String(50))
    nara_series = Column(String(50))
    nara_url = Column(Text)
    date_acquired = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<DataSource(id={self.source_id}, name='{self.source_name}')>"


class User(Base):
    """System users for tracking data modifications."""
    __tablename__ = 'users'
    __table_args__ = {'schema': 'shared'}
    
    user_id = Column(Integer, primary_key=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(255))
    role = Column(String(50), default='validator')  # admin, validator, viewer
    password_hash = Column(String(255))
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    
    def __repr__(self):
        return f"<User(username='{self.username}', role='{self.role}')>"


class ProcessingQueue(Base):
    """Tracks files in the processing pipeline."""
    __tablename__ = 'processing_queue'
    __table_args__ = {'schema': 'shared'}
    
    queue_id = Column(Integer, primary_key=True)
    file_path = Column(Text, nullable=False)
    file_type = Column(String(50))
    conflict = Column(String(50))
    status = Column(String(50), default='pending')  # pending, processing, completed, error
    priority = Column(Integer, default=5)  # 1-10, lower is higher priority
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    created_at = Column(DateTime, server_default=func.now())
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    processing_time_seconds = Column(Integer)
    
    def __repr__(self):
        return f"<ProcessingQueue(id={self.queue_id}, status='{self.status}')>"


# =====================================================
# STAGING SCHEMA - Raw data and validation
# =====================================================

class OCRRaw(Base):
    """Raw OCR output from Azure."""
    __tablename__ = 'ocr_raw'
    __table_args__ = {'schema': 'staging'}
    
    ocr_id = Column(Integer, primary_key=True)
    source_file = Column(Text, nullable=False)
    page_number = Column(Integer)
    word_text = Column(Text)
    confidence = Column(Decimal(3, 2))
    x_min = Column(Integer)
    y_min = Column(Integer)
    x_max = Column(Integer)
    y_max = Column(Integer)
    line_number = Column(Integer)
    column_number = Column(Integer)
    processing_date = Column(DateTime, server_default=func.now())
    azure_response = Column(JSON)  # Full Azure response
    
    # Indexes for faster queries
    __table_args__ = (
        Index('idx_ocr_source_page', 'source_file', 'page_number'),
        Index('idx_ocr_confidence', 'confidence'),
        {'schema': 'staging'}
    )


class Validation(Base):
    """Tracks all data corrections and validations."""
    __tablename__ = 'validations'
    __table_args__ = {'schema': 'staging'}
    
    validation_id = Column(Integer, primary_key=True)
    record_type = Column(String(50))  # wwii_casualty, korea_missing, etc.
    record_id = Column(Integer)
    field_name = Column(String(100))
    original_value = Column(Text)
    corrected_value = Column(Text)
    confidence_before = Column(Decimal(3, 2))
    confidence_after = Column(Decimal(3, 2))
    validated_by = Column(Integer, ForeignKey('shared.users.user_id'))
    validation_date = Column(DateTime, server_default=func.now())
    notes = Column(Text)
    
    # Relationship
    validator = relationship("User", backref="validations")


# =====================================================
# WWII SCHEMA - World War II specific data
# =====================================================

class WWIICasualty1946(Base):
    """WWII casualties from 1946 War Department lists."""
    __tablename__ = 'casualties_1946'
    __table_args__ = {'schema': 'wwii'}
    
    casualty_id = Column(Integer, primary_key=True)
    
    # Identity fields
    last_name = Column(String(100), index=True)
    first_name = Column(String(100), index=True)
    middle_name = Column(String(100))
    serial_number = Column(String(50), index=True)
    
    # Military info
    grade = Column(String(20))
    branch = Column(String(50))  # ARMY, AAF, NAVY, MARINES, COAST_GUARD
    unit = Column(Text)
    
    # Geographic info
    state = Column(String(50), index=True)
    county = Column(String(100))
    city = Column(String(100))
    
    # Death info
    theater = Column(String(100))
    date_of_death = Column(Date)
    
    # Source tracking
    source_id = Column(Integer, ForeignKey('shared.data_sources.source_id'))
    source_page = Column(Integer)
    source_line = Column(Integer)
    source_column = Column(Integer)
    
    # Data quality
    confidence_score = Column(Decimal(3, 2))
    needs_review = Column(Boolean, default=False)
    reviewed_by = Column(Integer, ForeignKey('shared.users.user_id'))
    reviewed_date = Column(DateTime)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime)  # Soft delete
    
    # Relationships
    source = relationship("DataSource", backref="wwii_casualties")
    reviewer = relationship("User", backref="wwii_reviews")
    
    # Indexes
    __table_args__ = (
        Index('idx_wwii_cas_name', 'last_name', 'first_name'),
        Index('idx_wwii_cas_location', 'state', 'county'),
        Index('idx_wwii_cas_confidence', 'confidence_score'),
        {'schema': 'wwii'}
    )


class WWIIIDPF(Base):
    """WWII Individual Deceased Personnel Files."""
    __tablename__ = 'idpfs'
    __table_args__ = {'schema': 'wwii'}
    
    idpf_id = Column(Integer, primary_key=True)
    file_path = Column(Text, nullable=False, unique=True)
    
    # Identity
    last_name = Column(String(100))
    first_name = Column(String(100))
    middle_name = Column(String(100))
    serial_number = Column(String(50))
    
    # Military
    branch = Column(String(50))
    rank = Column(String(50))
    unit = Column(Text)
    
    # Death info
    date_of_death = Column(Date)
    place_of_death = Column(Text)
    circumstances = Column(Text)
    
    # Personal info
    home_of_record = Column(Text)
    date_of_birth = Column(Date)
    
    # IDPF specific
    idpf_control_number = Column(String(50))
    total_pages = Column(Integer)
    file_size_mb = Column(Decimal(10, 2))
    has_photos = Column(Boolean, default=False)
    has_maps = Column(Boolean, default=False)
    
    # Source tracking
    source_id = Column(Integer, ForeignKey('shared.data_sources.source_id'))
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    source = relationship("DataSource", backref="wwii_idpfs")


# =====================================================
# KOREA SCHEMA - Korean War specific data
# =====================================================

class KoreaCasualty(Base):
    """Korean War casualties and missing."""
    __tablename__ = 'casualties'
    __table_args__ = {'schema': 'korea'}
    
    casualty_id = Column(Integer, primary_key=True)
    
    # Identity (different format from WWII)
    name = Column(String(255), index=True)
    service_number = Column(String(50), index=True)
    
    # Military info
    rank = Column(String(50))
    branch = Column(String(50))
    unit = Column(Text)
    
    # Status info
    casualty_type = Column(String(50))  # KIA, MIA, POW, DIC
    
    # Geographic
    home_state = Column(String(50))
    home_city = Column(String(100))
    home_county = Column(String(100))
    
    # Incident info
    incident_date = Column(Date)
    incident_location = Column(Text)
    
    # Recovery info
    remains_recovered = Column(Boolean)
    identified = Column(Boolean)
    identification_date = Column(Date)
    
    # Source tracking
    source_id = Column(Integer, ForeignKey('shared.data_sources.source_id'))
    dpaa_case_number = Column(String(50))
    
    # Data quality
    confidence_score = Column(Decimal(3, 2))
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime)
    
    # Relationships
    source = relationship("DataSource", backref="korea_casualties")
    
    # Indexes
    __table_args__ = (
        Index('idx_korea_cas_name', 'name'),
        Index('idx_korea_cas_type', 'casualty_type'),
        Index('idx_korea_cas_location', 'home_state'),
        {'schema': 'korea'}
    )


# =====================================================
# Audit and logging
# =====================================================

class AuditLog(Base):
    """Comprehensive audit trail for all data changes."""
    __tablename__ = 'audit_log'
    __table_args__ = {'schema': 'shared'}
    
    audit_id = Column(Integer, primary_key=True)
    table_name = Column(String(100), nullable=False)
    record_id = Column(Integer, nullable=False)
    action = Column(String(20), nullable=False)  # INSERT, UPDATE, DELETE
    user_id = Column(Integer, ForeignKey('shared.users.user_id'))
    timestamp = Column(DateTime, server_default=func.now())
    old_values = Column(JSON)
    new_values = Column(JSON)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    
    # Relationship
    user = relationship("User", backref="audit_logs")
    
    # Index for faster queries
    __table_args__ = (
        Index('idx_audit_table_record', 'table_name', 'record_id'),
        Index('idx_audit_timestamp', 'timestamp'),
        {'schema': 'shared'}
    )