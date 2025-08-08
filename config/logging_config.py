"""
Centralized logging configuration for AWRI Processing.

Provides structured logging with rotation, multiple handlers,
and integration with monitoring systems.
"""

import os
import sys
import logging
import logging.handlers
from pathlib import Path
from pythonjsonlogger import jsonlogger
from typing import Optional


class AWRILogger:
    """Centralized logging configuration."""
    
    def __init__(self, 
                 name: str = "awri",
                 log_dir: str = "logs",
                 log_level: str = "INFO",
                 enable_console: bool = True,
                 enable_file: bool = True,
                 enable_json: bool = True):
        """
        Initialize logging configuration.
        
        Args:
            name: Logger name
            log_dir: Directory for log files
            log_level: Minimum log level
            enable_console: Enable console output
            enable_file: Enable file output
            enable_json: Enable JSON formatted logs
        """
        self.name = name
        self.log_dir = Path(log_dir)
        self.log_level = getattr(logging, log_level.upper(), logging.INFO)
        self.enable_console = enable_console
        self.enable_file = enable_file
        self.enable_json = enable_json
        
        # Create log directory
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure root logger
        self.logger = logging.getLogger(name)
        self.logger.setLevel(self.log_level)
        self.logger.handlers = []  # Clear existing handlers
        
        # Add handlers
        if enable_console:
            self._add_console_handler()
        if enable_file:
            self._add_file_handler()
        if enable_json:
            self._add_json_handler()
    
    def _add_console_handler(self):
        """Add colored console handler."""
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.log_level)
        
        # Colored formatter
        format_str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        
        # Add colors if terminal supports it
        if sys.stdout.isatty():
            try:
                from rich.logging import RichHandler
                console_handler = RichHandler(
                    rich_tracebacks=True,
                    tracebacks_show_locals=True
                )
                format_str = "%(message)s"
            except ImportError:
                pass
        
        formatter = logging.Formatter(format_str)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
    
    def _add_file_handler(self):
        """Add rotating file handler."""
        log_file = self.log_dir / f"{self.name}.log"
        
        # Rotating file handler (10MB per file, keep 10 files)
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=10,
            encoding='utf-8'
        )
        file_handler.setLevel(self.log_level)
        
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - "
            "%(filename)s:%(lineno)d - %(funcName)s() - %(message)s"
        )
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
    
    def _add_json_handler(self):
        """Add JSON formatted file handler for structured logging."""
        json_file = self.log_dir / f"{self.name}.json"
        
        json_handler = logging.handlers.RotatingFileHandler(
            json_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=10,
            encoding='utf-8'
        )
        json_handler.setLevel(self.log_level)
        
        # JSON formatter
        json_formatter = jsonlogger.JsonFormatter(
            fmt="%(asctime)s %(name)s %(levelname)s %(filename)s "
                "%(lineno)d %(funcName)s %(message)s",
            rename_fields={
                'asctime': 'timestamp',
                'levelname': 'level',
                'filename': 'file',
                'lineno': 'line',
                'funcName': 'function'
            }
        )
        json_handler.setFormatter(json_formatter)
        self.logger.addHandler(json_handler)
    
    def add_sentry_handler(self, dsn: str):
        """Add Sentry error tracking handler."""
        try:
            import sentry_sdk
            from sentry_sdk.integrations.logging import LoggingIntegration
            
            sentry_logging = LoggingIntegration(
                level=logging.INFO,
                event_level=logging.ERROR
            )
            
            sentry_sdk.init(
                dsn=dsn,
                integrations=[sentry_logging],
                traces_sample_rate=0.1,
                profiles_sample_rate=0.1,
            )
            
            self.logger.info("Sentry error tracking enabled")
        except ImportError:
            self.logger.warning("Sentry SDK not installed, skipping error tracking")
        except Exception as e:
            self.logger.error(f"Failed to initialize Sentry: {e}")
    
    def get_logger(self, module_name: Optional[str] = None) -> logging.Logger:
        """
        Get a logger instance.
        
        Args:
            module_name: Optional module name for child logger
            
        Returns:
            Logger instance
        """
        if module_name:
            return self.logger.getChild(module_name)
        return self.logger


# Performance logging decorator
def log_performance(logger: logging.Logger):
    """Decorator to log function performance."""
    import time
    import functools
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            logger.debug(f"Starting {func.__name__}")
            try:
                result = func(*args, **kwargs)
                elapsed_time = time.time() - start_time
                logger.info(
                    f"Completed {func.__name__} in {elapsed_time:.3f}s"
                )
                return result
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(
                    f"Failed {func.__name__} after {elapsed_time:.3f}s: {e}",
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


# Audit logging functions
def log_data_change(logger: logging.Logger, 
                   table: str,
                   record_id: int,
                   action: str,
                   user: str,
                   old_values: dict = None,
                   new_values: dict = None):
    """
    Log data changes for audit trail.
    
    Args:
        logger: Logger instance
        table: Table name
        record_id: Record ID
        action: Action type (INSERT, UPDATE, DELETE)
        user: Username making the change
        old_values: Previous values (for UPDATE)
        new_values: New values
    """
    audit_entry = {
        'audit_type': 'data_change',
        'table': table,
        'record_id': record_id,
        'action': action,
        'user': user,
        'old_values': old_values,
        'new_values': new_values
    }
    
    logger.info(f"Data change: {action} on {table}:{record_id} by {user}",
               extra={'audit': audit_entry})


def log_security_event(logger: logging.Logger,
                       event_type: str,
                       user: str,
                       ip_address: str,
                       details: dict = None):
    """
    Log security events.
    
    Args:
        logger: Logger instance
        event_type: Type of security event
        user: Username involved
        ip_address: Source IP address
        details: Additional details
    """
    security_entry = {
        'audit_type': 'security',
        'event_type': event_type,
        'user': user,
        'ip_address': ip_address,
        'details': details
    }
    
    level = logging.WARNING
    if event_type in ['failed_login', 'unauthorized_access']:
        level = logging.ERROR
    
    logger.log(level, f"Security event: {event_type} for {user} from {ip_address}",
              extra={'security': security_entry})


# Default logger configuration
def setup_logging(app_name: str = "awri-processing",
                 log_dir: str = None,
                 log_level: str = None) -> AWRILogger:
    """
    Setup default logging configuration.
    
    Args:
        app_name: Application name for logs
        log_dir: Log directory path
        log_level: Minimum log level
        
    Returns:
        Configured AWRILogger instance
    """
    # Get from environment or use defaults
    log_dir = log_dir or os.getenv('LOG_DIR', 'logs')
    log_level = log_level or os.getenv('LOG_LEVEL', 'INFO')
    sentry_dsn = os.getenv('SENTRY_DSN')
    
    # Create logger
    awri_logger = AWRILogger(
        name=app_name,
        log_dir=log_dir,
        log_level=log_level
    )
    
    # Add Sentry if configured
    if sentry_dsn:
        awri_logger.add_sentry_handler(sentry_dsn)
    
    # Configure third-party loggers
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    
    return awri_logger


# Example usage
if __name__ == "__main__":
    # Setup logging
    logger_config = setup_logging()
    logger = logger_config.get_logger("example")
    
    # Test different log levels
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    
    # Test audit logging
    log_data_change(
        logger,
        table="wwii.casualties_1946",
        record_id=123,
        action="UPDATE",
        user="admin",
        old_values={'name': 'John Doe'},
        new_values={'name': 'John Smith'}
    )
    
    # Test security logging
    log_security_event(
        logger,
        event_type="failed_login",
        user="unknown",
        ip_address="192.168.1.1",
        details={'attempts': 3}
    )