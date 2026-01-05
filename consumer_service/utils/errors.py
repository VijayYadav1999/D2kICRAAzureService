"""
Custom Exception Classes - Define service-specific exceptions
Provides clear error handling and diagnostics
"""


class ConsumerServiceError(Exception):
    """Base exception for consumer service errors"""
    pass


class BlobProcessingError(ConsumerServiceError):
    """Raised when blob download or processing fails"""
    pass


class DatabaseError(ConsumerServiceError):
    """Raised when database operation fails"""
    pass


class ConfigurationError(ConsumerServiceError):
    """Raised when configuration is invalid"""
    pass


class EventValidationError(ConsumerServiceError):
    """Raised when event validation fails"""
    pass


class SchemaValidationError(ConsumerServiceError):
    """Raised when CSV schema validation fails"""
    pass

