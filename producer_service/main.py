"""
Data Producer Service - CLI Application
Generates sample CSV data and uploads to Azure Blob Storage.
Can run in single-shot or continuous mode.
"""

import os
import sys
import argparse
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables from .env
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

from src.utils.logger import get_logger
from src.utils.config_loader import ProducerConfigLoader
from src.utils.blob_manager import ProducerBlobManager
from src.producer.data_producer import DataProducer

logger = get_logger(__name__)


def print_header():
    """Print service header."""
    print("\n" + "=" * 80)
    print("  DATA PRODUCER SERVICE - Azure Blob Storage")
    print("  Generates sample CSV data and uploads to blob containers")
    print("=" * 80 + "\n")


def print_results(results: dict):
    """Print production results."""
    print("\n" + "=" * 80)
    print("  PRODUCTION RESULTS")
    print("=" * 80 + "\n")
    
    if results['success']:
        print("Production Status: SUCCESS\n")
    else:
        print("Production Status: FAILED\n")
    
    if results['uploaded_files']:
        print(f"Uploaded Files ({len(results['uploaded_files'])}):")
        for file_info in results['uploaded_files']:
            size_kb = file_info['size_bytes'] / 1024
            print(f"  - {file_info['filename']}")
            print(f"    Container: {file_info['container']}")
            print(f"    Records: {file_info['records']}")
            print(f"    Size: {size_kb:.2f} KB")
        print()
    
    if results['errors']:
        print(f"Errors ({len(results['errors'])}):")
        for error in results['errors']:
            print(f"  ERROR: {error}")
        print()
    
    summary = results['summary']
    print(f"Summary:")
    print(f"  Total Files Uploaded: {summary['total_files']}")
    print(f"  Total Records Generated: {summary['total_records']}")
    
    print("\n" + "=" * 80 + "\n")


def run_single_mode(producer, records):
    """Run in single-shot mode."""
    print(f"[MODE] Single-shot mode")
    print(f"[PRODUCER] Generating {records} records per file...\n")
    
    results = producer.produce_data(num_records=records)
    print_results(results)
    
    stats = producer.get_stats()
    print("Producer Statistics:")
    print(f"  Files Generated: {stats['files_generated']}")
    print(f"  Files Uploaded: {stats['files_uploaded']}")
    print(f"  Records Generated: {stats['records_generated']}")
    print(f"  Errors: {stats['errors']}\n")
    
    if results['success']:
        print("Data production completed successfully!")
        return 0
    else:
        print("Data production completed with errors")
        return 1


def run_continuous_mode(producer, records, interval):
    """Run in continuous mode - keeps generating files at regular intervals."""
    print(f"[MODE] Continuous mode")
    print(f"[CONFIG] Records per batch: {records}")
    print(f"[CONFIG] Interval: {interval} seconds")
    print(f"[STATUS] Starting continuous data production...")
    print(f"[INFO] Press Ctrl+C to stop\n")
    
    batch_count = 0
    total_files = 0
    total_records = 0
    
    try:
        while True:
            batch_count += 1
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"\n{'='*80}")
            print(f"[BATCH {batch_count}] {timestamp}")
            print(f"{'='*80}")
            print(f"Generating {records} records per file...\n")
            
            results = producer.produce_data(num_records=records)
            
            # Print brief results
            if results['success']:
                print(f"Batch {batch_count} completed successfully")
                print(f"  Files uploaded: {len(results['uploaded_files'])}")
                for file_info in results['uploaded_files']:
                    print(f"    - {file_info['filename']} ({file_info['records']} records)")
                total_files += len(results['uploaded_files'])
                total_records += results['summary']['total_records']
            else:
                print(f"Batch {batch_count} failed")
                for error in results['errors']:
                    print(f"  Error: {error}")
            
            # Show stats
            stats = producer.get_stats()
            print(f"\nCumulative Statistics:")
            print(f"  Total Batches: {batch_count}")
            print(f"  Total Files Uploaded: {total_files}")
            print(f"  Total Records Generated: {total_records}")
            
            # Wait before next batch
            print(f"\n[WAIT] Waiting {interval} seconds until next batch...")
            print(f"[HINT] Next batch will run at {(datetime.now().timestamp() + interval)}")
            
            time.sleep(interval)
    
    except KeyboardInterrupt:
        print(f"\n\n{'='*80}")
        print("[SHUTDOWN] Producer stopped by user (Ctrl+C)")
        print(f"{'='*80}")
        print(f"\nFinal Statistics:")
        print(f"  Total Batches Processed: {batch_count}")
        print(f"  Total Files Uploaded: {total_files}")
        print(f"  Total Records Generated: {total_records}")
        print(f"\nContinuous mode terminated gracefully\n")
        return 0
    
    except Exception as e:
        print(f"\nError in continuous mode: {e}")
        return 1


def main():
    """Main entry point for Data Producer."""
    
    parser = argparse.ArgumentParser(
        description='Data Producer Service - Generate and upload sample CSV data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                              # Single run - default 5 records
  python main.py --records 10                 # Single run - 10 records per file
  python main.py --continuous                 # Continuous mode - every 30 seconds
  python main.py --continuous --interval 60   # Continuous mode - every 60 seconds
  python main.py --continuous --records 10    # Continuous mode - 10 records per batch
        """
    )
    
    parser.add_argument(
        '--records',
        type=int,
        default=5,
        help='Number of records per CSV file (default: 5)'
    )
    
    parser.add_argument(
        '--continuous',
        action='store_true',
        help='Run in continuous mode (keeps generating files)'
    )
    
    parser.add_argument(
        '--interval',
        type=int,
        default=30,
        help='Interval in seconds between file generations in continuous mode (default: 30)'
    )
    
    args = parser.parse_args()
    
    try:
        print_header()
        
        # Initialize config loader
        print("[INIT] Loading configuration...")
        config_loader = ProducerConfigLoader()
        
        if not config_loader.validate_blob_config():
            print("\nConfiguration validation failed!")
            print("  Please check:")
            print("  • BLOB_STORAGE_CONNECTION_STRING in .env file")
            print("  • Azure Blob Storage account is accessible\n")
            return 1
        
        print("Configuration loaded successfully\n")
        
        # Initialize blob manager
        print("[INIT] Initializing Blob Storage Manager...")
        blob_manager = ProducerBlobManager(config_loader)
        
        if not blob_manager.blob_service_client:
            print("Failed to initialize Blob Storage Client")
            return 1
        
        print("Blob Storage Manager initialized\n")
        
        # Initialize producer
        print("[PRODUCER] Initializing Data Producer...")
        producer = DataProducer(blob_manager)
        print("Data Producer initialized\n")
        
        # Determine run mode
        if args.continuous:
            return run_continuous_mode(producer, args.records, args.interval)
        else:
            return run_single_mode(producer, args.records)
    
    except KeyboardInterrupt:
        print("\n\n[SHUTDOWN] Producer stopped by user")
        return 1
    
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print(f"\nFatal error: {e}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
