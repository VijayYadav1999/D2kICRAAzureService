"""
Event Models - Define Event Grid event structures
Provides type hints and validation for incoming events
"""

from dataclasses import dataclass
from typing import Optional, Any, Dict
from datetime import datetime


@dataclass
class EventGridEvent:
    """Base Event Grid event model"""
    
    id: str
    event_type: str
    subject: str
    event_time: datetime
    data: Dict[str, Any]
    
    @staticmethod
    def from_dict(event_dict: dict) -> 'EventGridEvent':
        """Parse Event Grid event from dictionary"""
        event_time_str = event_dict.get('eventTime')
        
        # Handle None or missing eventTime
        if event_time_str:
            event_time = datetime.fromisoformat(
                event_time_str.replace('Z', '+00:00')
            )
        else:
            # Use current time if eventTime is missing
            event_time = datetime.utcnow()
        
        return EventGridEvent(
            id=event_dict.get('id', ''),
            event_type=event_dict.get('eventType', ''),
            subject=event_dict.get('subject', ''),
            event_time=event_time,
            data=event_dict.get('data', {})
        )


@dataclass
class BlobCreatedEvent:
    """Blob Storage Created event model"""
    
    blob_url: str
    blob_name: str
    container_name: str
    
    @staticmethod
    def from_event_grid(event: EventGridEvent) -> Optional['BlobCreatedEvent']:
        """Extract blob information from Event Grid event"""
        
        # Only process BlobCreated events
        if event.event_type != "Microsoft.Storage.BlobCreated":
            return None
        
        data = event.data
        blob_url = data.get('url', '')
        
        if not blob_url:
            return None
        
        # Parse blob name and container from URL
        # URL format: https://accountname.blob.core.windows.net/container-name/blob-path/file-name
        # For nested paths: https://accountname.blob.core.windows.net/marketdata/sales/sales_data_20260103.csv
        parts = blob_url.split('/')
        
        try:
            # The container is always the first path component after the domain
            # Everything after the container is the blob path (including folders)
            if len(parts) < 4:  # https: + // + domain + at least one path
                return None
                
            container_name = parts[3]  # First path component after domain (e.g., 'marketdata')
            blob_name = '/'.join(parts[4:])  # Everything else is the blob path (e.g., 'sales/filename.csv')
            
            return BlobCreatedEvent(
                blob_url=blob_url,
                blob_name=blob_name,
                container_name=container_name
            )
        except (IndexError, ValueError):
            return None
