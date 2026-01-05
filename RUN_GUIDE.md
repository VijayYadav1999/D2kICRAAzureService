# Event-Driven Blob Consumer & Producer Service - Run Guide

Complete end-to-end data pipeline: Producer → Azure Blob Storage → Event Grid Webhooks → Consumer → SQL Database

## Prerequisites

- Python 3.8+
- Azure Storage Account
- SQL Server Database
- ngrok (for local webhook testing)

## Setup

### 1. Environment Variables

Create a `.env` file in the root directory:

```env
# Azure Storage
AZURE_BLOB_CONNECTION_STRING=DefaultEndpointsProtocol=https;AccountName=...;AccountKey=...;EndpointSuffix=core.windows.net

# SQL Database
DB_SERVER=your-server.database.windows.net
DB_NAME=your-database
DB_USER=your-username
DB_PASSWORD=your-password
```

### 2. Install Dependencies

```bash
# Consumer service
cd consumer_service
pip install -r requirements.txt

# Producer service
cd ../producer_service
pip install -r requirements.txt
```

## Running the Services

### Terminal 1: Start ngrok Tunnel (for webhook exposure)

```bash
ngrok http 5000
```

**Output:** You'll see a public URL like `https://abc123.ngrok-free.dev` - copy this for Event Grid configuration

### Terminal 2: Start Consumer Service

```bash
cd consumer_service
python main.py
```

**Expected Output:**
- `Listening on http://localhost:5000`
- `Webhook endpoint: http://localhost:5000/webhook/eventgrid`
- `Waiting for Azure Event Grid events...`

### Terminal 3: Start Producer Service

```bash
cd producer_service
python main.py --continuous --interval 5
```

**Expected Output:**
- `Uploaded: sales_data_*.csv -> sales-container`
- `Uploaded: customer_data_*.csv -> customer-container`
- `Webhook notified for sales_data_*.csv`
- `Webhook notified for customer_data_*.csv`

## Verify Data Flow

### Consumer Service Output (Look for these lines):
```
✅ Received 1 event(s)
✅ Processing blob: sales_data_*.csv
✅ Blob downloaded successfully (XXX bytes)
✅ Parsed 5 rows from CSV
✅ Inserted 5/5 rows into dbo.sales_data
```

### Check Database

```sql
-- Verify data was inserted
SELECT COUNT(*) FROM dbo.sales_data;      -- Should show 5 rows
SELECT COUNT(*) FROM dbo.customers;       -- Should show 5 rows
```

## System Endpoints

While running:
- **Health Check:** `http://localhost:5000/health`
- **Webhook Endpoint:** `http://localhost:5000/webhook/eventgrid`
- **Statistics:** `http://localhost:5000/stats`
- **Service Info:** `http://localhost:5000/info`

## Configuration

### Data Mapping (navigator.json)

Maps blob containers to database tables with column transformations:

```json
{
  "sales-container": {
    "table": "dbo.sales_data",
    "schema_mapping": { ... }
  },
  "customer-container": {
    "table": "dbo.customers",
    "schema_mapping": { ... }
  }
}
```

## Architecture

**Producer Service:**
- Generates sample CSV data (sales & customer records)
- Uploads to Azure Blob Storage
- Sends webhook notifications to consumer

**Consumer Service:**
- Flask webhook server listening on port 5000
- Receives event notifications from producer
- Downloads CSV files from blob URLs
- Parses and transforms data using schema mapping
- Inserts data into SQL Server database

**Data Flow:**
```
Producer → Blob Storage → Webhook Notification → Consumer → DB Insert
```

## Troubleshooting

### "Connection refused on port 5000"
- Ensure consumer service is running in Terminal 2

### "Failed to download blob"
- Check blob URL format and Azure credentials in `.env`

### "Database insertion failed"
- Verify SQL Server credentials and table schema match `navigator.json`

### "Webhook endpoint not accessible"
- Make sure ngrok tunnel is active and URL is configured in Event Grid

## Stopping Services

Press `Ctrl+C` in each terminal to stop the services gracefully.

---

**Status:** ✅ All services operational - Full end-to-end pipeline working
