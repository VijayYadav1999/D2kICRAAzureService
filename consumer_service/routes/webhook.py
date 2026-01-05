"""
Webhook Routes - Handle Event Grid webhook requests
Implements Event Grid subscription validation and event processing
"""

from typing import Dict, Any, Tuple
from flask import Blueprint, request, jsonify
from ..config.logger import logger
from ..services.event_service import EventService
from ..utils.errors import ConsumerServiceError


def create_webhook_blueprint() -> Blueprint:
    """
    Create and configure webhook blueprint
    
    Returns:
        Blueprint: Flask blueprint with webhook routes
    """
    webhook_bp = Blueprint('webhook', __name__, url_prefix='/webhook')
    event_service = EventService()
    
    @webhook_bp.route('/eventgrid', methods=['POST'])
    def eventgrid_webhook() -> Tuple[Dict[str, Any], int]:
        """
        Event Grid webhook endpoint
        
        Handles:
        1. SubscriptionValidationEvent (Event Grid subscription validation)
        2. BlobCreatedEvent (Blob storage events)
        
        Returns:
            tuple: (response_dict, status_code)
        """
        try:
            events = request.get_json() or []
            
            if not events:
                logger.warning("Received empty event list")
                return {"error": "No events provided"}, 400
            
            logger.info(f"Received {len(events)} event(s)")
            
            # Handle Event Grid validation
            for event in events:
                if event.get('eventType') == 'Microsoft.EventGrid.SubscriptionValidationEvent':
                    validation_code = event.get('data', {}).get('validationCode')
                    logger.info("Processing subscription validation event")
                    return {
                        'validationResponse': validation_code
                    }, 200
            
            # Process all events
            stats = event_service.process_batch(events)
            
            response = {
                "status": "success",
                "processed": stats["processed"],
                "failed": stats["failed"]
            }
            
            # Return error code if any events failed
            status_code = 200 if stats["failed"] == 0 else 207
            
            return response, status_code
            
        except ConsumerServiceError as e:
            logger.error(f"Service error: {str(e)}", exc_info=True)
            return {"error": str(e)}, 500
        
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}", exc_info=True)
            return {"error": "Internal server error"}, 500
    
    @webhook_bp.route('/health', methods=['GET'])
    def health_check() -> Tuple[Dict[str, Any], int]:
        """
        Health check endpoint
        
        Returns:
            tuple: (response_dict, status_code)
        """
        return {
            "status": "healthy",
            "service": "Consumer Service"
        }, 200
    
    return webhook_bp
