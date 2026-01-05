"""
Simple Event Grid Webhook - Minimal implementation for testing
Receives Event Grid events and processes them without polling
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv
from flask import Flask, request, jsonify

# Load environment variables
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Import services
from consumer_service.config.settings import AppSettings
from consumer_service.services.blob_service import BlobService
from consumer_service.services.database_service import DatabaseService
from consumer_service.services.config_service import ConfigService
from consumer_service.models.event import EventGridEvent, BlobCreatedEvent

# Initialize Flask app
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Global services
blob_service = None
database_service = None
config_service = None

# Statistics
stats = {
    'events_received': 0,
    'blobs_processed': 0,
    'rows_inserted': 0,
    'errors': 0,
    'start_time': datetime.now().isoformat()
}


def initialize_services():
    """Initialize all services"""
    global blob_service, database_service, config_service
    
    try:
        logger.info("Initializing services...")
        config_service = ConfigService()
        blob_service = BlobService()
        database_service = DatabaseService()
        logger.info("✅ All services initialized successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to initialize services: {e}", exc_info=True)
        return False


def process_blob_event(blob_event: BlobCreatedEvent) -> Dict[str, Any]:
    """
    Process a blob created event
    
    Args:
        blob_event: BlobCreatedEvent from Event Grid
        
    Returns:
        dict: Processing result
    """
    try:
        logger.info(f"Event: Blob '{blob_event.blob_name}' uploaded to '{blob_event.container_name}'")
        
        # Get configuration for this container
        path_config = config_service.get_path_config(blob_event.container_name)
        
        if not path_config:
            logger.warning(f"⚠️  No configuration found for container: {blob_event.container_name}")
            return {'success': False, 'reason': 'No configuration'}
        
        table_name = path_config.get('table_name')
        schema_mapping = path_config.get('schema_mapping', {})
        
        logger.info(f"Target: {table_name}")
        
        # Download and parse CSV
        logger.info(f"Downloading blob: {blob_event.blob_url}")
        rows = blob_service.process_blob(blob_event.blob_url)
        
        if not rows:
            logger.warning("⚠️  Blob contains no data")
            return {'success': True, 'reason': 'No data', 'rows': 0}
        
        logger.info(f"Processing {len(rows)} rows for {table_name}")
        
        # Insert into database
        inserted = database_service.insert_rows(table_name, rows, schema_mapping)
        
        logger.info(f"✅ Inserted {inserted}/{len(rows)} rows into {table_name}")
        
        stats['rows_inserted'] += inserted
        stats['blobs_processed'] += 1
        
        return {
            'success': True,
            'blob': blob_event.blob_name,
            'container': blob_event.container_name,
            'table': table_name,
            'rows_inserted': inserted,
            'total_rows': len(rows)
        }
        
    except Exception as e:
        logger.error(f"❌ Error processing blob event: {e}", exc_info=True)
        stats['errors'] += 1
        return {
            'success': False,
            'error': str(e),
            'blob': blob_event.blob_name if blob_event else 'unknown'
        }


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Event Grid Webhook Consumer',
        'timestamp': datetime.now().isoformat()
    }), 200


@app.route('/webhook/eventgrid', methods=['POST'])
def webhook_handler():
    """
    Azure Event Grid webhook endpoint
    
    Handles:
    1. SubscriptionValidationEvent - Event Grid subscription validation
    2. BlobCreatedEvent - Blob storage events
    """
    try:
        events = request.get_json() or []
        
        if not events:
            logger.warning("⚠️  Received empty event list")
            return jsonify({'error': 'No events provided'}), 400
        
        # Ensure events is a list
        if not isinstance(events, list):
            events = [events]
        
        logger.info(f"Received {len(events)} event(s)")
        stats['events_received'] += len(events)
        
        results = []
        
        for event in events:
            # Handle subscription validation
            if event.get('eventType') == 'Microsoft.EventGrid.SubscriptionValidationEvent':
                validation_code = event.get('data', {}).get('validationCode')
                logger.info(f"[VALIDATION] Responding with validation code: {validation_code}")
                return jsonify({'validationResponse': validation_code}), 200
            
            # Process blob created events
            if event.get('eventType') == 'Microsoft.Storage.BlobCreated':
                try:
                    # Parse event
                    event_obj = EventGridEvent.from_dict(event)
                    blob_event = BlobCreatedEvent.from_event_grid(event_obj)
                    
                    if blob_event:
                        result = process_blob_event(blob_event)
                        results.append(result)
                    else:
                        logger.warning("⚠️  Failed to extract blob information from event")
                        results.append({'success': False, 'reason': 'Invalid blob event'})
                        
                except Exception as e:
                    logger.error(f"❌ Error parsing event: {e}", exc_info=True)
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
        logger.error(f"❌ Webhook error: {e}", exc_info=True)
        stats['errors'] += 1
        return jsonify({'error': str(e)}), 500


@app.route('/stats', methods=['GET'])
def get_stats():
    """Get service statistics"""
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
            'webhook': f'http://localhost:8000/webhook/eventgrid',
            'health': f'http://localhost:8000/health',
            'stats': f'http://localhost:8000/stats'
        },
        'configuration': AppSettings.to_dict()
    }), 200


def print_header():
    """Print startup header"""
    print("\n" + "=" * 80)
    print("EVENT GRID WEBHOOK CONSUMER SERVICE")
    print("=" * 80)
    print("Listening for Azure Event Grid events...")
    print("No polling - pure event-driven architecture")
    print("=" * 80 + "\n")


def print_endpoints():
    """Print endpoint information"""
    print("\n" + "=" * 80)
    print("WEBHOOK ENDPOINTS")
    print("=" * 80)
    print("Health Check:     http://localhost:8000/health")
    print("Event Grid:       http://localhost:8000/webhook/eventgrid")
    print("Statistics:       http://localhost:8000/stats")
    print("Service Info:     http://localhost:8000/info")
    print("=" * 80)
    print("\nAzure Event Grid Configuration:")
    print("-" * 80)
    print("1. Go to Azure Portal > Storage Account")
    print("2. Create Event Subscription for 'BlobCreated' events")
    print("3. Endpoint Type: Web Hook")
    print("4. Endpoint URL: https://<your-ngrok-url>/webhook/eventgrid")
    print("5. Event Types: Microsoft.Storage.BlobCreated")
    print("\nFor local testing with ngrok:")
    print("  ngrok http 8000 --region in")
    print("=" * 80 + "\n")


def main():
    """Main entry point"""
    print_header()
    
    try:
        # Initialize services
        if not initialize_services():
            logger.error("Failed to initialize services")
            return 1
        
        print_endpoints()
        
        # Run Flask server
        logger.info("Starting Flask server on http://0.0.0.0:8000")
        logger.info("Press Ctrl+C to stop\n")
        
        try:
            app.run(
                host='0.0.0.0',
                port=8000,
                debug=False,
                use_reloader=False,
                threaded=True
            )
        except KeyboardInterrupt:
            print("\n\nShutting down gracefully...")
            logger.info("Service stopped")
        
        return 0
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
