"""
Configuration Service - Load and manage navigator.json configuration
Implements Singleton pattern for single configuration instance
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from ..config.logger import logger
from ..utils.errors import ConfigurationError


class ConfigService:
    """Service to load and manage configuration from navigator.json"""
    
    _instance: Optional['ConfigService'] = None
    _config: Optional[Dict[str, Any]] = None
    
    def __new__(cls) -> 'ConfigService':
        """Singleton pattern - ensure only one instance"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize configuration service"""
        if self._config is None:
            self.load_config()
    
    def load_config(self) -> None:
        """
        Load navigator.json configuration
        
        Raises:
            ConfigurationError: If configuration file not found or invalid
        """
        from ..config.settings import AppSettings
        
        config_path = AppSettings.PROJECT_ROOT / AppSettings.NAVIGATOR_CONFIG_PATH
        
        logger.info(f"Loading configuration from: {config_path}")
        
        if not config_path.exists():
            raise ConfigurationError(f"Configuration file not found: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = json.load(f)
            
            logger.info(f"✅ Configuration loaded successfully")
            logger.debug(f"Config version: {self._config.get('version', 'unknown')}")
            
        except json.JSONDecodeError as e:
            raise ConfigurationError(f"Invalid JSON in configuration file: {str(e)}")
        except Exception as e:
            raise ConfigurationError(f"Failed to load configuration: {str(e)}")
    
    def get_config(self) -> Dict[str, Any]:
        """
        Get entire configuration
        
        Returns:
            dict: Configuration dictionary
        """
        return self._config or {}
    
    def get_path_config(self, blob_container: str, blob_name: str = '') -> Optional[Dict[str, Any]]:
        """
        Get path configuration for specific blob container and blob path
        Optimized: Direct O(1) lookup using container > folder_path hierarchy
        
        Args:
            blob_container: Container name (e.g., 'marketdata')
            blob_name: Blob path including folders (e.g., 'sales/filename.csv')
            
        Returns:
            dict: Path configuration or None if not found
        """
        paths = self._config.get('paths', {})
        
        # Level 1: Get container (O(1) dict lookup)
        container_config = paths.get(blob_container)
        if not container_config:
            logger.warning(f"No configuration found for container: {blob_container}")
            return None
        
        # Level 2: Find matching folder config with support for nested folders
        path_config = self._find_matching_folder_config(container_config, blob_name)
        
        if not path_config:
            logger.warning(
                f"No configuration found for container '{blob_container}' with blob path '{blob_name}'"
            )
            return None
        
        # Check if configuration is enabled
        if not path_config.get('enabled', True):
            logger.warning(
                f"Configuration for {blob_container}/{blob_name} is disabled"
            )
            return None
        
        matched_folder = path_config.get('_matched_folder_path', 'unknown')
        logger.debug(
            f"Found config: container='{blob_container}', folder='{matched_folder}', "
            f"table={path_config.get('table_name')}"
        )
        
        # Remove internal tracking field before returning
        config_copy = {k: v for k, v in path_config.items() if not k.startswith('_')}
        return config_copy
    
    def _find_matching_folder_config(
        self,
        container_config: Dict[str, Any],
        blob_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Find matching folder configuration for blob path
        Strategy: Try exact match first, then fall back to parent folders
        Example: For 'sales/extra/personal/file.csv':
        1. Try 'sales/extra/personal/'
        2. Try 'sales/extra/'
        3. Try 'sales/'
        
        Args:
            container_config: Container's folder configurations
            blob_name: Full blob path (e.g., 'sales/extra/personal/filename.csv')
            
        Returns:
            dict: Matching folder configuration with _matched_folder_path or None
        """
        if not blob_name:
            return None
        
        # Get all possible folder paths from blob_name
        possible_paths = self._get_all_possible_folder_paths(blob_name)
        
        # Try exact matches first (longest path first = most specific)
        for folder_path in sorted(possible_paths, key=len, reverse=True):
            if folder_path in container_config:
                config = container_config[folder_path].copy()
                config['_matched_folder_path'] = folder_path
                logger.debug(f"Matched exact folder path: {folder_path}")
                return config
        
        return None
    
    def _get_all_possible_folder_paths(self, blob_name: str) -> list:
        """
        Generate all possible folder paths from blob_name
        Example: 'sales/extra/personal/file.csv' generates:
        ['sales/extra/personal/', 'sales/extra/', 'sales/']
        
        Args:
            blob_name: Full blob path
            
        Returns:
            list: All possible folder paths
        """
        if not blob_name or '/' not in blob_name:
            return []
        
        paths = []
        parts = blob_name.split('/')
        
        # Generate all folder combinations
        # For ['sales', 'extra', 'personal', 'file.csv']
        # Generate: ['sales/extra/personal/', 'sales/extra/', 'sales/']
        for i in range(len(parts) - 1, 0, -1):
            folder_path = '/'.join(parts[:i]) + '/'
            paths.append(folder_path)
        
        return paths
    
    def get_database_config(self, db_key: str) -> Optional[Dict[str, Any]]:
        """
        Get database configuration by key
        
        Args:
            db_key: Database key (e.g., 'mohit', 'mayank')
            
        Returns:
            dict: Database configuration or None if not found
        """
        databases = self._config.get('databases', {})
        return databases.get(db_key)
    
    def get_schema_mapping(self, blob_container: str, blob_name: str = '') -> Optional[Dict[str, str]]:
        """
        Get schema mapping (CSV columns → DB columns) for container/folder
        
        Args:
            blob_container: Container name
            blob_name: Blob path (used to determine folder)
            
        Returns:
            dict: Column mapping dictionary {csv_col: db_col}
        """
        path_config = self.get_path_config(blob_container, blob_name)
        
        if not path_config:
            return None
        
        return path_config.get('schema_mapping', {})
    
    def get_table_name(self, blob_container: str, blob_name: str = '') -> Optional[str]:
        """
        Get target database table for container/folder
        
        Args:
            blob_container: Container name
            blob_name: Blob path (used to determine folder)
            
        Returns:
            str: Table name (e.g., 'dbo.sales_data') or None
        """
        path_config = self.get_path_config(blob_container, blob_name)
        
        if not path_config:
            return None
        
        return path_config.get('table_name')

