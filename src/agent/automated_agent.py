"""
Automated Agent for SMART_INGESTION_GEMINI

This module implements a fully automated agent that can perform the complete ingestion 
workflow without user intervention, given a directory with data files and SIFs.
"""

import os
import logging
import json
import time
import traceback
from typing import List, Dict, Optional
from datetime import datetime
from config import settings
from src.utils.sif_manager import SifManager
from src.generators.conformity_analyzer import ConformityAnalyzer
from src.utils.data_cleaner import DataCleaner
from src.utils.gcs_utils import upload_to_gcs, check_gcs_file_exists, test_gcs_connectivity
from src.utils.composer_manager import ComposerManager
from src.utils.bigquery_manager import BigQueryManager
from src.utils.file_utils import get_final_data_path, get_metadata_path
from src.utils.state_manager import save_last_run, load_last_run

logger = logging.getLogger(__name__)

class AutomatedIngestionAgent:
    """
    Automated agent that orchestrates the complete ingestion workflow.
    
    This agent performs all steps of the ingestion process automatically:
    1. File discovery and validation
    2. SIF analysis using Gemini
    3. Data file analysis and cleaning
    4. Metadata generation
    5. GCS upload
    6. BigQuery checks
    7. Composer DAG execution
    8. Monitoring and logging
    9. Final report generation
    """
    
    def __init__(self, input_directory: str, partition_date: str = None):
        """
        Initialize the automated ingestion agent.
        
        Args:
            input_directory (str): Directory containing data files and SIFs
            partition_date (str): Partition date in YYYY-MM-DD format (optional)
        """
        self.input_directory = input_directory
        self.partition_date = partition_date
        self.sif_manager = SifManager()
        self.composer_manager = ComposerManager()
        self.bigquery_manager = BigQueryManager()
        self.processed_files = []
        self.results = {
            'start_time': datetime.now().isoformat(),
            'files_processed': [],
            'success_count': 0,
            'error_count': 0,
            'errors': []
        }
    
    def discover_files(self) -> List[Dict]:
        """
        Discover data files and SIF files in the input directory.
        
        Returns:
            List[Dict]: List of file information dictionaries
        """
        logger.info(f"Discovering files in directory: {self.input_directory}")
        
        data_files = []
        sif_files = []
        
        # Supported data file extensions
        data_extensions = ['.csv', '.xlsx', '.xls']
        sif_extensions = ['.pdf', '.docx', '.txt', '.json']
        
        for root, dirs, files in os.walk(self.input_directory):
            for file in files:
                file_path = os.path.join(root, file)
                _, ext = os.path.splitext(file)
                
                # Skip hidden files
                if file.startswith('.'):
                    continue
                    
                if ext.lower() in data_extensions:
                    data_files.append({
                        'path': file_path,
                        'name': file,
                        'type': 'data'
                    })
                elif ext.lower() in sif_extensions:
                    sif_files.append({
                        'path': file_path,
                        'name': file,
                        'type': 'sif'
                    })
        
        logger.info(f"Found {len(data_files)} data files and {len(sif_files)} SIF files")
        
        # Create pairs of data and SIF files
        file_pairs = []
        for data_file in data_files:
            # Try to find matching SIF file
            data_name_base = os.path.splitext(data_file['name'])[0]
            matching_sif = None
            
            for sif_file in sif_files:
                sif_name_base = os.path.splitext(sif_file['name'])[0]
                if data_name_base.lower() in sif_name_base.lower() or \
                   sif_name_base.lower() in data_name_base.lower():
                    matching_sif = sif_file
                    break
            
            file_pairs.append({
                'data_file': data_file,
                'sif_file': matching_sif
            })
        
        return file_pairs
    
    def process_file_pair(self, file_pair: Dict) -> bool:
        """
        Process a pair of data file and SIF file through the complete workflow.
        
        Args:
            file_pair (Dict): Dictionary containing data_file and sif_file info
            
        Returns:
            bool: True if processing was successful, False otherwise
        """
        data_file = file_pair['data_file']
        sif_file = file_pair['sif_file']
        
        logger.info(f"Processing file pair: {data_file['name']}")
        
        try:
            # Step 1: Process SIF
            sif_data = None
            if sif_file:
                logger.info(f"Processing SIF file: {sif_file['name']}")
                sif_data = self.sif_manager.load_sif(sif_file['path'])
                logger.info(f"SIF processing completed for: {sif_file['name']}")
            else:
                logger.warning(f"No matching SIF file found for: {data_file['name']}")
            
            # Step 2: Analyze data file
            logger.info(f"Analyzing data file: {data_file['name']}")
            analyzer = ConformityAnalyzer(sif_data)
            analysis_result = analyzer.analyze_file(data_file['path'])
            
            # Step 3: Generate metadata
            logger.info(f"Generating metadata for: {data_file['name']}")
            metadata_path = get_metadata_path(data_file['path'])
            metadata_file = analyzer.generate_metadata_file(
                data_file['path'], 
                metadata_path, 
                self.partition_date
            )
            
            # Step 4: Upload to GCS
            logger.info(f"Uploading files to GCS")
            data_gcs_path = self._upload_data_file(data_file['path'])
            metadata_gcs_path = self._upload_metadata_file(metadata_path)
            
            # Step 5: Check BigQuery
            logger.info(f"Checking BigQuery tables")
            self._check_bigquery_tables(data_file['name'])
            
            # Step 6: Trigger Composer DAG
            logger.info(f"Triggering Composer DAG")
            dag_run_id = self._trigger_dag(data_file['name'])
            
            # Step 7: Monitor DAG execution
            if dag_run_id:
                logger.info(f"Monitoring DAG execution: {dag_run_id}")
                self._monitor_dag(dag_run_id)
            
            # Record success
            self.results['files_processed'].append({
                'data_file': data_file['name'],
                'sif_file': sif_file['name'] if sif_file else None,
                'status': 'success',
                'data_gcs_path': data_gcs_path,
                'metadata_gcs_path': metadata_gcs_path,
                'dag_run_id': dag_run_id
            })
            self.results['success_count'] += 1
            
            logger.info(f"Successfully processed: {data_file['name']}")
            return True
            
        except Exception as e:
            error_msg = f"Error processing {data_file['name']}: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            
            self.results['files_processed'].append({
                'data_file': data_file['name'],
                'sif_file': sif_file['name'] if sif_file else None,
                'status': 'error',
                'error': error_msg
            })
            self.results['error_count'] += 1
            self.results['errors'].append(error_msg)
            
            return False
    
    def _upload_data_file(self, file_path: str) -> str:
        """
        Upload data file to GCS.
        
        Args:
            file_path (str): Path to the data file
            
        Returns:
            str: GCS path of the uploaded file
        """
        # Get the final data path with partition date if needed
        final_path = get_final_data_path(file_path, self.partition_date)
        
        # Upload to GCS
        gcs_path = f"gs://{settings.GCS_BUCKET_NAME}/{os.path.basename(final_path)}"
        upload_to_gcs(final_path, settings.GCS_BUCKET_NAME, os.path.basename(final_path))
        
        logger.info(f"Uploaded data file to: {gcs_path}")
        return gcs_path
    
    def _upload_metadata_file(self, metadata_path: str) -> str:
        """
        Upload metadata file to GCS.
        
        Args:
            metadata_path (str): Path to the metadata file
            
        Returns:
            str: GCS path of the uploaded file
        """
        # Upload to GCS
        gcs_path = f"gs://{settings.GCS_BUCKET_NAME}/{os.path.basename(metadata_path)}"
        upload_to_gcs(metadata_path, settings.GCS_BUCKET_NAME, os.path.basename(metadata_path))
        
        logger.info(f"Uploaded metadata file to: {gcs_path}")
        return gcs_path
    
    def _check_bigquery_tables(self, data_filename: str):
        """
        Check BigQuery tables existence and partitions.
        
        Args:
            data_filename (str): Name of the data file
        """
        # Extract table name from filename (remove date suffix and extension)
        base_name = os.path.splitext(data_filename)[0]
        if '_' in base_name and base_name.split('_')[-1].isdigit() and len(base_name.split('_')[-1]) == 8:
            table_name = '_'.join(base_name.split('_')[:-1])
        else:
            table_name = base_name
        
        # Check if table exists
        table_exists = self.bigquery_manager.check_table_exists(table_name)
        if not table_exists:
            logger.warning(f"BigQuery table does not exist: {table_name}")
        else:
            logger.info(f"BigQuery table exists: {table_name}")
            
            # Check partitions if partition date is provided
            if self.partition_date:
                partition_exists = self.bigquery_manager.check_partition_exists(
                    table_name, self.partition_date
                )
                if not partition_exists:
                    logger.warning(f"Partition does not exist for {table_name}: {self.partition_date}")
                else:
                    logger.info(f"Partition exists for {table_name}: {self.partition_date}")
    
    def _trigger_dag(self, data_filename: str) -> Optional[str]:
        """
        Trigger Composer DAG for the data file.
        
        Args:
            data_filename (str): Name of the data file
            
        Returns:
            Optional[str]: DAG run ID if successful, None otherwise
        """
        try:
            # Extract base name for DAG triggering
            base_name = os.path.splitext(data_filename)[0]
            if '_' in base_name and base_name.split('_')[-1].isdigit() and len(base_name.split('_')[-1]) == 8:
                dag_name = '_'.join(base_name.split('_')[:-1])
            else:
                dag_name = base_name
            
            # Trigger DAG
            run_id = self.composer_manager.trigger_dag(
                dag_id=settings.COMPOSER_DAG_ID,
                conf={'data_file': data_filename, 'dag_name': dag_name}
            )
            
            if run_id:
                logger.info(f"Successfully triggered DAG: {run_id}")
                # Save run ID for monitoring
                save_last_run(settings.COMPOSER_DAG_ID, run_id)
                return run_id
            else:
                logger.error("Failed to trigger DAG")
                return None
                
        except Exception as e:
            logger.error(f"Error triggering DAG: {str(e)}")
            return None
    
    def _monitor_dag(self, run_id: str, timeout_minutes: int = 30):
        """
        Monitor DAG execution.
        
        Args:
            run_id (str): DAG run ID
            timeout_minutes (int): Timeout in minutes
        """
        start_time = time.time()
        timeout_seconds = timeout_minutes * 60
        
        while time.time() - start_time < timeout_seconds:
            try:
                status = self.composer_manager.get_dag_run_status(
                    dag_id=settings.COMPOSER_DAG_ID,
                    run_id=run_id
                )
                
                logger.info(f"DAG {run_id} status: {status}")
                
                if status in ['success', 'failed', 'skipped']:
                    logger.info(f"DAG execution completed with status: {status}")
                    return
                    
                # Wait before checking again
                time.sleep(30)
                
            except Exception as e:
                logger.error(f"Error monitoring DAG: {str(e)}")
                break
        
        logger.warning(f"DAG monitoring timeout after {timeout_minutes} minutes")
    
    def run(self) -> Dict:
        """
        Run the complete automated ingestion workflow.
        
        Returns:
            Dict: Results of the ingestion process
        """
        logger.info("Starting automated ingestion workflow")
        
        try:
            # Discover files
            file_pairs = self.discover_files()
            
            if not file_pairs:
                logger.warning("No file pairs found in input directory")
                self.results['end_time'] = datetime.now().isoformat()
                return self.results
            
            # Process each file pair
            for file_pair in file_pairs:
                success = self.process_file_pair(file_pair)
                if not success:
                    logger.error(f"Failed to process file pair: {file_pair['data_file']['name']}")
            
            # Generate final report
            self.results['end_time'] = datetime.now().isoformat()
            self._generate_final_report()
            
            logger.info("Automated ingestion workflow completed")
            return self.results
            
        except Exception as e:
            error_msg = f"Critical error in automated workflow: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            
            self.results['error_count'] += 1
            self.results['errors'].append(error_msg)
            self.results['end_time'] = datetime.now().isoformat()
            
            return self.results
    
    def _generate_final_report(self):
        """
        Generate a final report of the ingestion process.
        """
        report_path = os.path.join(settings.REPORTS_DIR, 
                                  f"ingestion_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        # Add summary statistics
        self.results['summary'] = {
            'total_files': len(self.results['files_processed']),
            'successful_files': self.results['success_count'],
            'failed_files': self.results['error_count'],
            'success_rate': (self.results['success_count'] / len(self.results['files_processed']) * 100) \
                           if self.results['files_processed'] else 0
        }
        
        # Write report to file
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)
        
        logger.info(f"Final report generated: {report_path}")


def run_automated_ingestion(input_directory: str, partition_date: str = None) -> Dict:
    """
    Convenience function to run the automated ingestion agent.
    
    Args:
        input_directory (str): Directory containing data files and SIFs
        partition_date (str): Partition date in YYYY-MM-DD format (optional)
        
    Returns:
        Dict: Results of the ingestion process
    """
    agent = AutomatedIngestionAgent(input_directory, partition_date)
    return agent.run()
