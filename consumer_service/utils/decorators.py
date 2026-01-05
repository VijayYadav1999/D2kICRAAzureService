"""
Custom Decorators - Cross-cutting concerns for functions
Provides logging, error handling, and performance monitoring
"""

import functools
import time
from typing import Callable, Any
from ..config.logger import logger


def log_execution_time(func: Callable) -> Callable:
    """
    Decorator to log function execution time
    
    Usage:
        @log_execution_time
        def my_function():
            ...
    """
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.time()
        logger.debug(f"Starting: {func.__name__}")
        
        try:
            result = func(*args, **kwargs)
            elapsed = time.time() - start_time
            logger.debug(f"Completed: {func.__name__} in {elapsed:.2f}s")
            return result
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"Failed: {func.__name__} after {elapsed:.2f}s - {str(e)}")
            raise
    
    return wrapper


def handle_exceptions(func: Callable) -> Callable:
    """
    Decorator to handle exceptions in functions
    Logs and re-raises with context
    
    Usage:
        @handle_exceptions
        def my_function():
            ...
    """
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(
                f"Exception in {func.__name__}: {str(e)}",
                exc_info=True
            )
            raise
    
    return wrapper


def retry(max_attempts: int = 3, delay: float = 1.0) -> Callable:
    """
    Decorator to retry function on failure
    
    Args:
        max_attempts: Maximum retry attempts
        delay: Delay between retries in seconds
        
    Usage:
        @retry(max_attempts=3, delay=1.0)
        def my_function():
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            attempt = 0
            last_exception = None
            
            while attempt < max_attempts:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    attempt += 1
                    last_exception = e
                    
                    if attempt < max_attempts:
                        logger.warning(
                            f"{func.__name__} attempt {attempt} failed, "
                            f"retrying in {delay}s..."
                        )
                        time.sleep(delay)
                    else:
                        logger.error(
                            f"{func.__name__} failed after {max_attempts} attempts"
                        )
            
            if last_exception:
                raise last_exception
        
        return wrapper
    return decorator
