import json
import os
import logging
from typing import Optional, Dict
from config import settings

logger = logging.getLogger(__name__)

STATE_FILE_PATH = settings.STATE_FILE

def save_last_run(dag_id: str, run_id: str):
    """Salva l'ID dell'ultima esecuzione del DAG in un file di stato."""
    state = {'last_dag_id': dag_id, 'last_run_id': run_id}
    try:
        with open(STATE_FILE_PATH, 'w') as f:
            json.dump(state, f)
        logger.info(f"Stato esecuzione salvato: DAG='{dag_id}', Run='{run_id}'")
    except IOError as e:
        logger.error(f"Impossibile scrivere il file di stato {STATE_FILE_PATH}: {e}")

def load_last_run() -> Optional[Dict]:
    """Carica l'ID dell'ultima esecuzione del DAG dal file di stato."""
    if not os.path.exists(STATE_FILE_PATH):
        logger.warning("File di stato non trovato. Nessuna esecuzione precedente da monitorare.")
        return None
    
    try:
        with open(STATE_FILE_PATH, 'r') as f:
            state = json.load(f)
            logger.info(f"Stato esecuzione caricato: {state}")
            return state
    except (IOError, json.JSONDecodeError) as e:
        logger.error(f"Impossibile leggere o parsare il file di stato {STATE_FILE_PATH}: {e}")
        return None
