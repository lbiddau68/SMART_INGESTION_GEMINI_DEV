"""
Command-line interface for the automated ingestion agent.
"""

import argparse
import logging
import sys
import os
import json
from config import settings
from src.agent.automated_agent import run_automated_ingestion

def setup_logging(log_level: str = 'INFO'):
    """Set up logging for the agent."""
    # Create logs directory if it doesn't exist
    os.makedirs(settings.LOGS_DIR, exist_ok=True)
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format=settings.LOG_FORMAT,
        handlers=[
            logging.FileHandler(os.path.join(settings.LOGS_DIR, 'automated_agent.log')),
            logging.StreamHandler()
        ]
    )

def main():
    """Main entry point for the automated agent CLI."""
    parser = argparse.ArgumentParser(
        description='Automated Ingestion Agent for SMART_INGESTION_GEMINI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.agent.cli --input-dir /path/to/files
  python -m src.agent.cli --input-dir /path/to/files --partition-date 2025-07-29
  python -m src.agent.cli --input-dir /path/to/files --log-level DEBUG
        """
    )
    
    parser.add_argument(
        '--input-dir',
        required=True,
        help='Directory containing data files and SIFs to process'
    )
    
    parser.add_argument(
        '--partition-date',
        help='Partition date in YYYY-MM-DD format (optional)'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        default='INFO',
        help='Logging level (default: INFO)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Perform a dry run without actually uploading files or triggering DAGs'
    )
    
    args = parser.parse_args()
    
    # Set up logging
    setup_logging(args.log_level)
    
    # Validate input directory
    if not os.path.exists(args.input_dir):
        print(f"Error: Input directory does not exist: {args.input_dir}")
        sys.exit(1)
    
    if not os.path.isdir(args.input_dir):
        print(f"Error: Input path is not a directory: {args.input_dir}")
        sys.exit(1)
    
    print(f"Starting automated ingestion for directory: {args.input_dir}")
    if args.partition_date:
        print(f"Partition date: {args.partition_date}")
    if args.dry_run:
        print("DRY RUN MODE: No actual uploads or DAG triggers will be performed")
    
    try:
        # Run the automated ingestion
        results = run_automated_ingestion(args.input_dir, args.partition_date)
        
        # Print summary
        print("\n" + "="*50)
        print("AUTOMATED INGESTION RESULTS")
        print("="*50)
        print(f"Total files processed: {len(results['files_processed'])}")
        print(f"Successful: {results['success_count']}")
        print(f"Failed: {results['error_count']}")
        
        if results['errors']:
            print("\nERRORS:")
            for error in results['errors']:
                print(f"  - {error}")
        
        print(f"\nDetailed results saved to report file")
        
        # Return appropriate exit code
        sys.exit(0 if results['error_count'] == 0 else 1)
        
    except Exception as e:
        print(f"Critical error running automated ingestion: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
