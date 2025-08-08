"""
Main configuration settings for AWRI Processing.

Centralizes all configuration using Pydantic for validation.
"""

import os
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator


class DatabaseSettings(BaseSettings):
    """Database configuration."""
    
    host: str = Field(default="localhost", env="DB_HOST")
    port: int = Field(default=5432, env="DB_PORT")
    name: str = Field(default="awri_processing", env="DB_NAME")
    user: str = Field(default="awri_user", env="DB_USER")
    password: str = Field(default="password", env="DB_PASSWORD")
    pool_size: int = Field(default=10, env="DB_POOL_SIZE")
    max_overflow: int = Field(default=20, env="DB_MAX_OVERFLOW")
    echo: bool = Field(default=False, env="DB_ECHO")
    
    @property
    def url(self) -> str:
        """Generate database URL."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"
    
    class Config:
        env_prefix = "DB_"


class RedisSettings(BaseSettings):
    """Redis configuration."""
    
    host: str = Field(default="localhost", env="REDIS_HOST")
    port: int = Field(default=6379, env="REDIS_PORT")
    db: int = Field(default=0, env="REDIS_DB")
    password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    
    @property
    def url(self) -> str:
        """Generate Redis URL."""
        if self.password:
            return f"redis://:{self.password}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"
    
    class Config:
        env_prefix = "REDIS_"


class AzureOCRSettings(BaseSettings):
    """Azure OCR API configuration."""
    
    endpoint: str = Field(default="", env="AZURE_OCR_ENDPOINT")
    key: str = Field(default="", env="AZURE_OCR_KEY")
    timeout: int = Field(default=30, env="AZURE_OCR_TIMEOUT")
    max_retries: int = Field(default=3, env="AZURE_OCR_MAX_RETRIES")
    
    @field_validator('endpoint')
    @classmethod
    def validate_endpoint(cls, v):
        if v and not v.startswith('https://'):
            raise ValueError('Azure endpoint must start with https://')
        return v
    
    class Config:
        env_prefix = "AZURE_OCR_"


class NARASettings(BaseSettings):
    """NARA API configuration."""
    
    base_url: str = Field(
        default="https://catalog.archives.gov/api/v2",
        env="NARA_API_BASE_URL"
    )
    api_key: Optional[str] = Field(default=None, env="NARA_API_KEY")
    timeout: int = Field(default=30, env="NARA_API_TIMEOUT")
    
    class Config:
        env_prefix = "NARA_"


class StorageSettings(BaseSettings):
    """File storage configuration."""
    
    data_root: Path = Field(default="./data", env="DATA_ROOT")
    raw_data_path: Path = Field(default="./data/raw", env="RAW_DATA_PATH")
    processed_data_path: Path = Field(default="./data/processed", env="PROCESSED_DATA_PATH")
    staging_data_path: Path = Field(default="./data/staging", env="STAGING_DATA_PATH")
    max_upload_size: int = Field(default=104857600, env="MAX_UPLOAD_SIZE")  # 100MB
    
    @field_validator('data_root', 'raw_data_path', 'processed_data_path', 'staging_data_path')
    @classmethod
    def create_directories(cls, v):
        Path(v).mkdir(parents=True, exist_ok=True)
        return v
    
    class Config:
        env_prefix = ""


class SecuritySettings(BaseSettings):
    """Security configuration."""
    
    secret_key: str = Field(default="dev-secret-key", env="SECRET_KEY")
    jwt_secret_key: str = Field(default="jwt-secret-key", env="JWT_SECRET_KEY")
    jwt_access_token_expires: int = Field(default=3600, env="JWT_ACCESS_TOKEN_EXPIRES")
    jwt_refresh_token_expires: int = Field(default=2592000, env="JWT_REFRESH_TOKEN_EXPIRES")
    cors_origins: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5000"],
        env="CORS_ORIGINS"
    )
    session_cookie_secure: bool = Field(default=False, env="SESSION_COOKIE_SECURE")
    session_cookie_httponly: bool = Field(default=True, env="SESSION_COOKIE_HTTPONLY")
    session_cookie_samesite: str = Field(default="Lax", env="SESSION_COOKIE_SAMESITE")
    
    @field_validator('cors_origins', mode='before')
    @classmethod
    def parse_cors_origins(cls, v):
        if v is None:
            return ["http://localhost:3000", "http://localhost:5000"]
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(',')]
        return v
    
    class Config:
        env_prefix = ""


class LoggingSettings(BaseSettings):
    """Logging configuration."""
    
    level: str = Field(default="INFO", env="LOG_LEVEL")
    file: str = Field(default="./logs/awri.log", env="LOG_FILE")
    max_bytes: int = Field(default=10485760, env="LOG_MAX_BYTES")  # 10MB
    backup_count: int = Field(default=10, env="LOG_BACKUP_COUNT")
    format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        env="LOG_FORMAT"
    )
    
    class Config:
        env_prefix = "LOG_"


class WorkerSettings(BaseSettings):
    """Worker configuration."""
    
    broker_url: str = Field(default="redis://localhost:6379/0", env="CELERY_BROKER_URL")
    result_backend: str = Field(default="redis://localhost:6379/0", env="CELERY_RESULT_BACKEND")
    task_time_limit: int = Field(default=3600, env="CELERY_TASK_TIME_LIMIT")
    task_soft_time_limit: int = Field(default=3300, env="CELERY_TASK_SOFT_TIME_LIMIT")
    concurrency: int = Field(default=4, env="WORKER_CONCURRENCY")
    
    class Config:
        env_prefix = ""


class FeatureFlags(BaseSettings):
    """Feature flags for enabling/disabling functionality."""
    
    enable_ocr_processing: bool = Field(default=True, env="ENABLE_OCR_PROCESSING")
    enable_validation_ui: bool = Field(default=True, env="ENABLE_VALIDATION_UI")
    enable_api: bool = Field(default=False, env="ENABLE_API")
    enable_public_search: bool = Field(default=False, env="ENABLE_PUBLIC_SEARCH")
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    
    class Config:
        env_prefix = "ENABLE_"


class Settings(BaseSettings):
    """Main application settings."""
    
    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=False, env="DEBUG")
    testing: bool = Field(default=False, env="TESTING")
    
    # Sub-configurations
    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    azure_ocr: AzureOCRSettings = AzureOCRSettings()
    nara: NARASettings = NARASettings()
    storage: StorageSettings = StorageSettings()
    security: SecuritySettings = SecuritySettings()
    logging: LoggingSettings = LoggingSettings()
    worker: WorkerSettings = WorkerSettings()
    features: FeatureFlags = FeatureFlags()
    
    # Application
    app_name: str = Field(default="AWRI Processing", env="APP_NAME")
    app_version: str = Field(default="0.1.0", env="APP_VERSION")
    
    # Admin
    admin_email: str = Field(default="admin@awri.local", env="ADMIN_EMAIL")
    admin_password: str = Field(default="changeme", env="ADMIN_PASSWORD")
    
    # Monitoring
    sentry_dsn: Optional[str] = Field(default=None, env="SENTRY_DSN")
    prometheus_port: int = Field(default=9090, env="PROMETHEUS_METRICS_PORT")
    
    @field_validator('environment')
    @classmethod
    def validate_environment(cls, v):
        allowed = ['development', 'staging', 'production', 'testing']
        if v not in allowed:
            raise ValueError(f'Environment must be one of {allowed}')
        return v
    
    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == 'production'
    
    @property
    def is_development(self) -> bool:
        """Check if running in development."""
        return self.environment == 'development'
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"  # Ignore extra fields from .env


# Global settings instance
settings = Settings()


# Validation on startup
def validate_settings():
    """Validate critical settings on startup."""
    errors = []
    
    # Check database connection
    if not settings.database.password or settings.database.password == "password":
        errors.append("Database password not configured")
    
    # Check Azure OCR if enabled
    if settings.features.enable_ocr_processing:
        if not settings.azure_ocr.endpoint:
            errors.append("Azure OCR endpoint not configured")
        if not settings.azure_ocr.key:
            errors.append("Azure OCR key not configured")
    
    # Check secret keys in production
    if settings.is_production:
        if settings.security.secret_key == "dev-secret-key":
            errors.append("Secret key not configured for production")
        if settings.security.jwt_secret_key == "jwt-secret-key":
            errors.append("JWT secret key not configured for production")
        if not settings.security.session_cookie_secure:
            errors.append("Session cookies should be secure in production")
    
    # Check admin password
    if settings.admin_password == "changeme":
        errors.append("Admin password not changed from default")
    
    if errors:
        error_msg = "Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors)
        if settings.is_production:
            raise ValueError(error_msg)
        else:
            print(f"WARNING: {error_msg}")


# Export settings
__all__ = ['settings', 'validate_settings']