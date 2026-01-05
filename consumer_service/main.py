"""
Event-Driven Blob Consumer Service
Uses Azure Event Grid webhooks for instant file processing
No polling - processes files as soon as they're uploaded
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from threading import Thread, Lock
import queue
import uuid

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables from .env
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Import services
from consumer_service.config.logger import logger
from consumer_service.config.settings import AppSettings
from consumer_service.services.blob_service import BlobService
from consumer_service.services.database_service import DatabaseService
from consumer_service.services.config_service import ConfigService
from consumer_service.services.schema_validator import SchemaValidator
from consumer_service.models.event import EventGridEvent, BlobCreatedEvent
from consumer_service.utils.errors import BlobProcessingError, DatabaseError, SchemaValidationError

# Flask app for webhook
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Thread safety
processing_lock = Lock()

# Global services
blob_service = None
database_service = None
config_service = None
schema_validator = None

# Statistics
stats = {
    'events_received': 0,
    'blobs_processed': 0,
    'rows_inserted': 0,
    'errors': 0,
    'start_time': datetime.now().isoformat()
}


class EventDrivenConsumerService:
    """
    Event-Driven Consumer Service using Azure Event Grid webhooks.
    Processes files instantly when they're uploaded to blob storage.
    No polling - pure event-driven architecture.
    """
    
    def __init__(self, webhook_port: int = 5000):
        """Initialize Event-Driven Consumer Service."""
        global blob_service, database_service, config_service, schema_validator
        
        self.webhook_port = webhook_port
        self.events_received = 0
        self.files_processed = 0
        self.processing_errors = 0
        self.start_time = datetime.now()
        
        # Initialize services
        config_service = ConfigService()
        blob_service = BlobService()
        database_service = DatabaseService()
        schema_validator = SchemaValidator()
        
        logger.info(f"Event-Driven Consumer Service initialized (webhook port: {self.webhook_port})")
    
    def process_blob_event(self, blob_event: BlobCreatedEvent) -> Dict[str, Any]:
        """Process a blob created event"""
        try:
            logger.info(f"Processing blob: {blob_event.blob_name} from {blob_event.container_name}")
            
            # Get configuration based on container and blob path
            path_config = config_service.get_path_config(blob_event.container_name, blob_event.blob_name)
            
            if not path_config:
                logger.warning(f"No config for container: {blob_event.container_name}, blob: {blob_event.blob_name}")
                return {'success': False, 'error': 'No configuration'}
            
            table_name = path_config.get('table_name')
            schema_mapping = path_config.get('schema_mapping', {})
            database_key = path_config.get('database')
            
            if not database_key:
                logger.warning(f"No database key in config for {blob_event.blob_name}")
                return {'success': False, 'error': 'No database key in configuration'}
            
            # Get database config from navigator
            db_config = config_service.get_database_config(database_key)
            if not db_config:
                logger.warning(f"No database config found for key: {database_key}")
                return {'success': False, 'error': f'Database config not found for {database_key}'}
            
            # Download and parse CSV
            rows = blob_service.process_blob(blob_event.blob_url)
            
            if not rows:
                logger.warning("No data in blob")
                return {'success': True, 'rows': 0}
            
            # Validate schema before insertion
            try:
                # Validate column structure
                is_valid, validation_msg = schema_validator.validate_csv_columns(rows, schema_mapping)
                if not is_valid:
                    logger.error(f"Column validation failed: {validation_msg}")
                    return {'success': False, 'error': f'Schema validation failed: {validation_msg}'}
                
                # Validate individual rows
                valid_rows, invalid_rows = schema_validator.validate_all_rows(rows, schema_mapping)
                
                if not valid_rows:
                    logger.error(f"All {len(invalid_rows)} rows failed validation")
                    return {
                        'success': False,
                        'error': 'All rows failed validation',
                        'invalid_rows': len(invalid_rows)
                    }
                
                if invalid_rows:
                    logger.warning(f"{len(invalid_rows)} rows failed validation, inserting {len(valid_rows)} valid rows")
                
            except Exception as e:
                logger.error(f"Schema validation error: {e}")
                return {'success': False, 'error': f'Schema validation failed: {str(e)}'}
            
            # Insert valid rows into database
            inserted = database_service.insert_rows(table_name, valid_rows, schema_mapping, db_config)
            
            self.files_processed += 1
            stats['rows_inserted'] += inserted
            stats['blobs_processed'] += 1
            
            logger.info(f"✅ Inserted {inserted} rows into {table_name}")
            
            return {
                'success': True,
                'blob': blob_event.blob_name,
                'table': table_name,
                'rows_inserted': inserted
            }
            
        except Exception as e:
            logger.error(f"Error processing blob: {e}", exc_info=True)
            self.processing_errors += 1
            stats['errors'] += 1
            return {'success': False, 'error': str(e)}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics."""
        uptime = (datetime.now() - self.start_time).total_seconds()
        return {
            'service_type': 'Event-Driven Webhook',
            'webhook_port': self.webhook_port,
            'events_received': self.events_received,
            'files_processed': self.files_processed,
            'processing_errors': self.processing_errors,
            'uptime_seconds': uptime,
            'start_time': self.start_time.isoformat()
        }
    
    def cleanup(self) -> None:
        """Cleanup resources."""
        try:
            logger.info("Event-Driven Consumer Service cleanup completed")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")


# Global service instance
service = None


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'service': 'Event-Driven Blob Consumer',
        'timestamp': datetime.now().isoformat()
    }), 200


@app.route('/webhook/eventgrid', methods=['POST'])
def handle_event_grid_webhook():
    """
    Azure Event Grid webhook endpoint
    Handles subscription validation and blob events
    """
    global service
    
    try:
        events = request.get_json() or []
        
        if not events:
            logger.warning("Received empty event list")
            return jsonify({'error': 'No events'}), 400
        
        if not isinstance(events, list):
            events = [events]
        
        logger.info(f"Received {len(events)} event(s)")
        logger.info(f"📧 Raw events:\n{json.dumps(events, indent=2)}")
        stats['events_received'] += len(events)
        
        results = []
        
        for event in events:
            # Handle subscription validation
            if event.get('eventType') == 'Microsoft.EventGrid.SubscriptionValidationEvent':
                validation_code = event.get('data', {}).get('validationCode')
                logger.info(f"[VALIDATION] Responding with code: {validation_code}")
                return jsonify({'validationResponse': validation_code}), 200
            
            # Process blob created events
            if event.get('eventType') == 'Microsoft.Storage.BlobCreated':
                try:
                    # Parse event
                    event_obj = EventGridEvent.from_dict(event)
                    blob_event = BlobCreatedEvent.from_event_grid(event_obj)
                    
                    if blob_event and service:
                        result = service.process_blob_event(blob_event)
                        results.append(result)
                        service.events_received += 1
                    else:
                        logger.warning("Failed to extract blob information from event")
                        results.append({'success': False, 'reason': 'Invalid blob event'})
                        
                except Exception as e:
                    logger.error(f"Error parsing event: {e}", exc_info=True)
                    stats['errors'] += 1
                    results.append({'success': False, 'error': str(e)})
            else:
                logger.debug(f"Ignoring event type: {event.get('eventType')}")
        
        return jsonify({
            'status': 'processed',
            'events_processed': len(results),
            'results': results
        }), 200
        
    except Exception as e:
        logger.error(f"Webhook error: {e}", exc_info=True)
        stats['errors'] += 1
        return jsonify({'error': str(e)}), 500


@app.route('/stats', methods=['GET'])
def get_stats():
    """Get service statistics"""
    global service
    
    if service:
        service_stats = service.get_stats()
        service_stats.update(stats)
        return jsonify(service_stats), 200
    
    return jsonify({
        **stats,
        'uptime_seconds': (datetime.now() - datetime.fromisoformat(stats['start_time'])).total_seconds()
    }), 200


@app.route('/info', methods=['GET'])
def get_info():
    """Get service information"""
    return jsonify({
        'service': 'Event Grid Webhook Consumer',
        'version': '1.0.0',
        'endpoints': {
            'webhook': 'http://localhost:5000/webhook/eventgrid',
            'health': 'http://localhost:5000/health',
            'stats': 'http://localhost:5000/stats'
        },
        'configuration': AppSettings.to_dict()
    }), 200


def print_header():
    """Print startup header."""
    print("\n" + "=" * 80)
    print("EVENT-DRIVEN BLOB CONSUMER SERVICE (Azure Event Grid Webhooks)")
    print("=" * 80)
    print("Listens for instant notifications when files are uploaded")
    print("No polling - pure event-driven architecture")
    print("Files are processed immediately upon arrival")
    print("=" * 80 + "\n")


def print_webhook_info(service_instance):
    """Print webhook configuration info."""
    print("=" * 80)
    print("WEBHOOK ENDPOINTS ACTIVE")
    print("=" * 80)
    print(f"Health Check:      http://localhost:{service_instance.webhook_port}/health")
    print(f"Event Grid:        http://localhost:{service_instance.webhook_port}/webhook/eventgrid")
    print(f"Statistics:        http://localhost:{service_instance.webhook_port}/stats")
    print(f"Service Info:      http://localhost:{service_instance.webhook_port}/info")
    print("=" * 80)
    print("\nAzure Event Grid Configuration:")
    print("-" * 80)
    print("1. Go to Azure Portal > Event Grid Topics (or use Blob Storage events)")
    print("2. Create event subscription for 'BlobCreated' events")
    print("3. Endpoint Type: Web Hook")
    print(f"4. Endpoint URL: http://<your-public-ip>:{service_instance.webhook_port}/webhook/eventgrid")
    print("5. Subscribe to: Microsoft.Storage.BlobCreated")
    print("\nFor local testing:")
    print("- Use ngrok to expose local service: ngrok http 5000")
    print("- Use that ngrok URL as Event Grid endpoint")
    print("=" * 80 + "\n")


def main():
    """Main entry point with event-driven webhook server."""
    global service
    
    try:
        print_header()
        
        # Initialize service
        webhook_port = int(os.getenv('WEBHOOK_PORT', '5000'))
        service = EventDrivenConsumerService(webhook_port=webhook_port)
        
        print(f"[SERVICE] Event-Driven Consumer initialized successfully\n")
        
        print_webhook_info(service)
        
        print("[WEBHOOK] Starting Flask webhook server...")
        print(f"[WEBHOOK] Listening on http://localhost:{webhook_port}")
        print("[WEBHOOK] Waiting for Azure Event Grid events...\n")
        print("Press Ctrl+C to stop the service\n")
        
        # Run Flask app
        try:
            app.run(
                host='0.0.0.0',
                port=webhook_port,
                debug=False,
                use_reloader=False,
                threaded=True
            )
        except KeyboardInterrupt:
            print("\n\n[SHUTDOWN] Stopping service gracefully...")
            service.cleanup()
            print("[SERVICE] Shutdown completed\n")
        except Exception as e:
            logger.error(f"Error running Flask app: {e}", exc_info=True)
            print(f"\n[ERROR] Flask error: {e}\n")
            service.cleanup()
            raise
        
        return 0
    
    except Exception as e:
        logger.error(f"Fatal error in Event-Driven Consumer Service: {e}", exc_info=True)
        print(f"\n[ERROR] Fatal error: {e}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
