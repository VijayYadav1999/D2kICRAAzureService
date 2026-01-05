"""
Event Service - Handle Event Grid event processing
Orchestrates blob download, CSV parsing, schema validation, and database insertion
"""

from typing import List, Dict, Any
from ..config.logger import logger
from ..models.event import EventGridEvent, BlobCreatedEvent
from ..utils.errors import BlobProcessingError, DatabaseError, SchemaValidationError
from ..utils.decorators import log_execution_time, handle_exceptions
from .config_service import ConfigService
from .blob_service import BlobService
from .database_service import DatabaseService
from .schema_validator import SchemaValidator


class EventService:
    """
    Service to handle Event Grid events
    Implements event processing orchestration
    """
    
    def __init__(self):
        """Initialize event service with dependent services"""
        self.config_service = ConfigService()
        self.blob_service = BlobService()
        self.database_service = DatabaseService()
        self.schema_validator = SchemaValidator()
        logger.debug("EventService initialized")
    
    @log_execution_time
    @handle_exceptions
    def process_event(self, event_dict: Dict[str, Any]) -> bool:
        """
        Process a single Event Grid event
        
        Args:
            event_dict: Raw event dictionary from Event Grid
            
        Returns:
            bool: True if event processed successfully
            
        Raises:
            Exception: If critical processing error occurs
        """
        try:
            # Parse event
            event = EventGridEvent.from_dict(event_dict)
            logger.info(f"Processing event: {event.event_type}")
            
            # Check if it's a BlobCreated event
            if event.event_type != "Microsoft.Storage.BlobCreated":
                logger.debug(f"Ignoring non-BlobCreated event: {event.event_type}")
                return False
            
            # Extract blob information
            blob_event = BlobCreatedEvent.from_event_grid(event)
            if not blob_event:
                logger.warning("Failed to extract blob information from event")
                return False
            
            logger.info(f"Blob event: {blob_event.blob_name} in {blob_event.container_name}")
            
            # Get configuration for this container + folder path (O(1) lookup)
            path_config = self.config_service.get_path_config(
                blob_event.container_name,
                blob_event.blob_name
            )
            if not path_config:
                logger.warning(
                    f"No configuration found for container: {blob_event.container_name}, "
                    f"blob: {blob_event.blob_name}"
                )
                return False
            
            # Download and process blob
            self._process_blob_for_container(
                blob_event,
                path_config
            )
            
            logger.info(f"✅ Event processed successfully: {event.id}")
            return True
            
        except Exception as e:
            logger.error(f"Event processing failed: {str(e)}", exc_info=True)
            return False
    
    @log_execution_time
    def _process_blob_for_container(
        self,
        blob_event: BlobCreatedEvent,
        path_config: Dict[str, Any]
    ) -> None:
        """
        Process blob for specific container configuration
        
        Workflow:
        1. Download and parse CSV
        2. Validate schema (columns match mapping)
        3. Validate row data
        4. Get database config from navigator
        5. Insert valid rows to correct database
        
        Args:
            blob_event: Blob information
            path_config: Configuration for this blob container
            
        Raises:
            BlobProcessingError: If blob processing fails
            SchemaValidationError: If schema validation fails
            DatabaseError: If database insertion fails
        """
        # Get target table, schema mapping, and database key from path config
        table_name = path_config.get('table_name')
        schema_mapping = path_config.get('schema_mapping', {})
        database_key = path_config.get('database')
        
        logger.info(f"Target table: {table_name}")
        logger.info(f"Database key: {database_key}")
        logger.debug(f"Schema mapping keys: {list(schema_mapping.keys())}")
        
        # Get database configuration from navigator.json
        db_config = self.config_service.get_database_config(database_key)
        if not db_config:
            error_msg = f"Database configuration not found for key: {database_key}"
            logger.error(error_msg)
            raise DatabaseError(error_msg)
        
        logger.debug(f"Database server: {db_config.get('server')}, Database: {db_config.get('database')}")
        
        # Download and parse CSV
        logger.info(f"Downloading blob: {blob_event.blob_name}")
        rows = self.blob_service.process_blob(blob_event.blob_url)
        
        if not rows:
            logger.warning("Blob contains no data")
            return
        
        logger.info(f"Downloaded {len(rows)} rows from blob")
        
        # ===== SCHEMA VALIDATION =====
        # 1. Validate CSV columns match schema mapping
        is_valid, message = self.schema_validator.validate_csv_columns(rows, schema_mapping)
        if not is_valid:
            error_msg = f"Schema validation failed: {message}"
            logger.error(error_msg)
            raise SchemaValidationError(error_msg)
        
        logger.debug(f"✅ CSV columns validation passed")
        
        # 2. Validate row data (missing/empty values)
        valid_rows, invalid_rows = self.schema_validator.validate_all_rows(
            rows,
            schema_mapping,
            allow_empty_values=False,
            stop_on_first_error=False
        )
        
        if not valid_rows:
            error_msg = f"No valid rows found. All {len(invalid_rows)} rows have validation errors"
            logger.error(error_msg)
            raise SchemaValidationError(error_msg)
        
        if invalid_rows:
            logger.warning(
                f"Found {len(invalid_rows)} invalid rows out of {len(rows)} total. "
                f"Processing {len(valid_rows)} valid rows only."
            )
            # Log first few invalid rows for debugging
            for invalid_row in invalid_rows[:3]:
                logger.warning(
                    f"  Row {invalid_row['row_number']}: {invalid_row['error']}"
                )
        
        logger.info(f"Schema validation passed. Processing {len(valid_rows)} valid rows")
        
        # ===== DATABASE INSERTION =====
        inserted_count = self.database_service.insert_rows(
            table_name=table_name,
            rows=valid_rows,
            schema_mapping=schema_mapping,
            db_config=db_config
        )
        
        if inserted_count > 0:
            logger.info(
                f"✅ Successfully inserted {inserted_count} rows into "
                f"{db_config.get('server')}/{db_config.get('database')}.{table_name}"
            )
        else:
            logger.warning(f"No rows were inserted into {table_name}")
    
    @log_execution_time
    @handle_exceptions
    def process_batch(self, events: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Process batch of Event Grid events
        
        Args:
            events: List of event dictionaries
            
        Returns:
            dict: Statistics {processed: int, failed: int}
        """
        logger.info(f"Processing batch of {len(events)} events")
        
        stats = {"processed": 0, "failed": 0}
        
        for event in events:
            try:
                if self.process_event(event):
                    stats["processed"] += 1
                else:
                    stats["failed"] += 1
            except Exception as e:
                logger.error(f"Failed to process event: {str(e)}", exc_info=True)
                stats["failed"] += 1
        
        logger.info(
            f"Batch processing complete: "
            f"{stats['processed']} processed, {stats['failed']} failed"
        )
        
        return stats
