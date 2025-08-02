# SMART_INGESTION_GEMINI Automated Agent

The automated agent for SMART_INGESTION_GEMINI provides a fully automated workflow for processing data files and SIFs without user intervention.

## Features

- **File Discovery**: Automatically discovers data files and SIFs in a specified directory
- **SIF Analysis**: Processes SIF files in multiple formats (PDF, DOCX, TXT, JSON) using Gemini AI
- **Data Analysis**: Analyzes data files for header compatibility, encoding issues, and data type validation
- **Metadata Generation**: Automatically generates metadata files following the required template
- **GCS Integration**: Uploads data and metadata files to Google Cloud Storage
- **BigQuery Validation**: Checks table existence and partitions before data loading
- **Composer Integration**: Triggers and monitors Composer DAGs
- **Comprehensive Logging**: Detailed logging and reporting of all operations
- **Error Handling**: Robust error handling with detailed reporting

## Usage

### Command Line Interface

```bash
python -m src.agent.cli --input-dir /path/to/files
python -m src.agent.cli --input-dir /path/to/files --partition-date 2025-07-29
python -m src.agent.cli --input-dir /path/to/files --log-level DEBUG
python -m src.agent.cli --input-dir /path/to/files --dry-run
```

### Python API

```python
from src.agent.automated_agent import run_automated_ingestion

results = run_automated_ingestion('/path/to/files', '2025-07-29')
print(results)
```

## Configuration

The agent can be configured using the `config/agent_config.json` file:

- **Workflow Settings**: Control dry-run mode, timeouts, and retry logic
- **GCS Settings**: Enable/disable uploads and validation
- **BigQuery Settings**: Enable/disable table and partition checks
- **Composer Settings**: Enable/disable DAG triggering and monitoring
- **Logging Settings**: Configure logging levels and output
- **Reporting Settings**: Control report generation and email notifications

## Architecture

The agent follows a modular architecture:

1. **AutomatedIngestionAgent**: Main orchestrator class
2. **AgentManager**: Configuration and lifecycle management
3. **CLI Interface**: Command-line interface for easy execution
4. **Integration Modules**: Leverages existing SMART_INGESTION_GEMINI modules

## Testing

Run the agent tests:

```bash
python test_automated_agent.py
```

## Requirements

The agent uses the same requirements as the main project, with additional optional dependencies listed in `src/agent/requirements.txt`.
