"""
Azure Blob Storage Manager for Producer Service.
Handles uploading CSV files to blob storage.
"""

from typing import Optional, Dict, Any
from azure.storage.blob import BlobServiceClient
from src.utils.logger import get_logger
from src.utils.config_loader import ProducerConfigLoader

logger = get_logger(__name__)


class ProducerBlobManager:
    """Manages Azure Blob Storage connections for producer."""
    
    def __init__(self, config_loader: ProducerConfigLoader):
        """
        Initialize Blob Storage Manager.
        
        Args:
            config_loader: Configuration loader with blob storage credentials
        """
        self.config_loader = config_loader
        self.blob_service_client = self._initialize_client()
    
    def _initialize_client(self) -> Optional[BlobServiceClient]:
        """Initialize Azure Blob Service Client."""
        try:
            # Validate configuration first
            if not self.config_loader.validate_blob_config():
                return None
            
            config = self.config_loader.get_blob_storage_config()
            connection_string = config.get('connection_string')
            
            client = BlobServiceClient.from_connection_string(connection_string)
            logger.info("Blob Storage Client initialized successfully")
            return client
        
        except Exception as e:
            logger.error(f"Error initializing Blob Storage Client: {e}")
            return False
    
    def upload_blob(self, container_name: str, blob_name: str, data: bytes) -> bool:
        """
        Upload data to blob storage.
        
        Args:
            container_name: Name of the container
            blob_name: Name of the blob
            data: Binary data to upload
            
        Returns:
            True if successful, False otherwise
        """
        if not self.blob_service_client:
            logger.error("Blob Storage Client not initialized")
            return False
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=container_name,
                blob=blob_name
            )
            
            blob_client.upload_blob(data, overwrite=True)
            logger.info(f"Uploaded: {blob_name} -> {container_name}")
            
            return True
        
        except Exception as e:
            logger.error(f"Error uploading blob '{blob_name}': {e}")
            return False
    
    def close(self) -> None:
        """Close blob service client."""
        try:
            if self.blob_service_client:
                self.blob_service_client.close()
                logger.info("Blob Storage Client closed")
        except Exception as e:
            logger.error(f"Error closing Blob Storage Client: {e}")
    
    def __del__(self):
        """Cleanup on object deletion."""
        self.close()
