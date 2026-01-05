"""
Database Service - Handle SQL Server database operations
Provides connection management and data insertion with schema mapping
Supports dynamic database configuration from navigator.json
"""

import pyodbc
from typing import List, Dict, Any, Optional
from ..config.logger import logger
from ..utils.errors import DatabaseError
from ..utils.decorators import log_execution_time, handle_exceptions


class DatabaseService:
    """Service to handle SQL Server database operations"""
    
    def __init__(self):
        """Initialize database service"""
        logger.debug("DatabaseService initialized")
    
    def _build_connection_string(self, db_config: Dict[str, Any]) -> str:
        """
        Build connection string from database configuration
        
        Args:
            db_config: Database configuration from navigator.json
                      {
                          "server": "VIJAYPC\\SQLEXPRESS",
                          "database": "dbemarketing",
                          "driver": "ODBC Driver 17 for SQL Server",
                          "trusted_connection": true,
                          "encrypt": false,
                          "trust_server_certificate": true
                      }
        
        Returns:
            str: ODBC connection string
            
        Raises:
            DatabaseError: If required config fields are missing
        """
        required_fields = ['server', 'database', 'driver']
        missing_fields = [field for field in required_fields if field not in db_config]
        
        if missing_fields:
            error_msg = f"Database config missing required fields: {', '.join(missing_fields)}"
            logger.error(error_msg)
            raise DatabaseError(error_msg)
        
        server = db_config.get('server')
        database = db_config.get('database')
        driver = db_config.get('driver')
        trusted_connection = db_config.get('trusted_connection', True)
        encrypt = db_config.get('encrypt', False)
        trust_server_certificate = db_config.get('trust_server_certificate', False)
        
        # Build connection string
        connection_parts = [
            f'Driver={{{driver}}}',
            f'Server={server}',
            f'Database={database}'
        ]
        
        if trusted_connection:
            connection_parts.append('Trusted_Connection=yes')
        
        # ODBC uses 'yes'/'no' for Encrypt, not 'true'/'false'
        encrypt_value = 'yes' if encrypt else 'no'
        trust_cert_value = 'yes' if trust_server_certificate else 'no'
        
        connection_parts.append(f'Encrypt={encrypt_value}')
        connection_parts.append(f'TrustServerCertificate={trust_cert_value}')
        
        connection_string = ';'.join(connection_parts)
        logger.debug(f"Connection string built for server={server}, database={database}")
        
        return connection_string
    
    @log_execution_time
    @handle_exceptions
    def get_connection(self, db_config: Dict[str, Any]) -> pyodbc.Connection:
        """
        Get database connection using navigator config
        
        Args:
            db_config: Database configuration from navigator.json
        
        Returns:
            pyodbc.Connection: Database connection
            
        Raises:
            DatabaseError: If connection fails
        """
        try:
            connection_string = self._build_connection_string(db_config)
            logger.debug(f"Establishing connection to {db_config.get('server')}/{db_config.get('database')}")
            
            connection = pyodbc.connect(connection_string, autocommit=True)
            logger.debug("✅ Database connection established")
            
            return connection
            
        except Exception as e:
            error_msg = f"Failed to connect to database: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise DatabaseError(error_msg) from e
    
    @log_execution_time
    def insert_rows(
        self,
        table_name: str,
        rows: List[Dict[str, Any]],
        schema_mapping: Dict[str, str],
        db_config: Dict[str, Any]
    ) -> int:
        """
        Insert rows into database table with column mapping
        
        Args:
            table_name: Target table name (e.g., 'dbo.sales_data')
            rows: List of row dictionaries from CSV
            schema_mapping: Mapping of CSV columns to DB columns
                           {csv_column: db_column}
            db_config: Database configuration from navigator.json
        
        Returns:
            int: Number of rows inserted
            
        Raises:
            DatabaseError: If insertion fails
        """
        if not rows:
            logger.warning("No rows to insert")
            return 0
        
        try:
            connection = self.get_connection(db_config)
            cursor = connection.cursor()
            
            inserted_count = 0
            
            for row_num, row in enumerate(rows, 1):
                try:
                    # Map CSV columns to DB columns
                    mapped_values = self._map_row_values(row, schema_mapping)
                    
                    if not mapped_values:
                        logger.warning(f"Row {row_num}: No mappable columns found")
                        continue
                    
                    # Build INSERT statement
                    sql = self._build_insert_statement(table_name, mapped_values)
                    
                    # Execute INSERT
                    cursor.execute(sql, list(mapped_values.values()))
                    inserted_count += 1
                    
                    logger.debug(f"Row {row_num}: Inserted into {table_name}")
                    
                except Exception as e:
                    logger.error(
                        f"Row {row_num}: Failed to insert - {str(e)}",
                        exc_info=True
                    )
                    # Continue with next row instead of failing entire batch
                    continue
            
            cursor.close()
            connection.close()
            
            logger.info(
                f"✅ Inserted {inserted_count}/{len(rows)} rows into {table_name}"
            )
            
            return inserted_count
            
        except Exception as e:
            error_msg = f"Database insertion failed for {table_name}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise DatabaseError(error_msg) from e
    
    @staticmethod
    def _map_row_values(
        row: Dict[str, Any],
        schema_mapping: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Map CSV row columns to database columns using schema mapping
        
        Args:
            row: CSV row as dictionary
            schema_mapping: {csv_column: db_column}
            
        Returns:
            dict: Mapped values {db_column: value}
        """
        mapped_values = {}
        
        for csv_col, db_col in schema_mapping.items():
            if csv_col in row:
                value = row[csv_col]
                # Convert empty strings to None for NULL insertion
                mapped_values[db_col] = value if value else None
        
        return mapped_values
    
    @staticmethod
    def _build_insert_statement(
        table_name: str,
        mapped_values: Dict[str, Any]
    ) -> str:
        """
        Build parameterized INSERT statement
        
        Args:
            table_name: Target table
            mapped_values: {column: value}
            
        Returns:
            str: INSERT SQL statement with placeholders
        """
        columns = list(mapped_values.keys())
        placeholders = ','.join(['?' for _ in columns])
        columns_str = ','.join(columns)
        
        sql = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders})"
        
        return sql
