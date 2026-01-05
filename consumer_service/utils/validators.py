"""
Input Validators - Validate incoming data
Ensures data integrity and prevents errors downstream
"""

from typing import Dict, Any, List
from .errors import EventValidationError


def validate_event_grid_event(event: Dict[str, Any]) -> bool:
    """
    Validate Event Grid event structure
    
    Args:
        event: Event dictionary to validate
        
    Returns:
        bool: True if valid, raises EventValidationError if invalid
        
    Raises:
        EventValidationError: If event is invalid
    """
    required_fields = ['id', 'eventType', 'subject', 'eventTime', 'data']
    
    for field in required_fields:
        if field not in event:
            raise EventValidationError(f"Missing required field: {field}")
    
    if not isinstance(event['data'], dict):
        raise EventValidationError("Event data must be a dictionary")
    
    return True


def validate_csv_row(row: Dict[str, Any], schema_mapping: Dict[str, str]) -> bool:
    """
    Validate CSV row data before database insertion
    
    Args:
        row: CSV row as dictionary
        schema_mapping: Column mapping configuration
        
    Returns:
        bool: True if valid
        
    Raises:
        EventValidationError: If validation fails
    """
    if not isinstance(row, dict):
        raise EventValidationError("Row must be a dictionary")
    
    if not schema_mapping:
        raise EventValidationError("Schema mapping is required")
    
    return True


def validate_blob_url(blob_url: str) -> bool:
    """
    Validate blob URL format
    
    Args:
        blob_url: URL to validate
        
    Returns:
        bool: True if valid
    """
    if not blob_url or not isinstance(blob_url, str):
        raise EventValidationError("Blob URL must be a non-empty string")
    
    if not blob_url.startswith("https://"):
        raise EventValidationError("Blob URL must be HTTPS")
    
    return True
