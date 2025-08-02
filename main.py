#!/usr/bin/env python3
"""
SMART_INGESTION - Programma principale per l'analisi di conformità dei file dati.
"""
import os
import sys
import logging
import subprocess
import argparse
import re
import json
from datetime import datetime
import re
from config import settings

# Aggiungi la directory principale al path per l'importazione dei moduli
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Importa i moduli del progetto
from src.utils.sif_manager import SifManager
from src.generators.conformity_analyzer import ConformityAnalyzer
from src.utils.data_cleaner import DataCleaner
from src.utils.gcs_utils import upload_to_gcs, check_gcs_file_exists
from src.csv_operations import convert_excel_to_csv
from src.utils.composer_manager import ComposerManager
from src.generators.generate_sql_null_check_fixed import generate_bigquery_null_check_sql
from src.utils.menu_manager import MenuManager # Aggiunto per il menu interattivo

def setup_logging():
    """Configura il logging per il programma."""
    os.makedirs(settings.LOGS_DIR, exist_ok=True)
    log_file = os.path.join(settings.LOGS_DIR, f"smart_ingestion_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
        format=settings.LOG_FORMAT,
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )

# --- Funzioni Helper per la gestione dei percorsi ---
from datetime import datetime

def get_final_data_path(data_path, partition_date):
    """Costruisce il percorso finale del file di dati con il suffisso della data, se non presente."""
    if not partition_date:
        return data_path
    
    date_suffix = f"_{partition_date.replace('-', '')}"
    filename, ext = os.path.splitext(os.path.basename(data_path))
    
    # Se il suffisso della data è già presente nel nome del file, restituisci il percorso originale.
    if filename.endswith(date_suffix):
        return data_path
        
    # Altrimenti, costruisci il nuovo nome con il suffisso.
    new_filename = f"{filename}{date_suffix}{ext}"
    return os.path.join(os.path.dirname(data_path), new_filename)

def get_metadata_path(data_filepath: str) -> str:
    """Costruisce il percorso completo per il file di metadati, rimuovendo il suffisso data."""
    base_name = os.path.basename(data_filepath)
    entity_name_with_date, _ = os.path.splitext(base_name)
    
    # Rimuove il suffisso data _YYYYMMDD se presente
    entity_name = re.sub(r'_(\d{8})$', '', entity_name_with_date)
    
    metadata_filename = f"{entity_name}.metadata.json"
    return os.path.join(settings.METADATA_DIR, metadata_filename)

# --- Funzioni per ogni STEP eseguibile ---

from src.cli_steps import (
    run_sif_step, run_clean_step, run_analyze_step, 
    run_upload_data_step, run_upload_metadata_step, run_trigger_dag_step
)



def main():
    """Funzione principale che orchestra l'esecuzione degli step."""
    setup_logging()

    parser = argparse.ArgumentParser(description="Utility modulare per l'ingestion di dati.")
    
    # Argomento per la modalità interattiva
    parser.add_argument('--interactive', action='store_true', help='Avvia il programma in modalità menu interattivo.')

    # Argomenti per la modalità CLI
    steps_choices = ['sif', 'clean', 'analyze', 'upload-data', 'upload-metadata', 'trigger-dag']
    parser.add_argument('--steps', nargs='+', choices=steps_choices, help='Uno o più step da eseguire.')
    parser.add_argument('--sif', help='Nome del file SIF (deve essere in SIF_DIR). Obbligatorio per gli step: sif, analyze.')
    parser.add_argument('--data', help='Nome del file dati CSV (deve essere in FILES_DATA).')
    parser.add_argument('--dataset', type=str, help='Nome del dataset BigQuery di destinazione.')
    parser.add_argument('--partition-date', help='Data di partizione (YYYY-MM-DD). Obbligatorio per gli step: analyze, upload-data, upload-metadata.')
    parser.add_argument('--dag-id', type=str, help="ID del DAG di Composer da attivare. Obbligatorio per lo step: trigger-dag.")
    parser.add_argument("--template", default="input_metadata.json", help="Nome del template dei metadati.")
    
    args = parser.parse_args()

    # Se viene passata la modalità interattiva, avvia il menu e esci.
    if args.interactive:

        try:
            # Inizializza e mostra il menu interattivo basato su config
            menu = MenuManager()
            menu.run()
        except Exception as e:
            logging.error(f"Errore critico in modalità interattiva: {e}", exc_info=True)
            sys.exit(1)
        sys.exit(0)

    # --- Logica CLI Esistente (non interattiva) ---
    
    # --- Validazione Argomenti Condizionali per la modalità CLI ---
    if not args.steps:
        parser.error("L'argomento --steps è obbligatorio in modalità CLI.")

    # Validazione granulare degli argomenti basata sugli step richiesti
    if any(s in args.steps for s in ['sif', 'analyze']) and not args.sif:
        parser.error("L'argomento --sif è richiesto per gli step 'sif' e 'analyze'.")

    if any(s in args.steps for s in ['clean', 'analyze', 'upload-data', 'upload-metadata']) and not args.data:
        parser.error("L'argomento --data è richiesto per gli step 'clean', 'analyze', 'upload-data', 'upload-metadata'.")

    if any(s in args.steps for s in ['analyze', 'upload-data', 'upload-metadata']) and not args.partition_date:
        parser.error("L'argomento --partition-date è richiesto per gli step 'analyze', 'upload-data', 'upload-metadata'.")

    # L'argomento --dag-id è ora opzionale. Se non fornito, verrà usato il default da settings.py
    # if 'trigger-dag' in args.steps and not args.dag_id:
    #     parser.error("L'argomento --dag-id è richiesto per lo step 'trigger-dag'.")

    # --- Costruzione e Validazione Percorsi ---
    if args.sif:
        args.sif = os.path.join(settings.SIF_DIR, args.sif)
    args.data = os.path.join(settings.FILES_DATA, args.data)
    args.template = os.path.join(settings.TEMPLATES_DIR, args.template)

    # --- Validazione Nomi File ---
    data_filename = os.path.basename(args.data)
    if data_filename != data_filename.lower():
        logging.error(f"ERRORE: Il nome del file dati '{data_filename}' deve essere minuscolo.")
        sys.exit(1)

    # --- Logica di Esecuzione ---
    header_conformity_ok = False # Inizializza a False

    try:
        logging.info(f"Avvio esecuzione per gli step: {', '.join(args.steps)}")
        for step in args.steps:
            if step == 'sif':
                run_sif_step(args)
            elif step == 'clean':
                run_clean_step(args)
            elif step == 'analyze':
                # Lo step di analisi ora restituisce il path dei metadati e lo stato di conformità
                _, header_conformity_ok = run_analyze_step(args)
            elif step == 'upload-data':
                run_upload_data_step(args)
            elif step == 'upload-metadata':
                run_upload_metadata_step(args)
            elif step == 'trigger-dag':
                run_trigger_dag_step(args)
        
        logging.info("Tutti gli step sono stati completati con successo.")
    except Exception as e:
        current_step = 'inizializzazione' if 'step' not in locals() else step
        logging.error(f"ERRORE CRITICO durante lo step '{current_step}': {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
