"""
Configuration loader for Producer Service.
Loads blob storage configuration from environment variables.
"""

import os
from typing import Dict, Optional
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ProducerConfigLoader:
    """Configuration loader for Producer Service."""
    
    def __init__(self):
        """Initialize configuration loader."""
        self.blob_config = self._load_blob_config()
    
    def _load_blob_config(self) -> Dict[str, str]:
        """Load blob storage configuration from environment."""
        return {
            'connection_string': os.getenv('BLOB_STORAGE_CONNECTION_STRING', ''),
        }
    
    def get_blob_storage_config(self) -> Dict[str, str]:
        """
        Get Azure Blob Storage configuration.
        
        Returns:
            Dictionary with blob storage credentials
        """
        return self.blob_config
    
    def validate_blob_config(self) -> bool:
        """
        Validate blob storage configuration.
        
        Returns:
            True if configuration is valid, False otherwise
        """
        connection_string = self.blob_config.get('connection_string', '').strip()
        
        if not connection_string:
            logger.error("Blob storage connection string not configured in .env")
            return False
        
        if 'AccountName' not in connection_string:
            logger.error("Invalid blob storage connection string format")
            return False
        
        return True
