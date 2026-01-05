"""
Application Settings - Loads configuration from environment variables
Follows 12-factor app methodology for production deployment
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class AppSettings:
    """Central configuration class for all application settings"""

    # ============================================================================
    # Azure Blob Storage Configuration
    # ============================================================================
    
    BLOB_STORAGE_CONNECTION_STRING: str = os.getenv(
        "BLOB_STORAGE_CONNECTION_STRING",
        ""
    )
    
    if not BLOB_STORAGE_CONNECTION_STRING:
        raise ValueError(
            "BLOB_STORAGE_CONNECTION_STRING not found in .env file. "
            "Please configure Azure credentials."
        )

    # ============================================================================
    # Database Configuration
    # ============================================================================
    
    DB_SERVER: str = os.getenv("DB_SERVER", "")
    DB_NAME: str = os.getenv("DB_NAME", "")
    DB_DRIVER: str = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    
    # Optional: SQL Authentication (if not using Windows Authentication)
    DB_USERNAME: str = os.getenv("DB_USERNAME", "")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    
    # ============================================================================
    # Application Configuration
    # ============================================================================
    
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Service Configuration
    SERVICE_NAME: str = "Consumer Service"
    SERVICE_PORT: int = int(os.getenv("SERVICE_PORT", "8000"))
    SERVICE_HOST: str = os.getenv("SERVICE_HOST", "0.0.0.0")
    DEBUG_MODE: bool = ENVIRONMENT == "development"
    
    # ============================================================================
    # File Paths Configuration
    # ============================================================================
    
    PROJECT_ROOT: Path = Path(__file__).parent.parent.parent
    NAVIGATOR_CONFIG_PATH: str = os.getenv(
        "NAVIGATOR_CONFIG_PATH",
        "configuration_files/navigator.json"
    )
    LOGS_PATH: Path = PROJECT_ROOT / "consumer_service" / "logs"
    
    # Ensure logs directory exists
    LOGS_PATH.mkdir(parents=True, exist_ok=True)

    # ============================================================================
    # Class Methods for Validation and Usage
    # ============================================================================
    
    @classmethod
    def validate(cls) -> None:
        """Validate critical configuration settings"""
        errors = []
        
        if not cls.BLOB_STORAGE_CONNECTION_STRING:
            errors.append("BLOB_STORAGE_CONNECTION_STRING is required")
        
        # Note: DB_SERVER and DB_NAME are no longer required here
        # They are loaded dynamically from navigator.json per event
        
        if errors:
            error_msg = "\n".join(f"  ❌ {error}" for error in errors)
            raise ValueError(f"Configuration validation failed:\n{error_msg}")
    
    @classmethod
    def get_db_connection_string(cls) -> str:
        """
        Build database connection string based on authentication method
        
        Returns:
            str: Connection string for SQL Server
        """
        if cls.DB_USERNAME and cls.DB_PASSWORD:
            # SQL Authentication
            return (
                f"Driver={{{cls.DB_DRIVER}}};"
                f"Server={cls.DB_SERVER};"
                f"Database={cls.DB_NAME};"
                f"UID={cls.DB_USERNAME};"
                f"PWD={cls.DB_PASSWORD};"
                f"Encrypt=yes;TrustServerCertificate=no;"
            )
        else:
            # Windows Authentication (Trusted Connection)
            return (
                f"Driver={{{cls.DB_DRIVER}}};"
                f"Server={cls.DB_SERVER};"
                f"Database={cls.DB_NAME};"
                f"Trusted_Connection=yes;"
                f"Encrypt=no;"
                f"TrustServerCertificate=yes;"
            )
    
    @classmethod
    def to_dict(cls) -> dict:
        """Return configuration as dictionary (excluding sensitive data)"""
        return {
            "service_name": cls.SERVICE_NAME,
            "environment": cls.ENVIRONMENT,
            "log_level": cls.LOG_LEVEL,
            "service_port": cls.SERVICE_PORT,
            "db_server": cls.DB_SERVER,
            "db_name": cls.DB_NAME,
            "navigator_config": cls.NAVIGATOR_CONFIG_PATH,
        }


# Validate configuration on module load
try:
    AppSettings.validate()
except ValueError as e:
    print(f"⚠️  WARNING: {e}")
