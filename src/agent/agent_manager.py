"""
Agent Manager for SMART_INGESTION_GEMINI

This module handles agent configuration, initialization, and management.
"""

import json
import os
import logging
from typing import Dict, Any
from config import settings

logger = logging.getLogger(__name__)

class AgentConfig:
    """
    Agent configuration manager.
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize the agent configuration.
        
        Args:
            config_path (str): Path to the agent configuration file
        """
        if config_path is None:
            # Default to agent config in config directory
            config_path = os.path.join(settings.BASE_DIR, 'config', 'agent_config.json')
        
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """
        Load configuration from JSON file.
        
        Returns:
            Dict[str, Any]: Configuration dictionary
        """
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            logger.info(f"Agent configuration loaded from {self.config_path}")
            return config
        except FileNotFoundError:
            logger.warning(f"Agent configuration file not found at {self.config_path}, using defaults")
            return self._get_default_config()
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing agent configuration file: {e}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """
        Get default configuration values.
        
        Returns:
            Dict[str, Any]: Default configuration dictionary
        """
        return {
            "agent": {
                "name": "SMART_INGESTION_AUTOMATED_AGENT",
                "version": "1.0.0",
                "description": "Automated agent for SMART_INGESTION_GEMINI workflow",
                
                "workflow": {
                    "enable_dry_run": False,
                    "timeout_minutes": 30,
                    "retry_attempts": 3,
                    "retry_delay_seconds": 10
                },
                
                "gcs": {
                    "enable_upload": True,
                    "validate_before_upload": True,
                    "cleanup_temp_files": True
                },
                
                "bigquery": {
                    "enable_checks": True,
                    "validate_schema": True,
                    "partition_check": True
                },
                
                "composer": {
                    "enable_dag_trigger": True,
                    "monitor_dag_execution": True,
                    "dag_timeout_minutes": 60
                },
                
                "logging": {
                    "level": "INFO",
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                    "file_logging": True,
                    "console_logging": True
                },
                
                "reporting": {
                    "generate_json_report": True,
                    "generate_csv_summary": False,
                    "send_email_notification": False,
                    "email_recipients": []
                }
            }
        }
    
    def get(self, key_path: str, default=None):
        """
        Get a configuration value using dot notation.
        
        Args:
            key_path (str): Dot-separated path to the configuration value
            default: Default value if key is not found
            
        Returns:
            Configuration value or default
        """
        keys = key_path.split('.')
        value = self.config
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key_path: str, value):
        """
        Set a configuration value using dot notation.
        
        Args:
            key_path (str): Dot-separated path to the configuration value
            value: Value to set
        """
        keys = key_path.split('.')
        config = self.config
        
        # Navigate to the parent of the target key
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # Set the value
        config[keys[-1]] = value
    
    def save(self, config_path: str = None):
        """
        Save the current configuration to a file.
        
        Args:
            config_path (str): Path to save the configuration file
        """
        if config_path is None:
            config_path = self.config_path
        
        try:
            with open(config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
            logger.info(f"Agent configuration saved to {config_path}")
        except Exception as e:
            logger.error(f"Error saving agent configuration: {e}")


class AgentManager:
    """
    Agent manager that handles the lifecycle of the automated ingestion agent.
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize the agent manager.
        
        Args:
            config_path (str): Path to the agent configuration file
        """
        self.config = AgentConfig(config_path)
        self._setup_logging()
    
    def _setup_logging(self):
        """
        Set up logging based on agent configuration.
        """
        log_level = self.config.get('agent.logging.level', 'INFO')
        log_format = self.config.get('agent.logging.format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        
        # Configure logging
        logging.basicConfig(
            level=getattr(logging, log_level.upper(), logging.INFO),
            format=log_format
        )
        
        # Add file handler if enabled
        if self.config.get('agent.logging.file_logging', True):
            os.makedirs(settings.LOGS_DIR, exist_ok=True)
            file_handler = logging.FileHandler(
                os.path.join(settings.LOGS_DIR, 'agent_manager.log')
            )
            file_handler.setFormatter(logging.Formatter(log_format))
            logging.getLogger().addHandler(file_handler)
        
        logger.info("Agent manager initialized with logging configuration")
    
    def is_dry_run(self) -> bool:
        """
        Check if the agent is running in dry run mode.
        
        Returns:
            bool: True if dry run mode is enabled
        """
        return self.config.get('agent.workflow.enable_dry_run', False)
    
    def get_timeout_minutes(self) -> int:
        """
        Get the timeout in minutes for operations.
        
        Returns:
            int: Timeout in minutes
        """
        return self.config.get('agent.workflow.timeout_minutes', 30)
    
    def should_upload_to_gcs(self) -> bool:
        """
        Check if GCS upload is enabled.
        
        Returns:
            bool: True if GCS upload is enabled
        """
        return self.config.get('agent.gcs.enable_upload', True)
    
    def should_check_bigquery(self) -> bool:
        """
        Check if BigQuery checks are enabled.
        
        Returns:
            bool: True if BigQuery checks are enabled
        """
        return self.config.get('agent.bigquery.enable_checks', True)
    
    def should_trigger_dag(self) -> bool:
        """
        Check if DAG triggering is enabled.
        
        Returns:
            bool: True if DAG triggering is enabled
        """
        return self.config.get('agent.composer.enable_dag_trigger', True)
    
    def get_dag_timeout_minutes(self) -> int:
        """
        Get the timeout in minutes for DAG execution.
        
        Returns:
            int: DAG timeout in minutes
        """
        return self.config.get('agent.composer.dag_timeout_minutes', 60)
