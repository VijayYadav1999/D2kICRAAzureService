# Consumer Service - Architecture & Data Flow

## 🎯 Core Principle
**Everything comes from `navigator.json`** - No hardcoded `.env` database configs!

---

## 📋 Event Processing Flow

```
Event arrives from Event Grid
    ↓
Extract container & blob name
    ↓
Look up in navigator.json (container > folder_path)
    ↓
Get path configuration:
  - table_name
  - schema_mapping
  - database (key: "mohit" or "mayank")
    ↓
Get database configuration using the key:
  - server
  - database name
  - driver
  - credentials
    ↓
Download CSV from blob storage
    ↓
Parse CSV to rows
    ↓
Validate schema (columns match mapping)
    ↓
Validate row data (missing/empty values)
    ↓
Insert valid rows to the correct database
```

---

## 📁 navigator.json Structure

```json
{
  "paths": {
    "marketdata": {           // Container name (Level 1)
      "sales/": {            // Folder path (Level 2)
        "name": "sales_data",
        "database": "mohit",  // ⭐ Database key to use
        "table_name": "dbo.sales_data",
        "schema_mapping": {...}
      },
      "customers/": {
        "name": "customer_data",
        "database": "mayank", // ⭐ Different database!
        "table_name": "dbo.customers",
        "schema_mapping": {...}
      }
    }
  },
  "databases": {             // All database configs here
    "mohit": {
      "server": "VIJAYPC\\SQLEXPRESS",
      "database": "dbemarketing",
      "driver": "ODBC Driver 17 for SQL Server",
      "trusted_connection": true,
      "encrypt": false,
      "trust_server_certificate": true
    },
    "mayank": {
      "server": "VIJAYPC\\SQLEXPRESS",
      "database": "dbemarketing",
      "driver": "ODBC Driver 17 for SQL Server",
      "trusted_connection": true,
      "encrypt": false,
      "trust_server_certificate": true
    }
  }
}
```

---

## 🔄 Service Interactions

### 1. **ConfigService**
- Loads navigator.json once (Singleton)
- Provides `get_path_config(container, blob_name)` → Returns path config + database key
- Provides `get_database_config(db_key)` → Returns database connection details

### 2. **EventService** (Orchestrator)
```python
def _process_blob_for_container(blob_event, path_config):
    # 1. Extract database key from path_config
    database_key = path_config.get('database')  # "mohit" or "mayank"
    
    # 2. Get database config from navigator
    db_config = self.config_service.get_database_config(database_key)
    
    # 3. Validate schema
    self.schema_validator.validate_csv_columns(rows, schema_mapping)
    
    # 4. Validate row data
    valid_rows = self.schema_validator.validate_all_rows(rows, schema_mapping)
    
    # 5. Insert to correct database
    self.database_service.insert_rows(
        table_name,
        valid_rows,
        schema_mapping,
        db_config  # ⭐ Dynamic config from navigator
    )
```

### 3. **DatabaseService**
- Accepts `db_config` parameter (from navigator.json)
- Builds connection string dynamically
- Supports multiple databases without hardcoding

### 4. **SchemaValidator**
- Validates CSV columns exist in schema_mapping
- Checks for missing/empty values
- Supports advanced type & rule-based validation

---

## ✅ Benefits

| Before | After |
|--------|-------|
| ❌ Database config in `.env` (hardcoded) | ✅ Database config in `navigator.json` |
| ❌ Only one DB possible | ✅ Multiple DBs per container |
| ❌ No schema validation | ✅ Full schema + data validation |
| ❌ All rows or nothing | ✅ Filter invalid rows, insert valid ones |
| ❌ Tight coupling | ✅ Fully dynamic & configurable |

---

## 🚀 Adding a New Data Source

Just add to navigator.json:

```json
"marketdata": {
  "sales/": {...},
  "customers/": {...},
  "reports/": {              // NEW!
    "name": "reports_data",
    "database": "vikram",    // NEW database key
    "table_name": "dbo.reports",
    "schema_mapping": {...}
  }
}
```

And in databases section:
```json
"databases": {
  "vikram": {                // NEW!
    "server": "OTHER_SERVER\\SQLEXPRESS",
    "database": "reporting_db",
    "driver": "ODBC Driver 17 for SQL Server",
    "trusted_connection": true,
    "encrypt": false,
    "trust_server_certificate": true
  }
}
```

**That's it!** No code changes needed! 🎉
