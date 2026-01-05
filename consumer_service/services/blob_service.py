"""
Blob Service - Handle Azure Blob Storage operations
Provides downloading and parsing of CSV files from blob containers
"""

import csv
import io
from typing import List, Dict, Any
from urllib.parse import urlparse
from azure.storage.blob import BlobServiceClient, BlobClient
from azure.identity import DefaultAzureCredential
from ..config.logger import logger
from ..config.settings import AppSettings
from ..utils.errors import BlobProcessingError
from ..utils.decorators import log_execution_time, retry


class BlobService:
    """Service to handle Azure Blob Storage operations"""
    
    def __init__(self):
        """Initialize blob service with connection string"""
        self.connection_string = AppSettings.BLOB_STORAGE_CONNECTION_STRING
        self.blob_service_client = BlobServiceClient.from_connection_string(
            self.connection_string
        )
        logger.debug("BlobService initialized")
    
    @log_execution_time
    @retry(max_attempts=3, delay=2.0)
    def download_blob_as_text(self, blob_url: str) -> str:
        """
        Download blob content as text
        
        Args:
            blob_url: Full URL of the blob
            
        Returns:
            str: Blob content as text
            
        Raises:
            BlobProcessingError: If download fails
        """
        try:
            logger.info(f"Downloading blob: {blob_url}")
            
            # Parse blob URL to extract container and blob name
            parsed_url = urlparse(blob_url)
            path_parts = parsed_url.path.strip('/').split('/', 1)
            
            if len(path_parts) != 2:
                raise ValueError(f"Invalid blob URL format: {blob_url}")
            
            container_name = path_parts[0]
            blob_name = path_parts[1]
            
            # Get the blob client using container and blob name
            blob_client = self.blob_service_client.get_blob_client(
                container=container_name,
                blob=blob_name
            )
            
            download_stream = blob_client.download_blob()
            content = download_stream.readall().decode('utf-8')
            
            logger.info(f"✅ Blob downloaded successfully ({len(content)} bytes)")
            return content
            
        except Exception as e:
            error_msg = f"Failed to download blob '{blob_url}': {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise BlobProcessingError(error_msg) from e
    
    @log_execution_time
    def parse_csv_content(self, csv_content: str) -> List[Dict[str, Any]]:
        """
        Parse CSV content into list of dictionaries
        
        Args:
            csv_content: CSV file content as string
            
        Returns:
            list: List of row dictionaries
            
        Raises:
            BlobProcessingError: If parsing fails
        """
        try:
            logger.info("Parsing CSV content")
            
            # Use StringIO to read CSV content
            csv_reader = csv.DictReader(io.StringIO(csv_content))
            
            if csv_reader.fieldnames is None:
                raise ValueError("CSV has no header row")
            
            rows = list(csv_reader)
            logger.info(f"✅ Parsed {len(rows)} rows from CSV")
            
            return rows
            
        except Exception as e:
            error_msg = f"Failed to parse CSV content: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise BlobProcessingError(error_msg) from e
    
    @log_execution_time
    def process_blob(self, blob_url: str) -> List[Dict[str, Any]]:
        """
        Download and parse blob in one operation
        
        Args:
            blob_url: Full URL of the blob
            
        Returns:
            list: Parsed CSV rows
            
        Raises:
            BlobProcessingError: If operation fails
        """
        csv_content = self.download_blob_as_text(blob_url)
        return self.parse_csv_content(csv_content)
