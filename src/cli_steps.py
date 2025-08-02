"""
Questo modulo contiene le funzioni che implementano i singoli step eseguibili da CLI.
"""
import os
import logging
import json
import re

try:
    import click
except ImportError:
    # click è opzionale, usato solo per la conferma interattiva nell'upload
    click = None

from config import settings
from .utils.sif_manager import SifManager
from .utils.data_cleaner import DataCleaner
from .generators.conformity_analyzer import ConformityAnalyzer
from .utils.file_utils import get_final_data_path, get_metadata_path
from .utils.gcs_utils import upload_to_gcs, check_gcs_file_exists
from .utils.composer_manager import ComposerManager

def _validate_data_filename(filename: str):
    """
    Valida il nome del file dati secondo le regole definite:
    1. Non deve contenere spazi.
    2. Deve terminare con un suffisso di data _YYYYMMDD prima dell'estensione.
    """
    if ' ' in filename:
        raise ValueError(f"Il nome del file '{filename}' non è valido: contiene spazi. Rimuovere gli spazi e riprovare.")
    
    # Cerca il pattern _YYYYMMDD.estensione
    if not re.search(r'_(\d{8})\.[^.]+$', filename):
        raise ValueError(f"Il nome del file '{filename}' non è valido: deve terminare con un suffisso di data nel formato _YYYYMMDD (es. 'nomefile_20250717.csv').")
    
    logging.info(f"Validazione nome file '{filename}' superata.")

def run_sif_step(args):
    """Workflow completo: processa SIF, analizza dati, genera metadati e statistiche."""
    logging.info(f"--- Esecuzione Step: SIF & Analyze ---")

    # --- 0. Validazione preliminare del nome del file dati ---
    try:
        _validate_data_filename(os.path.basename(args.data))
    except ValueError as e:
        logging.error(f"Validazione nome file fallita: {e}")
        return False # Ritorna False per indicare fallimento nel workflow interattivo

    # --- 1. Processing SIF in JSON --- 
    sif_manager = SifManager()
    sif_filename = os.path.basename(args.sif)
    sif_spec_data = sif_manager.get_sif_as_json(sif_filename)
    
    if not sif_spec_data:
        logging.error("Elaborazione delle specifiche SIF non riuscita. Nessun dato restituito.")
        return False
    
    logging.info(f"Specifiche SIF processate. Ora avvio l'analisi del file dati...")

    # --- 2. Analisi, Statistiche e Metadati --- 
    # A questo punto, abbiamo sicuramente un SIF in formato JSON.
    # Lo usiamo per lanciare lo step di analisi.
    
    # Estrai la data di partizione dal nome del file dati
    match = re.search(r'(\d{8})', os.path.basename(args.data))
    if not match:
        logging.warning(f"ATTENZIONE: Impossibile estrarre la data (YYYYMMDD) dal nome del file '{os.path.basename(args.data)}'. La data di partizione non sarà inclusa nei metadati.")
        partition_date_str = None
    else:
        partition_date_str = match.group(1)
        logging.info(f"Data di partizione estratta dal nome del file: {partition_date_str}")

    final_data_path = get_final_data_path(args.data)
    entity_name = os.path.basename(final_data_path)

    # Se entity_logica è passato dagli args (workflow interattivo), usalo come nome logico.
    # Altrimenti, derivalo dal nome del file (comportamento standard da CLI).
    if hasattr(args, 'entity_logica') and args.entity_logica:
        entity_hive = args.entity_logica
        logging.info(f"Utilizzo del nome tabella personalizzato (entity_hive): '{entity_hive}'")
    else:
        base_name_with_date, _ = os.path.splitext(entity_name)
        entity_hive = re.sub(r'_(\d{8})$', '', base_name_with_date)
        logging.info(f"Nome tabella (entity_hive) derivato dal file: '{entity_hive}'")

    # Determina il dataset da usare: prima quello passato tramite args, poi quello di default.
    dataset_name = getattr(args, 'dataset', None) or getattr(settings, 'DEFAULT_DATASET', None)
    if not dataset_name:
        raise ValueError("L'ID del dataset di BigQuery non è stato fornito né trovato nella configurazione.")

    analyzer = ConformityAnalyzer(
        data_filepath=final_data_path,
        sif_data=sif_spec_data,
        template_path=getattr(args, 'template', None), # template è opzionale
        dataset_name=dataset_name,
        entity_name=entity_name,
        entity_hive=entity_hive,
        partition_date=partition_date_str
    )
    metadata_path, _ = analyzer.analyze()
    
    if metadata_path:
        logging.info("Analisi, generazione metadati e report completata con successo.")
        return True
    else:
        # L'errore specifico è già stato loggato da ConformityAnalyzer
        return False

def run_clean_step(args):
    """Esegue lo step di pulizia dei dati."""
    if not args.data:
        logging.error("Il nome del file dati è obbligatorio per lo step 'clean'. Usa --data.")
        return False

    try:
        logging.info(f"--- Esecuzione Step: Pulizia Dati per '{args.data}' ---")
        
        # Carica i metadati per ottenere le opzioni di parsing
        metadata_path = get_metadata_path(args.data)
        if not os.path.exists(metadata_path):
            logging.error(f"File di metadati non trovato: {metadata_path}. Eseguire prima lo step 'analyze'.")
            return False
        
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)

        # Istanzia il cleaner con i metadati
        cleaner = DataCleaner(input_path=args.data, metadata=metadata)
        
        # 1. Conversione Encoding (se necessaria, ma la lettura ora la gestisce)
        # La logica di encoding è ora interna a _read_and_clean_data, 
        # ma manteniamo il check esplicito se serve.
        # Per ora, la lettura diretta con pandas gestisce le codifiche comuni.

        # 2. Pulizia Dati (header, valori nulli, ecc.)
        final_path = cleaner.clean_data_file()
        
        logging.info(f"Pulizia completata. File finale salvato in: {final_path}")
        logging.info("--- Step Pulizia Dati completato con successo ---")
        return True
    except FileNotFoundError as e:
        logging.error(f"Errore: {e}")
        return False
    except Exception as e:
        logging.error(f"Si è verificato un errore imprevisto durante la pulizia: {e}", exc_info=True)
        return False

def run_analyze_step(args):
    """Esegue lo step di analisi, che include conformità, statistiche e generazione metadati."""
    logging.info(f"--- Esecuzione Step: Analyze (Metadati e Statistiche) ---")

    sif_manager = SifManager()
    sif_spec_data = sif_manager.get_sif_as_json(args.sif)
    if not sif_spec_data:
        raise RuntimeError("Recupero delle specifiche SIF fallito.")

    final_data_path = get_final_data_path(args.data)
    
    base_name_with_date, _ = os.path.splitext(os.path.basename(final_data_path))
    entity_hive = re.sub(r'_(\d{8})$', '', base_name_with_date)
    entity_name = f"{entity_hive}.csv"

    analyzer = ConformityAnalyzer(
        data_filepath=final_data_path,
        sif_data=sif_spec_data,
        template_path=args.template,
        dataset_name=args.dataset,
        entity_name=entity_name,
        entity_hive=entity_hive,
        partition_date=args.partition_date
    )
    metadata_path = analyzer.analyze()
    logging.info("Analisi, generazione metadati e report completata con successo.")
    return metadata_path

def run_upload_data_step(args):
    if not args.data or not args.partition_date:
        raise ValueError("Lo step 'upload-data' richiede --data e --partition-date.")

    logging.info(f"--- Esecuzione Step: Upload Dati ---")
    # Assicura di ottenere il percorso completo del file di dati
    final_data_path = get_final_data_path(args.data)
    filename = os.path.basename(final_data_path)
    gcs_destination = f"gs://{settings.GCS_BUCKET_NAME}/{settings.GCS_INPUT_PATH}/{filename}"

    if not upload_to_gcs(final_data_path, gcs_destination):
        raise RuntimeError("Upload del file di dati fallito.")

def run_upload_metadata_step(args):
    """Esegue l'upload dei metadati in due destinazioni GCS distinte."""
    logging.info(f"--- Esecuzione Step: Upload Metadati ---")

    final_data_path = get_final_data_path(args.data)
    metadata_path = get_metadata_path(final_data_path)

    if not os.path.exists(metadata_path):
        raise FileNotFoundError(f"File di metadati non trovato: {metadata_path}. Eseguire prima lo step 'analyze'.")

    gcs_data_path = f"{settings.GCS_INPUT_PATH.rstrip('/')}/{os.path.basename(final_data_path)}"
    logging.info(f"Controllo pre-esecuzione: verifica presenza di {gcs_data_path}...")
    if not check_gcs_file_exists(gcs_data_path, project_id=settings.GCP_PROJECT_ID):
        error_message = (
            f"CONTROLLO FALLITO: Il file dati '{os.path.basename(final_data_path)}' non è stato trovato in GCS a '{settings.GCS_INPUT_PATH}'. "
            f"Assicurarsi di aver eseguito con successo lo step 'upload-data' prima di 'upload-metadata'."
        )
        logging.error(error_message)
        raise FileNotFoundError(error_message)
    
    logging.info("Controllo pre-esecuzione superato: file dati trovato su GCS.")

    with open(metadata_path, 'r') as f:
        metadata = json.load(f)

    conformity_report = metadata.get('conformity_report', {})
    if conformity_report.get('status') == 'WARNING':
        if not click:
            logging.error("Il pacchetto 'click' non è installato. Impossibile chiedere conferma interattiva.")
            raise RuntimeError("Conformità non perfetta e impossibile chiedere conferma all'utente.")

        click.echo(click.style("\n--- ATTENZIONE: Non Conformità Rilevata ---", fg='yellow'))
        click.echo("Sono state trovate delle discrepanze tra l'header del file dati e le specifiche SIF.")
        click.echo("Dettagli non conformità:")
        
        sif_fields_not_in_data = conformity_report.get('details', {}).get('sif_fields_not_in_data', [])
        data_fields_not_in_sif = conformity_report.get('details', {}).get('data_fields_not_in_sif', [])

        if sif_fields_not_in_data:
            click.echo(click.style(f"  - Campi SIF non trovati nel file dati: {', '.join(sif_fields_not_in_data)}", fg='yellow'))
        if data_fields_not_in_sif:
            click.echo(click.style(f"  - Campi del file dati non trovati in SIF: {', '.join(data_fields_not_in_sif)}", fg='yellow'))

        if not click.confirm(click.style("\nVuoi procedere comunque con l'upload dei metadati?", fg='yellow'), default=False):
            logging.warning("Upload annullato dall'utente a causa di non conformità.")
            return

    gcs_input_path = f"gs://{settings.GCS_BUCKET_NAME}/{settings.GCS_INPUT_PATH}/{os.path.basename(metadata_path)}"
    logging.info(f"Caricamento di {metadata_path} in {gcs_input_path}...")
    if not upload_to_gcs(metadata_path, gcs_input_path):
        raise RuntimeError(f"Upload del file di metadati a {gcs_input_path} fallito.")
    logging.info(f"Upload a {gcs_input_path} completato con successo.")

    base, _ = os.path.splitext(metadata_path)
    accepted_metadata_path = f"{base}.accepted.json"
    try:
        os.rename(metadata_path, accepted_metadata_path)
        logging.info(f"File locale rinominato in: {accepted_metadata_path}")
    except OSError as e:
        logging.error(f"Impossibile rinominare il file di metadati: {e}")
        raise

    gcs_work_path = f"gs://{settings.GCS_BUCKET_NAME}/{settings.GCS_WORK_PATH}/{os.path.basename(accepted_metadata_path)}"
    logging.info(f"Caricamento di {accepted_metadata_path} in {gcs_work_path}...")
    if not upload_to_gcs(accepted_metadata_path, gcs_work_path):
        try:
            os.rename(accepted_metadata_path, metadata_path)
            logging.warning(f"TENTATIVO DI RIPRISTINO: File locale rinominato nuovamente in {metadata_path}.")
        except OSError as revert_e:
            logging.error(f"FALLIMENTO RIPRISTINO: Impossibile rinominare {accepted_metadata_path} a {metadata_path}. Errore: {revert_e}")
        raise RuntimeError(f"Upload del file di metadati 'accepted' a {gcs_work_path} fallito.")
    
    logging.info("Upload dei metadati completato con successo in entrambe le destinazioni.")

def run_trigger_dag_step(args):
    """Esegue il trigger di una DAG in Google Cloud Composer."""
    logging.info("--- Esecuzione Step: Trigger DAG Composer ---")

    # Determina il DAG ID da usare: quello da CLI se presente, altrimenti quello da settings
    dag_id_to_run = args.dag_id if args.dag_id else settings.COMPOSER_DAG_ID
    logging.info(f"ID del DAG da eseguire: {dag_id_to_run}")

    try:
        manager = ComposerManager()
        # Trigger del DAG con configurazione vuota
        dag_run_id = manager.trigger_dag(dag_id_to_run, conf={})

        if dag_run_id:
            manager.monitor_dag_execution(dag_id_to_run, dag_run_id)
            logging.info(f"Trigger e monitoraggio del DAG '{dag_id_to_run}' completati con successo.")
        else:
            raise RuntimeError("Trigger del DAG fallito: impossibile ottenere il dag_run_id.")

    except Exception as e:
        logging.error(f"ERRORE CRITICO durante l'esecuzione dello step 'trigger-dag': {e}")
        raise
