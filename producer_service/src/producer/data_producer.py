"""
Data Producer - Generates sample CSV data and uploads to Blob Storage.
"""

import csv
import io
from datetime import datetime, timedelta
from typing import Dict, List, Any
from src.utils.logger import get_logger
from src.utils.blob_manager import ProducerBlobManager

logger = get_logger(__name__)


class DataProducer:
    """Generate and produce sample CSV data to blob storage."""
    
    def __init__(self, blob_manager: ProducerBlobManager):
        """
        Initialize Data Producer.
        
        Args:
            blob_manager: Blob Storage manager instance
        """
        self.blob_manager = blob_manager
        self.stats = {
            'files_generated': 0,
            'files_uploaded': 0,
            'records_generated': 0,
            'errors': 0
        }
    
    def generate_sales_data(self, num_records: int = 5) -> str:
        """
        Generate sample sales CSV data.
        
        Args:
            num_records: Number of records to generate
            
        Returns:
            CSV content as string
        """
        sales_records = []
        
        products = [
            ('Laptop', 50000, 'Electronics', 3),
            ('Mouse', 500, 'Electronics', 20),
            ('Keyboard', 2000, 'Electronics', 15),
            ('Monitor', 15000, 'Electronics', 4),
            ('Headphones', 3000, 'Electronics', 25),
            ('Desk Chair', 8000, 'Furniture', 2),
            ('Desk Lamp', 1500, 'Furniture', 10),
            ('USB Cable', 300, 'Electronics', 50),
            ('External HDD', 4000, 'Electronics', 8),
            ('Webcam', 2500, 'Electronics', 12)
        ]
        
        regions = ['North', 'South', 'East', 'West', 'Central']
        
        for i in range(1, num_records + 1):
            product, price, category, qty = products[i % len(products)]
            
            sales_records.append({
                'id': str(i),
                'product': product,
                'quantity': str(qty),
                'price': str(price),
                'category': category,
                'region': regions[i % len(regions)],
                'date': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'),
                'amount': str(price * qty)
            })
        
        # Create CSV content
        output = io.StringIO()
        fieldnames = ['id', 'product', 'quantity', 'price', 'category', 'region', 'date', 'amount']
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        
        writer.writeheader()
        writer.writerows(sales_records)
        
        csv_content = output.getvalue()
        output.close()
        
        self.stats['records_generated'] += len(sales_records)
        return csv_content
    
    def generate_customer_data(self, num_records: int = 5) -> str:
        """
        Generate sample customers CSV data.
        
        Args:
            num_records: Number of records to generate
            
        Returns:
            CSV content as string
        """
        customer_records = []
        
        customer_names = [
            ('Rajesh Kumar', 'rajesh@example.com', '9876543210'),
            ('Priya Sharma', 'priya@example.com', '9765432101'),
            ('Amit Patel', 'amit@example.com', '9654321012'),
            ('Neha Singh', 'neha@example.com', '9543210123'),
            ('Vikram Rao', 'vikram@example.com', '9432101234'),
            ('Anjali Gupta', 'anjali@example.com', '9321012345'),
            ('Rohan Verma', 'rohan@example.com', '9210123456'),
            ('Sneha Joshi', 'sneha@example.com', '9109234567'),
            ('Arjun Nair', 'arjun@example.com', '9098345678'),
            ('Divya Menon', 'divya@example.com', '9087456789')
        ]
        
        cities = ['Delhi', 'Mumbai', 'Bangalore', 'Pune', 'Hyderabad', 'Chennai', 'Kolkata', 'Ahmedabad']
        statuses = ['Active', 'Inactive', 'Suspended']
        
        for i in range(1, num_records + 1):
            name, email, phone = customer_names[i % len(customer_names)]
            
            customer_records.append({
                'id': str(i),
                'name': f"{name}_{i}",
                'email': f"customer{i}@example.com",
                'phone': phone,
                'city': cities[i % len(cities)],
                'country': 'India',
                'signup_date': (datetime.now() - timedelta(days=30-i)).strftime('%Y-%m-%d'),
                'status': statuses[i % len(statuses)]
            })
        
        # Create CSV content
        output = io.StringIO()
        fieldnames = ['id', 'name', 'email', 'phone', 'city', 'country', 'signup_date', 'status']
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        
        writer.writeheader()
        writer.writerows(customer_records)
        
        csv_content = output.getvalue()
        output.close()
        
        self.stats['records_generated'] += len(customer_records)
        return csv_content
    
    def produce_data(self, num_records: int = 5) -> Dict[str, Any]:
        """
        Generate and upload sample data to blob storage.
        
        Args:
            num_records: Number of records per file
            
        Returns:
            Production result dictionary
        """
        results = {
            'success': True,
            'uploaded_files': [],
            'errors': [],
            'summary': {
                'total_files': 0,
                'total_records': 0
            }
        }
        
        try:
            # Generate and upload sales data
            logger.info(f"Generating {num_records} sales records...")
            sales_csv = self.generate_sales_data(num_records)
            sales_filename = f"sales_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            sales_blob_path = f"sales/{sales_filename}"  # Nested path inside container
            
            if self.blob_manager.upload_blob(
                container_name='marketdata',
                blob_name=sales_blob_path,
                data=sales_csv.encode('utf-8')
            ):
                self.stats['files_uploaded'] += 1
                self.stats['files_generated'] += 1
                results['uploaded_files'].append({
                    'filename': sales_filename,
                    'container': 'sales-container',
                    'records': num_records,
                    'size_bytes': len(sales_csv.encode('utf-8'))
                })
                logger.info(f"Sales file: {sales_filename} ({num_records} records)")
            else:
                error_msg = f"Failed to upload sales file: {sales_filename}"
                logger.error(error_msg)
                results['errors'].append(error_msg)
                results['success'] = False
                self.stats['errors'] += 1
            
            # Generate and upload customer data
            logger.info(f"Generating {num_records} customer records...")
            customer_csv = self.generate_customer_data(num_records)
            customer_filename = f"customer_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            customer_blob_path = f"customers/{customer_filename}"  # Nested path inside container
            
            if self.blob_manager.upload_blob(
                container_name='marketdata',
                blob_name=customer_blob_path,
                data=customer_csv.encode('utf-8')
            ):
                self.stats['files_uploaded'] += 1
                self.stats['files_generated'] += 1
                results['uploaded_files'].append({
                    'filename': customer_filename,
                    'container': 'customer-container',
                    'records': num_records,
                    'size_bytes': len(customer_csv.encode('utf-8'))
                })
                logger.info(f"Customer file: {customer_filename} ({num_records} records)")
            else:
                error_msg = f"Failed to upload customer file: {customer_filename}"
                logger.error(error_msg)
                results['errors'].append(error_msg)
                results['success'] = False
                self.stats['errors'] += 1
            
            # Summary
            results['summary']['total_files'] = len(results['uploaded_files'])
            results['summary']['total_records'] = num_records * len(results['uploaded_files'])
            
            return results
            
        except Exception as e:
            error_msg = f"Error during data production: {str(e)}"
            logger.error(error_msg)
            self.stats['errors'] += 1
            return {
                'success': False,
                'uploaded_files': [],
                'errors': [error_msg],
                'summary': {
                    'total_files': 0,
                    'total_records': 0
                }
            }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get producer statistics."""
        return self.stats.copy()
