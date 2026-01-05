"""
Schema Validator Service - Validate CSV data against schema mapping
Ensures CSV columns match database schema before insertion
"""

from typing import List, Dict, Any, Tuple
from ..config.logger import logger
from ..utils.errors import SchemaValidationError


class SchemaValidator:
    """Service to validate CSV data against schema mapping"""
    
    def __init__(self):
        """Initialize schema validator"""
        logger.debug("SchemaValidator initialized")
    
    def validate_csv_columns(
        self,
        csv_rows: List[Dict[str, Any]],
        schema_mapping: Dict[str, str]
    ) -> Tuple[bool, str]:
        """
        Validate that CSV columns match schema mapping
        
        Args:
            csv_rows: List of row dictionaries from CSV
            schema_mapping: Mapping of CSV columns to DB columns
                           {csv_column: db_column}
        
        Returns:
            tuple: (is_valid: bool, message: str)
        """
        if not csv_rows:
            error_msg = "CSV has no data rows"
            logger.warning(error_msg)
            return False, error_msg
        
        # Get CSV columns from first row
        csv_columns = set(csv_rows[0].keys())
        required_csv_columns = set(schema_mapping.keys())
        
        # Check if all required columns exist in CSV
        missing_columns = required_csv_columns - csv_columns
        if missing_columns:
            error_msg = (
                f"Missing required columns in CSV: {', '.join(sorted(missing_columns))}. "
                f"Expected: {', '.join(sorted(required_csv_columns))}"
            )
            logger.error(error_msg)
            return False, error_msg
        
        # Check for extra columns in CSV (optional warning)
        extra_columns = csv_columns - required_csv_columns
        if extra_columns:
            logger.warning(
                f"Extra columns in CSV (will be ignored): {', '.join(sorted(extra_columns))}"
            )
        
        logger.debug(f"✅ CSV columns validation passed")
        return True, "CSV columns validation passed"
    
    def validate_row_data(
        self,
        row: Dict[str, Any],
        schema_mapping: Dict[str, str],
        allow_empty_values: bool = False
    ) -> Tuple[bool, str]:
        """
        Validate individual row data
        
        Args:
            row: Row dictionary from CSV
            schema_mapping: Mapping of CSV columns to DB columns
            allow_empty_values: Whether to allow empty string values
        
        Returns:
            tuple: (is_valid: bool, message: str)
        """
        missing_values = []
        
        for csv_col in schema_mapping.keys():
            value = row.get(csv_col)
            
            # Check for missing/None values
            if value is None:
                missing_values.append(csv_col)
                continue
            
            # Check for empty strings (if not allowed)
            if not allow_empty_values and isinstance(value, str) and value.strip() == '':
                missing_values.append(f"{csv_col} (empty)")
        
        if missing_values:
            error_msg = f"Row has missing/empty values in columns: {', '.join(missing_values)}"
            logger.warning(error_msg)
            return False, error_msg
        
        return True, "Row data validation passed"
    
    def validate_all_rows(
        self,
        csv_rows: List[Dict[str, Any]],
        schema_mapping: Dict[str, str],
        allow_empty_values: bool = False,
        stop_on_first_error: bool = False
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Validate all rows and separate valid from invalid rows
        
        Args:
            csv_rows: List of row dictionaries
            schema_mapping: Schema mapping configuration
            allow_empty_values: Whether to allow empty values
            stop_on_first_error: Stop validation on first error
        
        Returns:
            tuple: (valid_rows: list, invalid_rows: list)
        """
        valid_rows = []
        invalid_rows = []
        
        for row_num, row in enumerate(csv_rows, 1):
            is_valid, message = self.validate_row_data(
                row,
                schema_mapping,
                allow_empty_values
            )
            
            if is_valid:
                valid_rows.append(row)
            else:
                invalid_row = {
                    'row_number': row_num,
                    'data': row,
                    'error': message
                }
                invalid_rows.append(invalid_row)
                
                if stop_on_first_error:
                    logger.error(f"Stopping validation on first error at row {row_num}")
                    break
        
        logger.info(
            f"Row validation: {len(valid_rows)} valid, {len(invalid_rows)} invalid "
            f"out of {len(csv_rows)} total rows"
        )
        
        return valid_rows, invalid_rows
    
    def validate_column_values(
        self,
        csv_rows: List[Dict[str, Any]],
        column_rules: Dict[str, Dict[str, Any]]
    ) -> Tuple[bool, List[str]]:
        """
        Validate column values against custom rules
        
        Example rules:
        {
            'email': {'type': 'email'},
            'age': {'type': 'int', 'min': 0, 'max': 150},
            'status': {'allowed_values': ['active', 'inactive']},
            'date': {'type': 'date', 'format': '%Y-%m-%d'}
        }
        
        Args:
            csv_rows: List of row dictionaries
            column_rules: Validation rules per column
        
        Returns:
            tuple: (is_valid: bool, errors: list)
        """
        errors = []
        
        for row_num, row in enumerate(csv_rows, 1):
            for column, rules in column_rules.items():
                if column not in row:
                    continue
                
                value = row[column]
                
                # Type validation
                if 'type' in rules:
                    validation_result = self._validate_type(value, rules['type'])
                    if not validation_result:
                        errors.append(
                            f"Row {row_num}: Column '{column}' has invalid type. "
                            f"Expected {rules['type']}, got '{value}'"
                        )
                
                # Allowed values validation
                if 'allowed_values' in rules:
                    if value not in rules['allowed_values']:
                        errors.append(
                            f"Row {row_num}: Column '{column}' has invalid value '{value}'. "
                            f"Allowed: {rules['allowed_values']}"
                        )
                
                # Min/Max validation
                if 'min' in rules:
                    try:
                        if float(value) < rules['min']:
                            errors.append(
                                f"Row {row_num}: Column '{column}' value {value} is below minimum {rules['min']}"
                            )
                    except (ValueError, TypeError):
                        pass  # Type validation will catch this
                
                if 'max' in rules:
                    try:
                        if float(value) > rules['max']:
                            errors.append(
                                f"Row {row_num}: Column '{column}' value {value} exceeds maximum {rules['max']}"
                            )
                    except (ValueError, TypeError):
                        pass
        
        if errors:
            logger.error(f"Column value validation failed with {len(errors)} errors")
            return False, errors
        
        logger.debug(f"✅ Column value validation passed for {len(csv_rows)} rows")
        return True, []
    
    def _validate_type(self, value: Any, type_name: str) -> bool:
        """
        Validate value against type
        
        Args:
            value: Value to validate
            type_name: Type name ('int', 'float', 'str', 'bool', 'email')
        
        Returns:
            bool: Is valid type
        """
        if value is None or value == '':
            return False
        
        if type_name == 'int':
            try:
                int(value)
                return True
            except (ValueError, TypeError):
                return False
        
        elif type_name == 'float':
            try:
                float(value)
                return True
            except (ValueError, TypeError):
                return False
        
        elif type_name == 'str':
            return isinstance(value, str)
        
        elif type_name == 'bool':
            return value.lower() in ['true', 'false', 'yes', 'no', '0', '1'] if isinstance(value, str) else isinstance(value, bool)
        
        elif type_name == 'email':
            # Simple email validation
            return isinstance(value, str) and '@' in value and '.' in value.split('@')[1]
        
        return True
