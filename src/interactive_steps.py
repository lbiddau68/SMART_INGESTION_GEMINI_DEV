"""
Questo modulo contiene le funzioni che implementano i passaggi interattivi del menu.
"""
import os
import json
import hashlib
import logging
import re
import subprocess
import time
import uuid
import importlib
import glob
from argparse import Namespace
from datetime import datetime
from typing import Optional, Any, List

import pandas as pd
import requests
from tabulate import tabulate
from google.api_core.exceptions import NotFound
from src.utils import state_manager
from google.cloud import bigquery, storage, secretmanager

from config import settings
from src.utils.agentspace_manager import list_data_stores, list_connector_runs, run_datastore_import
from src.utils.bigquery_manager import BigQueryManager
from src.utils.composer_manager import ComposerManager
from datetime import datetime
from tabulate import tabulate
from src.utils.gcs_utils import upload_to_gcs, test_gcs_connectivity
from src.utils.file_utils import merge_csv_files
from src.utils.asset_manager import AssetManager
from src.utils.sif_manager import SifManager
from src.cli_steps import run_sif_step

logger = logging.getLogger(__name__)

# --- Funzioni Helper ---

def _trigger_dag_direct_api() -> Optional[str]:
    """Attiva il DAG smart_ingestion usando le chiamate API dirette testate."""
    import requests
    import json
    
    # URL API Airflow testato e funzionante
    api_url = "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com"
    
    try:
        # Ottieni il token di accesso
        print("\n🔑 Ottenimento token di accesso...")
        token_result = subprocess.run(
            ['gcloud', 'auth', 'print-access-token'],
            capture_output=True, text=True, timeout=15
        )
        
        if token_result.returncode != 0:
            print(f"❌ Errore nell'ottenimento del token: {token_result.stderr}")
            print("   Prova a eseguire: gcloud auth login")
            return None
            
        token = token_result.stdout.strip()
        if not token:
            print("❌ Token vuoto ottenuto da gcloud")
            return None
            
        print("✅ Token ottenuto con successo")
        
        # Attiva il DAG
        print(f"\n🚀 Attivazione DAG '{settings.COMPOSER_DAG_NAME}'...")
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        data = {"conf": {}}
        
        response = requests.post(
            f"{api_url}/api/v1/dags/{settings.COMPOSER_DAG_NAME}/dagRuns",
            headers=headers,
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            dag_run_id = result.get('dag_run_id')
            print(f"✅ DAG attivato con successo!")
            print(f"   Run ID: {dag_run_id}")
            print(f"   Stato: {result.get('state', 'N/A')}")
            return dag_run_id
        else:
            print(f"❌ Errore nell'attivazione del DAG: {response.status_code}")
            print(f"   Risposta: {response.text}")
            return None
            
    except subprocess.TimeoutExpired:
        print("❌ Timeout nell'ottenimento del token di accesso")
        return None
    except requests.exceptions.RequestException as e:
        print(f"❌ Errore nella richiesta HTTP: {e}")
        return None
    except Exception as e:
        print(f"❌ Errore imprevisto: {e}")
        return None

def _monitor_dag_direct_api(dag_run_id: str):
    """Monitora l'esecuzione del DAG usando le chiamate API dirette."""
    import requests
    import time
    
    # URL API Airflow testato e funzionante
    api_url = "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com"
    
    try:
        # Ottieni il token di accesso
        token_result = subprocess.run(
            ['gcloud', 'auth', 'print-access-token'],
            capture_output=True, text=True, timeout=15
        )
        
        if token_result.returncode != 0:
            print(f"❌ Errore nell'ottenimento del token per il monitoraggio: {token_result.stderr}")
            return
            
        token = token_result.stdout.strip()
        headers = {"Authorization": f"Bearer {token}"}
        
        print(f"\n📊 Monitoraggio DAG Run: {dag_run_id}")
        print("   Premi Ctrl+C per interrompere il monitoraggio\n")
        
        while True:
            try:
                # Ottieni lo stato del DAG run
                response = requests.get(
                    f"{api_url}/api/v1/dags/{settings.COMPOSER_DAG_NAME}/dagRuns/{dag_run_id}",
                    headers=headers,
                    timeout=15
                )
                
                if response.status_code == 200:
                    dag_info = response.json()
                    state = dag_info.get('state', 'unknown')
                    start_date = dag_info.get('start_date', 'N/A')
                    end_date = dag_info.get('end_date', 'In corso...')
                    
                    print(f"\r🔄 Stato: {state} | Inizio: {start_date} | Fine: {end_date}", end='', flush=True)
                    
                    if state in ['success', 'failed']:
                        print(f"\n\n{'✅' if state == 'success' else '❌'} DAG completato con stato: {state}")
                        break
                        
                else:
                    print(f"\n❌ Errore nel recupero stato: {response.status_code}")
                    break
                    
                time.sleep(10)  # Attendi 10 secondi prima del prossimo controllo
                
            except requests.exceptions.RequestException as e:
                print(f"\n❌ Errore di connessione durante il monitoraggio: {e}")
                break
                
    except KeyboardInterrupt:
        print("\n\n⏹️  Monitoraggio interrotto dall'utente")
    except Exception as e:
        print(f"\n❌ Errore imprevisto nel monitoraggio: {e}")

def _select_file(directory: str, title: str, file_extension: str = None, exclude_substring: str = None) -> Optional[str]:
    """Funzione di utilità per mostrare un elenco di file e permettere all'utente di sceglierne uno."""
    print(f"\n{title}")
    try:
        all_files = sorted([f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))])
        
        filtered_files = []
        for f in all_files:
            if file_extension and not f.endswith(file_extension):
                continue
            if exclude_substring and exclude_substring in f:
                continue
            filtered_files.append(f)

        if not filtered_files:
            print(f"Nessun file corrispondente ai criteri trovato in {directory}.")
            return None

        for i, filename in enumerate(filtered_files, 1):
            print(f"  {i}) {filename}")

        while True:
            try:
                choice = int(input("Scegli il numero del file da processare (o 0 per annullare): "))
                if 0 <= choice <= len(filtered_files):
                    return filtered_files[choice - 1] if choice > 0 else None
                else:
                    print("Scelta non valida. Riprova.")
            except ValueError:
                print("Input non valido. Inserisci un numero.")
    except FileNotFoundError:
        print(f"ERRORE: La directory '{directory}' non è stata trovata.")
        return None

def _count_csv_rows(file_path: str, has_header: bool) -> Optional[int]:
    """Conta le righe in un file CSV, escludendo l'header se specificato."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            line_count = sum(1 for line in f)
        
        return line_count - 1 if has_header else line_count
    except FileNotFoundError:
        print(f"ATTENZIONE: File dati non trovato al percorso: {file_path}")
        return None
    except Exception as e:
        print(f"ERRORE: Impossibile leggere il file dati '{os.path.basename(file_path)}': {e}")
        return None

def _select_multiple_files(directory: str, title: str, file_extension: str = None) -> Optional[List[str]]:
    """Funzione di utilità per mostrare un elenco di file e permettere all'utente di sceglierne più di uno."""
    print(f"\n{title}")
    try:
        all_files = sorted([f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))])
        
        filtered_files = [f for f in all_files if not file_extension or f.endswith(file_extension)]

        if not filtered_files:
            print(f"Nessun file '{file_extension or ''}' trovato in {directory}.")
            return None

        for i, filename in enumerate(filtered_files, 1):
            print(f"  {i}) {filename}")

        selected_files = []
        selected_indices = set()
        while True:
            try:
                choice_str = input(f"\nScegli i numeri dei file da unire, separati da virgola (es. 1,3,4), oppure 'tutti' per selezionarli tutti. Premi Invio per terminare la selezione: ")
                if not choice_str:
                    if not selected_files:
                        print("Nessun file selezionato. Annullamento.")
                        return None
                    break
                
                if choice_str.lower() == 'tutti':
                    print("Sono stati selezionati tutti i file.")
                    return [os.path.join(directory, f) for f in filtered_files]

                choices = [int(c.strip()) for c in choice_str.split(',')]
                
                newly_selected = []
                valid_selection = True
                for choice in choices:
                    if 1 <= choice <= len(filtered_files):
                        if choice not in selected_indices:
                            selected_indices.add(choice)
                            newly_selected.append(filtered_files[choice - 1])
                        else:
                            print(f"File '{filtered_files[choice - 1]}' già selezionato.")
                    else:
                        print(f"Scelta '{choice}' non valida. Riprova.")
                        valid_selection = False
                        break
                
                if valid_selection:
                    selected_files.extend(newly_selected)
                    print(f"File selezionati al momento: {', '.join(selected_files)}")

            except ValueError:
                print("Input non valido. Inserisci numeri separati da virgola o 'tutti'.")

        return [os.path.join(directory, f) for f in selected_files]

    except FileNotFoundError:
        print(f"ERRORE: La directory '{directory}' non è stata trovata.")
        return None

def _run_monitoring_loop(manager: ComposerManager, dag_id: str, run_id: str):
    """Helper per eseguire il ciclo di monitoraggio di una DAG run."""
    final_states = ['success', 'failed']

    # Controllo di robustezza: verifica che il manager sia stato inizializzato correttamente
    if not manager or not manager.api_url:
        print("\nERRORE CRITICO: Impossibile comunicare con Composer. L'URL dell'API non è stato recuperato.")
        print("Verifica la connessione di rete, la VPN e le impostazioni del progetto GCP.")
        return

    while True:
        try:
            print("\n" + "-"*50)
            run_state = manager.get_dag_run_state(dag_id=dag_id, dag_run_id=run_id)
            if not run_state:
                print("Impossibile recuperare lo stato della run. Interruzione.")
                break
            
            current_state = run_state.get('state', 'unknown').upper()
            print(f"Stato Esecuzione DAG: {current_state} (Run ID: {run_id})")

            if current_state.lower() in final_states:
                print(f"\nEsecuzione DAG terminata con stato: {current_state}")
                print("\nRecupero dei log finali...")
                
                task_instances = manager.get_task_instances(dag_id=dag_id, dag_run_id=run_id)
                if not task_instances:
                    print("Nessuna istanza di task trovata per questa esecuzione.")
                else:
                    for task in task_instances:
                        task_id = task.get('task_id')
                        try_number = task.get('try_number')
                        
                        if not task_id or not try_number:
                            continue

                        print("\n" + "="*20 + f" LOGS PER TASK: {task_id} " + "="*20)
                        logs = manager.get_task_logs(
                            dag_id=dag_id,
                            dag_run_id=run_id,
                            task_id=task_id,
                            task_try_number=try_number
                        )
                        if isinstance(logs, dict) and 'content' in logs:
                            log_content = logs['content']
                            # Aggiunge un'indentazione a ogni riga del log per migliorare la leggibilità
                            for line in log_content.strip().split('\n'):
                                print(f"    {line}")
                        elif isinstance(logs, str):
                            # Fallback se riceviamo una stringa semplice
                            for line in logs.strip().split('\n'):
                                print(f"    {line}")
                        else:
                            print(f"Log non disponibili o vuoti per il task '{task_id}'.")
                    print("\n" + "="*50)
                break

            choice = input("\nPremi 'c' per aggiornare, 'l' per i log, 'u' per uscire: ").lower()
            if choice == 'u':
                print("Ritorno al menu principale.")
                break
            elif choice == 'l':
                task_instances = manager.get_task_instances(dag_id=dag_id, dag_run_id=run_id)
                if task_instances:
                    for task in task_instances:
                        task_id = task.get('task_id')
                        task_state = (task.get('state') or 'unknown').upper()
                        print(f"  - Task: {task_id}, Stato: {task_state}")
                        if task_state in ['RUNNING', 'FAILED', 'SUCCESS']:
                            logs = manager.get_task_logs(dag_id=dag_id, dag_run_id=run_id, task_id=task_id, task_try_number=task.get('try_number', 1))
                            if logs:
                                print(f"    --- Log Recenti per {task_id} ---\n{logs}\n    ------------------")
            
            print("Attesa di 10 secondi...")
            time.sleep(10)
        except KeyboardInterrupt:
            print("\nMonitoraggio interrotto dall'utente.")
            break
        except Exception as e:
            print(f"\nERRORE CRITICO durante il monitoraggio: {e}")
            logging.error(f"Errore non gestito durante il monitoraggio: {e}", exc_info=True)
            break

# --- Funzioni del Menu ---

def merge_data_files_workflow():
    """Workflow interattivo per unire più file CSV."""
    selected_paths = _select_multiple_files(
        directory=settings.FILES_DATA, 
        title="Selezione File Dati da Unire", 
        file_extension=".csv"
    )

    if not selected_paths or len(selected_paths) < 2:
        if selected_paths:
             print("\nERRORE: Devi selezionare almeno due file per poterli unire.")
        return

    print("\nFile selezionati per l'unione:")
    for path in selected_paths:
        print(f"- {os.path.basename(path)}")

    merged_df = merge_csv_files(selected_paths)

    if merged_df is not None:
        print("\nRiepilogo dell'unione:")
        print(f"- Numero di file uniti: {len(selected_paths)}")
        print(f"- Numero totale di righe nel file risultante: {len(merged_df)}")

        while True:
            try:
                confirm = input("\nVuoi procedere e salvare il file unito? (s/n): ").lower()
                if confirm in ['s', 'n']:
                    break
                else:
                    print("Risposta non valida. Inserisci 's' o 'n'.")
            except KeyboardInterrupt:
                print("\nOperazione annullata.")
                return

        if confirm == 's':
            while True:
                output_filename = input("\nInserisci il nome per il nuovo file CSV (senza estensione): ").strip()
                if output_filename:
                    final_filename = f"{output_filename}.csv"
                    output_path = os.path.join(settings.FILES_DATA, final_filename)
                    
                    if os.path.exists(output_path):
                        overwrite = input(f"ATTENZIONE: Il file '{final_filename}' esiste già. Vuoi sovrascriverlo? (s/n): ").lower()
                        if overwrite != 's':
                            print("Salvataggio annullato. Scegli un nome diverso.")
                            continue
                    
                    try:
                        merged_df.to_csv(output_path, index=False)
                        print(f"\nFile unito salvato con successo in: {output_path}")
                        if upload_to_gcs(output_path, f"gs://{settings.GCS_BUCKET_NAME}/{settings.GCS_INPUT_PATH}/{final_filename}", project_id=settings.GCP_PROJECT_ID):
                            print(f"✅ Upload di '{final_filename}' completato con successo.")
                        else:
                            print(f"\n--- ERRORE durante l'upload di '{final_filename}'! ---")
                        break
                    except Exception as e:
                        print(f"ERRORE durante il salvataggio del file: {e}")
                        break
                else:
                    print("Il nome del file non può essere vuoto.")
        else:
            print("\nOperazione annullata dall'utente.")

def run_asset_census_workflow():
    """Workflow interattivo per il censimento degli asset."""
    print("\n--- Workflow: Censimento Asset ---")
    manager = AssetManager()
    assets = []
    report_path = None

    # Determina se usare la cache o eseguire un nuovo censimento
    use_cache = False
    if os.path.exists(manager.cache_file):
        try:
            cache_time = datetime.fromtimestamp(os.path.getmtime(manager.cache_file))
            print(f"File di cache trovato, ultimo aggiornamento: {cache_time.strftime('%Y-%m-%d %H:%M:%S')}")
            
            choice = ''
            while choice not in ['c', 'n']:
                choice = input("Vuoi usare la cache (c) o forzare un nuovo censimento (n)? [c/n]: ").lower()
                if choice not in ['c', 'n']:
                    print("Scelta non valida. Riprova.")
            
            if choice == 'c':
                use_cache = True
        except Exception as e:
            print(f"ERRORE: Impossibile leggere la cache ({e}). Si procederà con un nuovo censimento.")
            use_cache = False

    # Esegui l'azione decisa
    if use_cache:
        print("Caricamento degli asset dalla cache...")
        assets = manager.read_cache()
    else:
        print("Avvio di un nuovo censimento... (potrebbe richiedere tempo)")
        assets, report_path = manager.run_census(force_rebuild=True)

    # Mostra i risultati
    if not assets:
        print("\nNessun asset trovato.")
        return

    # Stampa la conferma di salvataggio se è stato generato un nuovo report
    if report_path:
        print(f"\nReport del censimento salvato con successo in: {report_path}")

    # Visualizzazione tabellare degli asset
    print(tabulate(assets, headers="keys", tablefmt="grid"))
    print(f"\nTotale asset trovati: {len(assets)}")


def list_data_files():
    """Elenca i file nella directory dei dati e permette di selezionarne uno per vederne un'anteprima."""
    print("\n--- Selezione e Anteprima File Dati ---")
    
    selected_file = _select_file(
        directory=settings.FILES_DATA,
        title="Seleziona un file .csv per vederne l'anteprima:",
        file_extension=".csv"
    )

    if not selected_file:
        print("Nessun file selezionato o operazione annullata.")
        return

    try:
        file_path = os.path.join(settings.FILES_DATA, selected_file)
        print(f"\n--- Anteprima di '{selected_file}' (prime 5 righe) ---")
        
        # Legge il CSV con separatori comuni e mostra l'anteprima
        try:
            df = pd.read_csv(file_path, sep=';', header=0, nrows=5, on_bad_lines='skip')
        except Exception:
            df = pd.read_csv(file_path, sep=',', header=0, nrows=5, on_bad_lines='skip')

        print(tabulate(df, headers='keys', tablefmt='grid'))
        print("-" * 40)

    except FileNotFoundError:
        logger.error(f"File non trovato durante il tentativo di anteprima: {file_path}")
        print(f"ERRORE: Il file '{selected_file}' non è stato trovato.")
    except Exception as e:
        logger.error(f"Errore durante la lettura o la visualizzazione dell'anteprima del file '{selected_file}': {e}", exc_info=True)
        print(f"ERRORE: Impossibile mostrare l'anteprima del file. Potrebbe essere corrotto o in un formato non standard.")

def _propose_and_rename_file(directory: str, original_filename: str) -> Optional[str]:
    """
    Controlla un nome di file, propone una versione corretta e, se l'utente
    accetta, rinomina il file e restituisce il nuovo nome.
    """
    is_valid = True
    proposed_filename = original_filename
    error_messages = []

    # 1. Controlla lettere maiuscole e spazi
    if proposed_filename != proposed_filename.lower():
        is_valid = False
        error_messages.append("Il nome del file contiene lettere maiuscole.")
        proposed_filename = proposed_filename.lower()

    if ' ' in proposed_filename:
        is_valid = False
        error_messages.append("Il nome del file contiene spazi.")
        proposed_filename = proposed_filename.replace(' ', '_')

    # 2. Controlla il suffisso di data
    if not re.search(r'_(\d{8})\.[^.]+$', proposed_filename):
        is_valid = False
        error_messages.append("Manca il suffisso di data '_YYYYMMDD'.")
        date_str = input(f"  -> Inserisci la data di partizione per questo file (YYYYMMDD) o lascia vuoto per usare oggi: ").strip()
        if not date_str:
            date_str = datetime.now().strftime('%Y%m%d')
        
        base, ext = os.path.splitext(proposed_filename)
        # Rimuovi eventuali vecchi suffissi di data errati prima di aggiungerne uno nuovo
        base = re.sub(r'_(\d{8})$', '', base)
        proposed_filename = f"{base}_{date_str}{ext}"

    if is_valid:
        return original_filename # Nessuna modifica necessaria

    # 3. Chiede conferma per rinominare con opzioni chiare
    print("\n⚠️  --- VALIDAZIONE NOME FILE FALLITA ---")
    for msg in error_messages:
        print(f"❌ {msg}")
    print("-" * 50)
    print(f"📄 Nome file originale: {original_filename}")
    print(f"✅ Nome file suggerito: {proposed_filename}")
    print("\n🎯 OPZIONI DISPONIBILI:")
    print("  s) Rinomina automaticamente con il nome suggerito")
    print("  m) Inserisci un nome manualmente")
    print("  c) Continua comunque con il file non conforme (sconsigliato)")
    print("  n) Annulla e torna al menu principale")
    
    final_filename = None
    while True:
        choice = input("\nScegli un'opzione (s/m/c/n): ").lower()

        if choice == 's':
            final_filename = proposed_filename.lower()
            break
        elif choice == 'm':
            while True:
                manual_filename = input("  -> Inserisci il nuovo nome del file (lascia vuoto per annullare): ").strip().lower()
                if not manual_filename:
                    print("Operazione annullata.")
                    return None # Annulla tutto

                # Valida il nome inserito manualmente
                # Valida il nome inserito manualmente (anche per lettere maiuscole)
                if ' ' in manual_filename or not re.search(r'_(\d{8})\.[^.]+$', manual_filename) or manual_filename != manual_filename.lower():
                    print("ERRORE: Il nome inserito non è valido. Assicurati che sia tutto in minuscolo, non contenga spazi e termini con '_YYYYMMDD.estensione'.")
                    continue # Chiede di nuovo
                
                final_filename = manual_filename
                break # Nome manuale valido, esce dal ciclo interno
            break # Esce dal ciclo principale
        elif choice == 'c':
            print(f"⚠️  ATTENZIONE: Continuo con il file non conforme: {original_filename}")
            print(f"🔥 Questo potrebbe causare problemi nel workflow BigQuery!")
            logger.warning(f"Utente ha scelto di continuare con file non conforme: {original_filename}")
            return original_filename  # Continua senza rinominare
        elif choice == 'n':
            print("✅ Operazione annullata. Ritorno al menu principale.")
            return None
        else:
            print("❌ Scelta non valida. Usa: s, m, c, o n")

    if not final_filename:
        return None # In caso di annullamento interno

    # 4. Esegue la rinomina con il nome finale scelto
    try:
        original_path = os.path.join(directory, original_filename)
        new_path = os.path.join(directory, final_filename)
        os.rename(original_path, new_path)
        print(f"File rinominato con successo in: {final_filename}")
        return final_filename
    except OSError as e:
        logger.error(f"Impossibile rinominare il file: {e}")
        return None



def generate_metadata_workflow():
    """Workflow interattivo per la generazione dei metadati tramite SIF."""
    print("\n--- Workflow: Generazione Metadati con SIF ---")

    # --- 1. Selezione e Validazione File Dati ---
    data_filename = _select_file(settings.FILES_DATA, "1. Scegli il file dati da processare:", ".csv")
    if not data_filename:
        return

    corrected_filename = _propose_and_rename_file(settings.FILES_DATA, data_filename)
    if not corrected_filename:
        print("Workflow interrotto a causa di nome file non valido.")
        return
    data_filename = corrected_filename

    # --- 2. Selezione File SIF ---
    sif_filename = _select_file(settings.SIF_DIR, "2. Scegli il file SIF di riferimento:", exclude_substring='.json')
    if not sif_filename:
        return

    # --- LOGICA PER RIUTILIZZO SIF JSON ---
    # Manteniamo il nome del file relativo, che verrà poi passato agli args
    final_sif_filename = sif_filename
    base_name, extension = os.path.splitext(sif_filename)
    
    # Controlla solo se il file SIF non è già un JSON
    if extension.lower() in ['.pdf', '.docx', '.txt', '.xlsx']:
        json_sif_path = os.path.join(settings.SIF_METADATA_DIR, base_name + '.json')
        
        if os.path.exists(json_sif_path):
            print(f"\n💡 Trovato file SIF JSON pre-generato: {os.path.basename(json_sif_path)}")
            use_existing = input("   Vuoi usare questo file JSON esistente? (S/n): ").lower().strip()
            
            if use_existing != 'n':
                print(f"✅ Utilizzo del file JSON esistente.")
                final_sif_filename = os.path.basename(json_sif_path) # Usa solo il nome del file JSON
            else:
                print(f"🔄 Il file SIF originale ({sif_filename}) verrà ri-analizzato.")
    # --- FINE LOGICA RIUTILIZZO ---

    # --- 3. Definizione Nome Tabella (entity_logica) ---
    base_name = re.sub(r'_\d{8}$', '', os.path.splitext(data_filename)[0])
    entity_logica = base_name
    print(f"\n3. Il nome della tabella di destinazione (entity_logica) è stato impostato su: '{entity_logica}'")
    if input("   Vuoi modificare questo nome? (s/n): ").lower() == 's':
        while True:
            new_name = input("      -> Inserisci il nuovo nome: ").strip()
            if new_name:
                entity_logica = new_name.lower().replace(' ', '_')
                print(f"   Nome tabella aggiornato a: '{entity_logica}'")
                break
            else:
                print("   ERRORE: Il nome non può essere vuoto.")

    # --- 4. Selezione Template (Opzionale) ---
    template_filename = _select_file(settings.TEMPLATES_DIR, "4. Scegli un file template (opzionale, 0 per saltare):", ".json")
    template_path = os.path.join(settings.TEMPLATES_DIR, template_filename) if template_filename else None

    # --- 5. Inserimento Dataset BigQuery ---
    dataset_id = getattr(settings, 'BIGQUERY_DATASET_ID', None)
    if not dataset_id:
        dataset_id = input("\n5. Inserisci l'ID del Dataset BigQuery di destinazione: ").strip()
        if not dataset_id:
            print("ID del Dataset non fornito. Operazione annullata.")
            return

    # --- 6. Conferma e Avvio ---
    print("\n--- Riepilogo ---")
    print(f"- File Dati: {data_filename}")
    print(f"- File SIF:  {sif_filename}")
    print(f"- Tabella di destinazione: {entity_logica}")
    if template_path:
        print(f"- Template:  {template_filename}")
    if input("\nProcedere con la generazione? (s/n): ").lower() != 's':
        print("Operazione annullata.")
        return

    print("\nAvvio della generazione dei metadati...")
    try:
        print("INFO:root:--- Esecuzione Step: SIF & Analyze ---")

        # Validazione preliminare del nome del file dati
        base_name_data, _ = os.path.splitext(data_filename)
        if not re.search(r'_\d{8}$', base_name_data):
            print(f"ATTENZIONE: Il nome del file dati '{data_filename}' non termina con '_YYYYMMDD'.")
        else:
            print(f"INFO:root:Validazione nome file '{data_filename}' superata.")

        args = Namespace(
            sif=final_sif_filename,  # Usa il nome del file corretto (JSON o originale)
            data=os.path.join(settings.FILES_DATA, data_filename),
            dataset=dataset_id,
            template=template_path,
            partition_date=None,  # Verrà estratto o richiesto
            entity_logica=entity_logica
        )
        
        # Esecuzione degli step
        success = run_sif_step(args)

        if not success:
            print("\n--- ERRORE: Il workflow è fallito. Controllare i log. ---")
        else:
            print("\n--- Workflow completato con successo! ---")

    except Exception as e:
        logger.error(f"Errore critico durante il workflow interattivo: {e}", exc_info=True)
        print(f"\n--- ERRORE: Il workflow è fallito. Controllare i log. ---")

def upload_data_file():
    """Workflow interattivo per l'upload del file dati."""
    file_to_upload = _select_file(settings.FILES_DATA, "--- Scegli il file dati da caricare su GCS ---", ".csv")
    if not file_to_upload:
        print("Operazione annullata.")
        return

    source_path = os.path.join(settings.FILES_DATA, file_to_upload)
    destination_path = f"{settings.GCS_INPUT_PATH}{file_to_upload}"
    
    print(f"\nCaricamento di '{file_to_upload}' su GCS in corso...")
    print(f"Destinazione: {destination_path}")
    
    try:
        command = ['gcloud', 'storage', 'cp', source_path, destination_path]
        subprocess.run(command, check=True, capture_output=True, text=True, encoding='utf-8')
        print("--- Upload completato con successo! ---")
    except FileNotFoundError:
        print("\nERRORE: Il comando 'gcloud storage' non è stato trovato. Assicurati che Google Cloud SDK sia installato e nel PATH.")
    except subprocess.CalledProcessError as e:
        print(f"\n--- ERRORE durante l'upload! ---\ngcloud storage ha restituito un errore (codice: {e.returncode}):\n{e.stderr}")
    except Exception as e:
        print(f"\nSi è verificato un errore imprevisto: {e}")

def upload_metadata_file():
    """Workflow interattivo per l'upload del file metadati."""
    metadata_file = _select_file(
        settings.METADATA_DIR, 
        "Scegli il file di metadati da caricare su GCS:", 
        ".json", 
        exclude_substring="_accepted"
    )
    if not metadata_file:
        print("Operazione annullata.")
        return

    source_path = os.path.join(settings.METADATA_DIR, metadata_file)
    dest1_path = f"{settings.GCS_INPUT_PATH}{metadata_file}"
    base_name = metadata_file.replace('.metadata.json', '')
    accepted_filename = f"{base_name}.metadata.accepted.json"
    dest2_path = f"{settings.GCS_WORK_PATH}{accepted_filename}"

    print(f"\nPreparazione per l'upload di '{metadata_file}':")
    print(f"  1. -> {dest1_path}")
    print(f"  2. -> {dest2_path}")

    try:
        print("\nCaricamento su 'input' in corso...")
        subprocess.run(['gcloud', 'storage', 'cp', source_path, dest1_path], check=True, capture_output=True, text=True, encoding='utf-8')
        print("  -> Upload su 'input' completato.")
        
        print("Caricamento su 'work' in corso...")
        subprocess.run(['gcloud', 'storage', 'cp', source_path, dest2_path], check=True, capture_output=True, text=True, encoding='utf-8')
        print("  -> Upload su 'work' completato.")
        
        print("\n--- Upload dei metadati completato con successo! ---")
    except FileNotFoundError:
        print("\nERRORE: Il comando 'gcloud storage' non è stato trovato.")
    except subprocess.CalledProcessError as e:
        print(f"\n--- ERRORE durante l'upload! ---\ngcloud storage ha restituito un errore (codice: {e.returncode}):\n{e.stderr}")
    except Exception as e:
        print(f"\nSi è verificato un errore imprevisto: {e}")

def run_dag():
    """Workflow interattivo per l'avvio e il monitoraggio della DAG smart_ingestion."""
    print("\n--- Workflow: Attivazione DAG SMART Ingestion ---")
    print(f"  - Project ID:   {settings.COMPOSER_PROJECT_ID}")
    print(f"  - Location:     {settings.COMPOSER_LOCATION}")
    print(f"  - Environment:  {settings.COMPOSER_ENVIRONMENT}")
    print(f"  - DAG Name:     {settings.COMPOSER_DAG_NAME} (smart_ingestion)")
    print(f"  - API URL:      https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com")

    try:
        if input("\nSei sicuro di voler procedere? (s/n): ").lower() != 's':
            print("Operazione annullata.")
            return

        # Usa direttamente le chiamate API testate invece del ComposerManager
        dag_run_id = _trigger_dag_direct_api()

        if not dag_run_id:
            print("\n--- Workflow di attivazione DAG fallito. ---")
            return

        state_manager.save_last_run(settings.COMPOSER_DAG_NAME, dag_run_id)
        print(f"\n--- Attivazione completata. Run ID: {dag_run_id} ---")
        
        if input("Vuoi monitorare l'esecuzione ora? (s/n): ").lower() == 's':
            _monitor_dag_direct_api(dag_run_id)

    except KeyboardInterrupt:
        print("\n\nOperazione annullata dall'utente.")
    except Exception as e:
        print(f"\nERRORE CRITICO durante l'esecuzione della DAG: {e}")

def monitor_last_run_workflow():
    """Workflow per monitorare l'ultima esecuzione della DAG smart_ingestion."""
    logger.info("--- Workflow: Monitoraggio Ultima Esecuzione DAG SMART Ingestion ---")
    print("\n--- Workflow: Monitoraggio Ultima Esecuzione DAG SMART Ingestion ---")
    last_run = state_manager.load_last_run()
    
    if not last_run or 'last_dag_id' not in last_run or 'last_run_id' not in last_run:
        print("Nessuna esecuzione precedente trovata.")
        return

    dag_id = last_run['last_dag_id']
    run_id = last_run['last_run_id']
    
    print(f"Trovata ultima esecuzione: DAG='{dag_id}', Run ID='{run_id}'")
    if input("Vuoi avviare il monitoraggio? (s/n): ").lower() != 's':
        return

    try:
        manager = ComposerManager()
        _run_monitoring_loop(manager, dag_id, run_id)
    except Exception as e:
        print(f"\nERRORE CRITICO durante il monitoraggio: {e}")

def check_bigquery_data():
    """
    Workflow interattivo per la verifica e la riconciliazione dei dati tra CSV,
    tabella RAW e tabella finale su BigQuery.
    Genera un report tabellare che confronta conteggio righe e valori nulli per ogni campo.
    """
    logging.info("--- Avvio Workflow: Verifica e Riconciliazione Dati BigQuery ---")

    metadata_filename = _select_file(
        settings.METADATA_DIR,
        "--- Scegli il file di metadati per la verifica ---",
        file_extension=".metadata.json",
        exclude_substring=".accepted.json"
    )
    if not metadata_filename:
        print("Operazione annullata.")
        return

    metadata_path = os.path.join(settings.METADATA_DIR, metadata_filename)

    try:
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        # --- Estrazione informazioni dai metadati ---
        entity_name_with_ext = metadata.get('entity_name')
        if not entity_name_with_ext:
            print("ERRORE: 'entity_name' non trovato al livello principale dei metadati.")
            return

        # Estrai il nome del file originale (con data) per cercare le statistiche e la tabella raw
        # es. 'openstream_standard_20250710.csv' -> 'openstream_standard_20250710'
        file_base_name_with_date = os.path.splitext(entity_name_with_ext)[0]

        mastercat = metadata.get('mastercat', {})
        dataset_id = mastercat.get('dataset_bigquery')
        if not dataset_id:
            print("ERRORE: 'dataset_bigquery' non trovato in 'mastercat'.")
            return

        # Estrai il nome della tabella finale (senza data) da usare per la tabella FINAL
        # es. 'openstream_standard'
        final_table_id = mastercat.get('entity_hive')
        if not final_table_id:
            print("ERRORE: 'entity_hive' non trovato in 'mastercat'.")
            return

        detailcat_fields = metadata.get('detailcat', [])
        if not detailcat_fields:
            print("ERRORE: Nessun campo trovato nella sezione 'detailcat' dei metadati.")
            return

        # --- Calcolo on-the-fly delle statistiche dal file CSV corrispondente ---
        csv_stats = _calculate_csv_stats_on_the_fly(entity_name_with_ext)
        csv_total_rows = csv_stats.get('total_rows', 'N/A')
        csv_null_counts = csv_stats.get('null_counts', {})

        # La tabella RAW ha la data nel nome
        raw_table_id = f"{file_base_name_with_date}_raw"
        project_id = settings.GCP_PROJECT_ID

        print(f"\nVerifica in corso per l'entità: {file_base_name_with_date}")
        print(f"Progetto: {project_id}, Dataset: {dataset_id}")
        print("-" * 50)

        bq_manager = BigQueryManager(project_id=project_id)

        def get_bq_stats(target_dataset_id, target_table_id, fields):
            table_ref = f"`{project_id}.{target_dataset_id}.{target_table_id}`"
            if not bq_manager.table_exists(target_dataset_id, target_table_id):
                return None, {field['column_name']: 'N/A' for field in fields}

            select_clauses = ["COUNT(*) as total_rows"]
            select_clauses.extend([f"COUNTIF({field['column_name']} IS NULL) as null_{field['column_name']}" for field in fields])
            query = f"SELECT {', '.join(select_clauses)} FROM {table_ref}"
            stats_df = bq_manager.query_to_dataframe(query)

            if stats_df is None or stats_df.empty:
                return 0, {field['column_name']: 'Error' for field in fields}
            
            results = stats_df.iloc[0].to_dict()
            total_rows = results.get('total_rows', 0)
            null_counts = {field['column_name']: results.get(f"null_{field['column_name']}", "Error") for field in fields}
            return total_rows, null_counts

        print("Recupero statistiche dalla tabella RAW...")
        raw_total_rows, raw_null_counts = get_bq_stats(dataset_id, raw_table_id, detailcat_fields)
        
        print("Recupero statistiche dalla tabella FINAL...")
        final_total_rows, final_null_counts = get_bq_stats(dataset_id, final_table_id, detailcat_fields)

        reconciliation_data = []
        headers = ["Campo", "CSV Rows", "CSV Nulls", "RAW Rows", "RAW Nulls", "FINAL Rows", "FINAL Nulls", "Stato"]

        for field in detailcat_fields:
            field_name = field['column_name']
            # Le statistiche sui nulli per il CSV vengono lette dal file _statistics.json.
            # I nomi dei campi sono già normalizzati in minuscolo.
            csv_null = csv_null_counts.get(field_name.lower(), 'N/A')
            raw_null = raw_null_counts.get(field_name, 'N/A')
            final_null = final_null_counts.get(field_name, 'N/A')

            status = "OK"
            # Confronta i conteggi dei nulli come interi se possibile
            try:
                if csv_null != 'N/A' and raw_null != 'N/A' and final_null != 'N/A':
                    if int(csv_null) != int(raw_null) or int(raw_null) != int(final_null):
                        status = "WARN (Nulls)"
                elif csv_null != raw_null or raw_null != final_null:
                    status = "WARN (Nulls)"
            except (ValueError, TypeError):
                 if csv_null != raw_null or raw_null != final_null:
                    status = "WARN (Nulls)"

            # Il controllo sulle righe ha la precedenza
            if csv_total_rows != 'N/A' and raw_total_rows is not None and final_total_rows is not None:
                if int(csv_total_rows) != int(raw_total_rows) or int(raw_total_rows) != int(final_total_rows):
                    status = "WARN (Rows)"

            reconciliation_data.append([
                field_name, csv_total_rows, csv_null,
                raw_total_rows if raw_total_rows is not None else "N/A", raw_null,
                final_total_rows if final_total_rows is not None else "N/A", final_null,
                status
            ])

        print("\n\n--- Report di Riconciliazione Dati ---")
        print(tabulate(reconciliation_data, headers=headers, tablefmt="psql"))
        print("\n--- Fine Report ---\n")
        print("NOTE:")
        print(" - 'N/A' indica che la tabella non esiste o non è stato possibile recuperare il dato.")
        print(" - 'WARN (Rows)' indica una discrepanza nel conteggio totale delle righe tra le fonti.")
        print(" - 'WARN (Nulls)' indica una discrepanza nel conteggio dei valori nulli per quel campo.")

    except FileNotFoundError as e:
        print(f"ERRORE: File non trovato: {e}")
    except json.JSONDecodeError:
        print(f"ERRORE: Il file di metadati '{metadata_filename}' non è un JSON valido.")
    except Exception as e:
        print(f"\nERRORE CRITICO durante la verifica su BigQuery: {e}")
        logging.error(f"Errore in check_bigquery_data: {e}", exc_info=True)


def _calculate_csv_stats_on_the_fly(data_filename: str) -> dict:
    """Calcola le statistiche (conteggio righe e nulli) direttamente dal file CSV.

    Args:
        data_filename (str): Il nome del file dati (es. 'openstream_standard_20250710.csv').

    Returns:
        dict: Un dizionario con 'total_rows' e 'null_counts'.
    """
    stats = {'total_rows': 'N/A', 'null_counts': {}}
    data_filepath = os.path.join(settings.FILES_DATA, data_filename)

    if not os.path.exists(data_filepath):
        logging.warning(f"File dati non trovato: {data_filepath}. Impossibile calcolare le statistiche CSV.")
        return stats

    try:
        logging.info(f"Calcolo statistiche on-the-fly dal file: {data_filepath}")
        # Usiamo pandas per leggere il CSV e calcolare le statistiche
        df = pd.read_csv(data_filepath, sep=';', encoding='utf-8', low_memory=False, na_values=['', 'NA', 'N/A'])
        
        # Conteggio totale delle righe
        total_rows = len(df)
        
        # Conteggio dei valori nulli per colonna
        null_counts = df.isnull().sum().to_dict()
        
        # Converte i conteggi da tipi numpy a int standard e normalizza le chiavi in minuscolo
        sanitized_null_counts = {str(col).lower(): int(count) for col, count in null_counts.items()}

        stats['total_rows'] = total_rows
        stats['null_counts'] = sanitized_null_counts
        return stats

    except Exception as e:
        logging.error(f"Errore durante il calcolo delle statistiche da {data_filepath}: {e}", exc_info=True)
    else:
        print(f"ATTENZIONE: Nessun file di report di conformità trovato per '{base_entity_name}'.")
        return {'total_rows': 'N/A', 'null_counts': {}}

def run_authentication():
    """Esegue il processo di autenticazione gcloud."""
    print("\n--- Esecuzione Autenticazione Google Cloud ---")
    try:
        command = ['gcloud', 'auth', 'application-default', 'login']
        print(f"Esecuzione del comando: {' '.join(command)}")
        print("Si aprirà una finestra del browser per completare l'autenticazione.")
        subprocess.run(command, check=True)
        print("\n--- Autenticazione completata con successo. ---")
    except FileNotFoundError:
        print("\nERRORE: Il comando 'gcloud' non è stato trovato. Assicurati che Google Cloud SDK sia installato e nel PATH.")
    except subprocess.CalledProcessError as e:
        print(f"\n--- ERRORE durante l'autenticazione! ---\ngcloud storage ha restituito un errore (codice: {e.returncode}):\n{e.stderr}")
    except Exception as e:
        print(f"\nSi è verificato un errore imprevisto: {e}")

def test_gcs_connectivity_workflow():
    """Testa la connettività e i permessi GCS."""
    print("\n=== Test Connettività Google Cloud Storage ===")
    print("Questo test verificherà:")
    print("1. Accesso al progetto Google Cloud")
    print("2. Accessibilità del bucket GCS")
    print("3. Permessi di scrittura sul bucket")
    print("\nConfigurazione corrente:")
    print(f"  - Progetto: {settings.GCP_PROJECT_ID}")
    print(f"  - Bucket: {settings.GCS_BUCKET_NAME}")
    
    input("\nPremi INVIO per avviare il test...")
    
    try:
        # Esegui il test di connettività
        results = test_gcs_connectivity(settings.GCP_PROJECT_ID, settings.GCS_BUCKET_NAME)
        
        print("\n=== Risultati Test ===")
        
        # Mostra i risultati in formato tabella
        test_results = [
            ["Accesso Progetto", "✅ OK" if results['project_accessible'] else "❌ ERRORE"],
            ["Accesso Bucket", "✅ OK" if results['bucket_accessible'] else "❌ ERRORE"],
            ["Permessi Scrittura", "✅ OK" if results['write_permissions'] else "❌ ERRORE"]
        ]
        
        print(tabulate(test_results, headers=["Test", "Stato"], tablefmt="grid"))
        
        # Mostra il risultato complessivo
        if results['success']:
            print("\n🎉 SUCCESSO: Tutti i test di connettività sono stati superati!")
            print("La configurazione GCS è corretta e funzionante.")
        else:
            print("\n⚠️  ATTENZIONE: Alcuni test hanno fallito.")
            print("\nErrori rilevati:")
            for i, error in enumerate(results['errors'], 1):
                print(f"  {i}. {error}")
            
            print("\n💡 Suggerimenti per risolvere i problemi:")
            if not results['project_accessible']:
                print("  - Verifica che Google Cloud SDK sia installato e configurato")
                print("  - Esegui: gcloud auth login")
                print("  - Esegui: gcloud config set project YOUR_PROJECT_ID")
            
            if not results['bucket_accessible']:
                print("  - Verifica che il bucket esista nel progetto specificato")
                print("  - Controlla i permessi di accesso al bucket")
                print("  - Verifica che non ci siano restrizioni VPC Service Controls")
            
            if not results['write_permissions']:
                print("  - Verifica di avere i permessi 'Storage Object Creator' sul bucket")
                print("  - Controlla le policy IAM del bucket")
        
        print("\n" + "="*60)
        
    except Exception as e:
        print(f"\n❌ ERRORE CRITICO durante il test di connettività: {e}")
        logger.error(f"Errore test connettività GCS: {e}", exc_info=True)
    
    input("\nPremi INVIO per tornare al menu principale...")

def exit_program():
    """Esce dal programma."""
    print("\nGrazie per aver utilizzato SMART Ingestion Gemini!")
    print("Arrivederci! 👋")
    exit(0)

def run_agentspace_import_workflow():
    """Workflow per avviare una sincronizzazione (import) per un data store."""
    print("\n--- Seleziona un Data Store per la Sincronizzazione ---")
    data_stores = list_data_stores()
    if not data_stores:
        print("Nessun data store trovato.")
        return

    options = [{'id': ds.get('name', '').split('/')[-1], 'name': ds.get('displayName', 'N/A')} for ds in data_stores]
    selected_ds = _prompt_selection_from_list(options, "Seleziona il Data Store da sincronizzare:", display_key='name')

    if not selected_ds:
        print("Nessun data store selezionato. Annullamento.")
        return

    print("\n--- Scegli il tipo di Sincronizzazione ---")
    sync_options = [
        {'key': 'incremental', 'name': 'Incrementale (solo nuovi file)'},
        {'key': 'full', 'name': 'Completa (re-indicizza tutti i file)'}
    ]
    selected_sync = _prompt_selection_from_list(sync_options, "Scegli la modalità:", display_key='name')

    if not selected_sync:
        print("Nessuna modalità selezionata. Annullamento.")
        return

    full_refresh = (selected_sync['key'] == 'full')
    selected_id = selected_ds['id']
    
    result = run_datastore_import(selected_id, full_refresh)

    if result:
        run_name = result.get('name', 'N/A').split('/')[-1]
        state = result.get('state', 'N/A')
        print("\n--- Risultato Avvio Sincronizzazione ---")
        print(f"  Stato: {state}")
        print(f"  Run ID: {run_name}")
        print("-----------------------------------------")
        print("Puoi monitorare lo stato dall'opzione 'Elenco Importazioni per Data Store'.")
    else:
        print("\nNon è stato possibile avviare la sincronizzazione. Controlla i log per maggiori dettagli.")

def list_agentspace_imports_workflow():
    """Workflow per elencare le importazioni per un data store specifico."""
    print("\n--- Seleziona un Data Store ---")
    data_stores = list_data_stores()
    if not data_stores:
        print("Nessun data store trovato.")
        return

    # Estraggo l'ID breve e il nome visualizzato per la selezione
    options = []
    for ds in data_stores:
        display_name = ds.get('displayName', 'N/A')
        full_id = ds.get('name', 'N/A')
        simple_id = full_id.split('/')[-1]
        options.append({'id': simple_id, 'name': display_name})

    selected_ds = _prompt_selection_from_list(options, "Seleziona il Data Store di cui visualizzare la cronologia:", display_key='name')

    if not selected_ds:
        print("Nessun data store selezionato. Annullamento.")
        return

    selected_id = selected_ds['id']
    runs = list_connector_runs(selected_id)

    if runs:
        print(f"\n--- Cronologia Importazioni per: {selected_ds['name']} ---")
        table_data = []
        for run in sorted(runs, key=lambda x: x.get('startTime'), reverse=True):
            full_run_id = run.get('name', '')
            simple_run_id = full_run_id.split('/')[-1]
            state = run.get('state', 'N/A')
            start_time = run.get('startTime', 'N/A').replace('T', ' ').split('.')[0]
            end_time = run.get('endTime', 'N/A').replace('T', ' ').split('.')[0]
            table_data.append([simple_run_id, state, start_time, end_time])
        
        headers = ["Run ID", "Stato", "Inizio", "Fine"]
        print(tabulate(table_data, headers=headers, tablefmt="grid"))
    else:
        print(f"Nessuna importazione trovata per il data store {selected_id}.")

def list_agentspace_datastores_workflow():
    """Workflow per elencare i data store di Agentspace."""
    data_stores = list_data_stores()
    if data_stores:
        print("\n--- Elenco Data Store Agentspace ---")
        for ds in data_stores:
            display_name = ds.get('displayName', 'N/A')
            # L'ID completo è nella chiave 'name'
            full_id = ds.get('name', 'N/A')
            # Estraiamo solo l'ID finale
            simple_id = full_id.split('/')[-1]
            print(f"  - Nome: {display_name} (ID: {simple_id})")
        print("-------------------------------------")
    else:
        print("Nessun data store da visualizzare.")

def select_metadata_file():
    """Funzione helper per selezionare un file di metadati."""
    return _select_file(settings.METADATA_DIR, "--- Scegli il file di metadati ---", ".metadata.json")

def _collect_policy_decisions(metadata):
    """Raccoglie le decisioni sulla policy per ogni campo in modo interattivo."""
    logger.info("--- Avvio Generazione Policy di Accesso Dati ---")

    # 1. Seleziona il file di metadati
    metadata_filename = select_metadata_file()
    if not metadata_filename:
        return

    metadata_filepath = os.path.join(settings.METADATA_DIR, metadata_filename)

    try:
        with open(metadata_filepath, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error(f"Errore durante la lettura del file di metadati {metadata_filepath}: {e}")
        return

    fields = metadata.get('detailcat', [])
    if not fields:
        logger.warning("Nessun campo trovato nel file di metadati. Impossibile procedere.")
        return

    # 2. Raccogli le decisioni di masking dall'utente usando la chiave corretta
    policy_decisions = []
    print("\n--- Definizione Policy di Masking ---")
    print("Per ogni campo, inserisci 'Y' per applicare il masking, 'N' per non applicarlo.")

    for field in fields:
        column_name = field.get('column_name', 'N/A')
        while True:
            choice = input(f"  - Mascherare il campo '{column_name}'? (Y/N): ").upper()
            if choice in ['Y', 'N']:
                break
            print("Input non valido. Inserisci 'Y' o 'N'.")
        
        policy_decisions.append({
            'column_name': column_name, # CHIAVE CORRETTA
            'masked': choice == 'Y'
        })

    # 3. Mostra un riepilogo e salva le policy
    print("\n--- Riepilogo Policy di Masking ---")
    table_data = [[d['column_name'], 'MASKED' if d['masked'] else 'NOT MASKED'] for d in policy_decisions]
    print(tabulate(table_data, headers=['Campo', 'Policy'], tablefmt='grid'))

    # 4. Salva le decisioni in un file JSON
    try:
        os.makedirs(settings.POLICIES_DIR, exist_ok=True)
        base_name = os.path.basename(metadata_filepath).replace('.metadata.json', '')
        policy_filename = f"{base_name}.policies.json"
        policy_filepath = os.path.join(settings.POLICIES_DIR, policy_filename)

        with open(policy_filepath, 'w', encoding='utf-8') as f:
            json.dump(policy_decisions, f, indent=4)
        
        logger.info(f"Policy di accesso salvate con successo in: {policy_filepath}")

        # 5. Chiedi se generare gli SQL
        generate_sql_choice = input("\nVuoi generare i file SQL per l'inserimento in BigQuery? (Y/N): ").upper()
        if generate_sql_choice == 'Y':
            # Non è più necessaria alcuna ridenominazione
            _generate_policy_sql(policy_decisions, metadata, base_name)

    except Exception as e:
        logger.error(f"Errore durante la creazione della policy: {e}", exc_info=True)
    return policy_decisions

def _select_policy_file():
    """Funzione helper per selezionare un file di policy .json esistente."""
    return _select_file(settings.POLICIES_DIR, "--- Scegli il file di policy esistente ---", ".policies.json")

def _generate_sql_from_existing_policy():
    """Genera SQL partendo da un file di policy JSON esistente."""
    logger.info("--- Generazione SQL da Policy Esistente ---")

    # 1. Seleziona il file di policy
    policy_filename = _select_policy_file()
    if not policy_filename:
        return

    policy_filepath = os.path.join(settings.POLICIES_DIR, policy_filename)
    base_name = policy_filename.replace('.policies.json', '')
    
    # 2. Ricava e carica il file di metadati corrispondente
    metadata_filename = f"{base_name}.metadata.json"
    metadata_filepath = os.path.join(settings.METADATA_DIR, metadata_filename)

    try:
        with open(policy_filepath, 'r', encoding='utf-8') as f:
            policy_decisions = json.load(f)
        
        with open(metadata_filepath, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
            
    except FileNotFoundError as e:
        logger.error(f"File necessario non trovato: {e}. Assicurarsi che sia il file di policy che quello di metadati ({metadata_filename}) esistano.")
        return
    except json.JSONDecodeError as e:
        logger.error(f"Errore di decodifica JSON durante la lettura di un file: {e}")
        return

    # 3. Chiama la funzione di generazione SQL
    # Assicuro la coerenza dei dati passati alla funzione di generazione SQL
    _generate_policy_sql(policy_decisions, metadata, base_name)

def generate_access_policy():
    """Gestisce la generazione interattiva delle policy di accesso ai dati."""
    # Questa funzione ora funge da wrapper per mantenere la coerenza del menu.
    # DEPRECATA: L'opzione 9 ora punta direttamente al workflow corretto.
    # Mantenuta per retrocompatibilità se chiamata da altre parti del codice.
    print("\n[INFO] L'opzione 8 è stata unita alla 9. Avvio del workflow corretto...")
    generate_policy_from_metadata_workflow()

def _legacy_generate_access_policy():
    """DEPRECATA: Gestisce la generazione interattiva delle policy di accesso ai dati."""
    menu_options = {
        '1': ("Crea una nuova policy di accesso dati", generate_policy_from_metadata_workflow),
        '2': ("Modifica una policy di accesso dati esistente", _update_data_access_policy),
        '3': ("Genera SQL da una policy JSON esistente", _generate_sql_from_existing_policy),
        '0': ("Torna al menu principale", None)
    }



def _collect_policy_decisions(metadata):
    """Raccoglie le decisioni sulla policy per ogni campo in modo interattivo."""
    entity_name = metadata.get('mastercat', {}).get('entity_hive', 'N/A')
    policy_decisions = []
    fields = metadata.get('fields', [])
    print(f"\n--- Configurazione Policy per '{entity_name}' ---")
    print("Per ogni campo, decidi se applicare il masking.")

    for field in fields:
        column_name = field.get('name')
        if not column_name:
            continue

        while True:
            action = input(f"  - Campo '{column_name}': vuoi applicare il masking? (s/n/q per uscire): ").lower().strip()
            if action in ['s', 'n', 'q']:
                break
            print("Risposta non valida. Inserisci 's' per sì, 'n' per no, o 'q' per annullare.")

        if action == 'q':
            logger.warning("Operazione annullata dall'utente.")
            return None
        
        is_masked = (action == 's')
        policy_decisions.append({
            'column_name': column_name,
            'masked': is_masked
        })
    return policy_decisions

def generate_policy_from_metadata_workflow():
    """Workflow interattivo per la generazione di script di policy basati su metadati."""
    print("\n--- Workflow: Generazione Script Policy da Metadati ---")

    # 1. Selezione del file di metadati
    metadata_filename = _select_file(
        settings.METADATA_DIR,
        "--- Scegli il file di metadati per cui generare la policy ---",
        file_extension=".metadata.json",
        exclude_substring=".accepted.json"
    )
    if not metadata_filename:
        print("Operazione annullata.")
        return

    # 2. Caricamento e validazione dei metadati
    try:
        metadata_path = os.path.join(settings.METADATA_DIR, metadata_filename)
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        base_name = metadata_filename.replace('.metadata.json', '')

    except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        print(f"Errore durante la lettura del file di metadati {metadata_filename}: {e}")
        return

    # 3. Decisione interattiva sulle policy per ogni campo
    policy_decisions = _collect_policy_decisions(metadata)
    if policy_decisions is None:
        return  # Operazione annullata dall'utente

    # 4. Salvataggio delle decisioni su un file .policies.json
    policy_file_path = os.path.join(settings.POLICIES_DIR, f"{base_name}.policies.json")
    try:
        os.makedirs(settings.POLICIES_DIR, exist_ok=True)
        with open(policy_file_path, 'w', encoding='utf-8') as f:
            json.dump(policy_decisions, f, indent=4)
        print(f"\n[+] File di configurazione policy salvato in: {policy_file_path}")
    except IOError as e:
        print(f"ERRORE: Impossibile scrivere il file di policy: {e}")
        return

    # 5. Generazione dei file SQL
    _generate_policy_sql(policy_decisions, metadata, base_name)

    print(f"\n[+] File di policy SQL generati con successo nella cartella: {settings.POLICIES_DIR}")

def scan_bigquery_policies():
    """Scansiona e visualizza le policy di accesso per una specifica tabella, selezionata tramite file di metadati."""
    print("\n--- Scansione Policy di Accesso Dati su BigQuery per Tabella Specifica ---")

    # 1. Seleziona il file di metadati
    metadata_filename = _select_file(
        directory=settings.METADATA_DIR,
        title="Seleziona il file di metadati per cui vuoi verificare le policy:",
        file_extension=".metadata.json"
    )
    if not metadata_filename:
        print("Operazione annullata.")
        return

    # 2. Carica i metadati e ottieni il nome della tabella
    try:
        metadata_path = os.path.join(settings.METADATA_DIR, metadata_filename)
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        table_name = metadata['entity_logica']
        print(f"\nRecupero policy per la tabella: {table_name}")
    except (FileNotFoundError, KeyError, json.JSONDecodeError) as e:
        logger.error(f"Impossibile leggere o interpretare il file di metadati '{metadata_filename}': {e}")
        print(f"ERRORE: File di metadati non valido o illeggibile.")
        return

    # 3. Esegui la query filtrata
    try:
        bq_manager = BigQueryManager()
        project_id = settings.GCP_PROJECT_ID
        dataset_id = settings.BIGQUERY_METADATA_DATASET

        query = f"""
            SELECT
                p.id as policy_id,
                p.table_pol as table_name,
                p.column_name,
                p.mask as is_masked,
                ass.profile_name
            FROM
                `{project_id}.{dataset_id}.policy_gcp` AS p
            LEFT JOIN
                `{project_id}.{dataset_id}.policy_profile_ass_gcp` AS ass
            ON
                p.id = ass.policy_id
            WHERE
                LOWER(p.table_pol) = LOWER('{table_name}')
            ORDER BY
                ass.profile_name, p.column_name
        """

        print("Esecuzione query per recuperare le policy...")
        results_df = bq_manager.query_to_dataframe(query)

        if results_df is None or results_df.empty:
            print(f"Nessuna policy di accesso trovata per la tabella '{table_name}'.")
            return

        print(f"\n--- Report Policy di Accesso per la Tabella: {table_name} ---")
        print(tabulate(results_df, headers='keys', tablefmt='grid'))

    except Exception as e:
        logger.error(f"Errore durante la scansione delle policy su BigQuery: {e}", exc_info=True)
        print(f"ERRORE: Impossibile completare la scansione delle policy. Controlla i log per i dettagli.")

def update_existing_policy():
    """Workflow interattivo per modificare una policy di accesso esistente su BigQuery."""
    print("\n--- Modifica Policy di Accesso Dati Esistente ---")

    # 1. Seleziona e carica i metadati per identificare la tabella
    metadata_filename = _select_file(
        directory=settings.METADATA_DIR,
        title="Seleziona il file di metadati della tabella da modificare:",
        file_extension=".metadata.json"
    )
    if not metadata_filename:
        print("Operazione annullata.")
        return

    try:
        metadata_path = os.path.join(settings.METADATA_DIR, metadata_filename)
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        table_name = metadata['entity_logica']
    except (FileNotFoundError, KeyError, json.JSONDecodeError) as e:
        logger.error(f"Impossibile leggere il file di metadati '{metadata_filename}': {e}")
        print("ERRORE: File di metadati non valido.")
        return

    # 2. Recupera e visualizza le policy esistenti per la tabella
    try:
        bq_manager = BigQueryManager()
        project_id = settings.GCP_PROJECT_ID
        dataset_id = settings.BIGQUERY_METADATA_DATASET
        policy_table = f'`{project_id}.{dataset_id}.policy_gcp`'

        query = f"SELECT id as policy_id, column_name, mask as is_masked FROM {policy_table} WHERE LOWER(table_pol) = LOWER('{table_name}') ORDER BY column_name"
        
        policies_df = bq_manager.query_to_dataframe(query)

        if policies_df is None or policies_df.empty:
            print(f"Nessuna policy trovata per la tabella '{table_name}'. Impossibile procedere.")
            return

        print(f"\n--- Policy Esistenti per la Tabella: {table_name} ---")
        print(tabulate(policies_df, headers='keys', tablefmt='grid', showindex=True))

        # 3. Scegli la policy da modificare
        while True:
            try:
                choice = int(input("\nScegli il numero della policy da modificare (o -1 per annullare): "))
                if choice == -1:
                    print("Operazione annullata.")
                    return
                if 0 <= choice < len(policies_df):
                    break
                else:
                    print("Scelta non valida. Riprova.")
            except ValueError:
                print("Input non valido. Inserisci un numero.")

        selected_policy = policies_df.iloc[choice]
        policy_id = selected_policy['policy_id']
        current_mask_status = str(selected_policy['is_masked']).upper() == 'TRUE'

        # 4. Conferma e costruisci la query di UPDATE
        new_mask_status = not current_mask_status
        action_text = "DISATTIVARE" if current_mask_status else "ATTIVARE"
        
        confirm = input(f"La policy per la colonna '{selected_policy['column_name']}' è attualmente {'ATTIVA' if current_mask_status else 'NON ATTIVA'}.\nVuoi {action_text} il mascheramento? (s/n): ").lower()

        if confirm != 's':
            print("Modifica annullata.")
            return

        update_query = f"UPDATE {policy_table} SET mask = '{str(new_mask_status)}' WHERE id = '{policy_id}'"

        # 5. Esegui l'aggiornamento
        print("\nEsecuzione aggiornamento su BigQuery...")
        success = bq_manager.execute_dml_query(update_query)

        if success:
            print("\n[+] Successo! La policy è stata aggiornata correttamente.")
        else:
            print("\n[-] ERRORE: L'aggiornamento della policy non è riuscito. Controlla i log per i dettagli.")

    except Exception as e:
        logger.error(f"Errore durante il workflow di modifica policy: {e}", exc_info=True)
        print(f"ERRORE: Si è verificato un problema imprevisto. Controlla i log.")

def _prompt_selection_from_list(options: list, title: str, display_key=None) -> Optional[Any]:
    """Funzione helper per mostrare una lista di opzioni e chiedere una selezione."""
    print(f"\n{title}")
    for i, option in enumerate(options):
        display_text = option[display_key] if display_key else option
        print(f"  [{i}] {display_text}")
    
    while True:
        try:
            choice_str = input("Scegli un'opzione (o lascia vuoto per annullare): ")
            if not choice_str:
                print("Operazione annullata.")
                return None
            choice = int(choice_str)
            if 0 <= choice < len(options):
                return choice
            else:
                print("Scelta non valida. Riprova.")
        except ValueError:
            print("Input non valido. Inserisci un numero.")

def _browse_and_select_items(base_path: str) -> list[str]:
    """Permette la navigazione interattiva di directory e la selezione di file/cartelle con un'interfaccia migliorata."""
    current_path = os.path.abspath(base_path)
    selected_items = []

    while True:
        print(f"\n--- Navigazione in: {current_path} ---")
        try:
            items = sorted(os.listdir(current_path))
        except FileNotFoundError:
            print("ERRORE: Directory non trovata.")
            return []

        # Costruisci la lista delle opzioni navigabili
        options = []
        # Aggiungi l'opzione per tornare alla directory genitore
        if os.path.abspath(current_path) != os.path.abspath(base_path):
            options.append(("[..]", "Parent Directory"))
        
        # Aggiungi directory e file
        dirs = [d for d in items if os.path.isdir(os.path.join(current_path, d))]
        files = [f for f in items if os.path.isfile(os.path.join(current_path, f))]
        options.extend([(f"[{d}]", "Directory") for d in dirs])
        options.extend([(f, "File") for f in files])

        # Mostra le opzioni con un indicatore per gli elementi già selezionati
        print("Elementi già selezionati sono marcati con '*'")
        for i, (name, item_type) in enumerate(options):
            full_path = os.path.join(current_path, name.strip('[]'))
            indicator = "*" if full_path in selected_items else " "
            print(f"  [{i}] {indicator} {name:<48} ({item_type})")

        prompt = "\nScegli un'opzione per navigare, o numeri separati da virgola per selezionare (es. 1,3,5). Lascia vuoto per concludere: "
        choice_str = input(prompt)

        if not choice_str:
            break  # Fine selezione

        try:
            indices = [int(i.strip()) for i in choice_str.split(',')]
            
            for idx in indices:
                if not 0 <= idx < len(options):
                    print(f"Scelta '{idx}' non valida. Ignorata.")
                    continue

                chosen_name, chosen_type = options[idx]

                if chosen_type == "Parent Directory":
                    current_path = os.path.dirname(current_path)
                    # Se navighiamo, annulliamo le altre selezioni di questa tornata per evitare confusione
                    selected_items = [] # Resetta per evitare di aggiungere file da una dir precedente
                    break 

                clean_name = chosen_name.strip('[]')
                selected_path = os.path.join(current_path, clean_name)
                
                if selected_path not in selected_items:
                    selected_items.append(selected_path)
                    print(f"Aggiunto: {selected_path}")
                else:
                    # Non rimuove più, informa solo l'utente
                    print(f"Già selezionato: {selected_path}")
            else:
                # Se il ciclo non è stato interrotto dalla navigazione, continua normalmente
                continue

        except ValueError:
            print("Input non valido. Inserisci solo numeri e virgole.")

    return selected_items

def concatenate_data_files():
    """Workflow interattivo per unire più file dati con lo stesso tracciato, da file singoli o da cartelle."""
    print("\n--- Workflow: Unisci File Dati ---")

    selected_files = []  # Memorizza i percorsi completi dei file
    first_header = None

    while True:
        # Elenca cartelle e file CSV nella directory principale
        items = os.listdir(settings.FILES_DATA)
        available_items = [item for item in items if os.path.isdir(os.path.join(settings.FILES_DATA, item)) or item.endswith('.csv')]
        
        # Filtra gli elementi già processati (per evitare loop infiniti con le cartelle)
        # Questo è un po' grezzo, si potrebbe migliorare tenendo traccia dei file specifici
        # Ma per ora, semplicemente non mostriamo i file singoli già selezionati.
        available_items = [item for item in available_items if os.path.join(settings.FILES_DATA, item) not in selected_files]

        if not available_items:
            if not selected_files:
                print("Nessuna cartella o file CSV trovato nella directory dei dati.")
                return
            else:
                print("Nessun altro elemento da aggiungere.")
                break

        print("\nElementi disponibili:")
        for i, item_name in enumerate(available_items, 1):
            item_type = "Cartella" if os.path.isdir(os.path.join(settings.FILES_DATA, item_name)) else "File"
            print(f"  {i}) {item_name} [{item_type}]")
        
        try:
            choice_str = input(f"Scegli un elemento (1-{len(available_items)}), 'f' per finire, 'c' per cancellare: ")
            
            if choice_str.lower() == 'f':
                if len(selected_files) < 1: # Ora basta un file se è in una cartella
                    print("Devi selezionare almeno un file o una cartella.")
                    continue
                break
            
            if choice_str.lower() == 'c':
                print("Selezione cancellata.")
                selected_files = []
                first_header = None
                continue

            choice = int(choice_str)
            if not 1 <= choice <= len(available_items):
                print("Scelta non valida.")
                continue

            chosen_item = available_items[choice - 1]
            item_path = os.path.join(settings.FILES_DATA, chosen_item)

            files_to_process = []
            if os.path.isdir(item_path):
                print(f"Analisi della cartella '{chosen_item}'...")
                files_in_dir = [os.path.join(item_path, f) for f in os.listdir(item_path) if f.endswith('.csv')]
                if not files_in_dir:
                    print(f"Nessun file CSV trovato nella cartella '{chosen_item}'.")
                    continue
                files_to_process.extend(files_in_dir)
            else: # È un file singolo
                files_to_process.append(item_path)

            # Processa i file trovati (sia da cartella che singolo)
            for file_path in files_to_process:
                with open(file_path, 'r', encoding='utf-8') as f:
                    current_header = f.readline().strip().split(';')

                if first_header is None:
                    first_header = current_header
                    selected_files.append(file_path)
                    print(f"'{os.path.basename(file_path)}' aggiunto. Header di riferimento impostato.")
                elif current_header == first_header:
                    if file_path not in selected_files:
                        selected_files.append(file_path)
                        print(f"'{os.path.basename(file_path)}' aggiunto. L'header corrisponde.")
                else:
                    print(f"ERRORE: L'header di '{os.path.basename(file_path)}' non corrisponde. Impossibile aggiungere.")
                    print(f"Header atteso: {first_header}")
                    print(f"Header trovato:  {current_header}")
                    # Se un file in una cartella non è valido, potremmo voler interrompere o continuare
                    # Per ora, semplicemente lo saltiamo

        except ValueError:
            print("Input non valido. Inserisci un numero, 'f' o 'c'.")

    if not selected_files:
        print("Nessun file valido selezionato. Operazione annullata.")
        return

    print("\n--- Riepilogo ---")
    print("I seguenti file verranno uniti:")
    for f_path in selected_files:
        print(f"- {os.path.relpath(f_path, settings.BASE_DIR)}")

    try:
        confirm = input("Procedere con l'unione? (s/n): ").lower()
        if confirm != 's':
            print("Operazione annullata.")
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"concatenated_{timestamp}.csv"
        output_path = os.path.join(settings.FILES_DATA, output_filename)

        print(f"\nCreazione del file unito: {output_filename}...")

        with open(output_path, 'w', encoding='utf-8') as outfile:
            outfile.write(';'.join(first_header) + '\n')
            for file_path in selected_files:
                with open(file_path, 'r', encoding='utf-8') as infile:
                    next(infile)  # Salta header
                    for line in infile:
                        outfile.write(line)
        
        print(f"\n--- Successo! ---")
        print(f"File generato: {output_path}")

    except Exception as e:
        print(f"ERRORE durante l'unione: {e}")

def upload_files_to_gcs_workflow():
    """Workflow interattivo per caricare file/cartelle su GCS con navigazione."""
    # 1. Seleziona la directory sorgente
    source_dirs = settings.UPLOAD_SOURCE_DIRECTORIES
    if not source_dirs:
        print("ERRORE: Nessuna directory di upload sorgente configurata in 'settings.py'.")
        return

    # 1. Seleziona la directory di partenza
    source_names = list(source_dirs.keys())
    selected_index = _prompt_selection_from_list(
        options=source_names,
        title="Seleziona la directory locale di partenza:"
    )

    if selected_index is None:
        print("Operazione annullata.")
        return

    # Logica corretta: usa l'indice per trovare la chiave (nome), poi usa la chiave per trovare il percorso
    selected_key = source_names[selected_index]
    base_path = source_dirs[selected_key]

    # 2. Naviga e seleziona file/cartelle
    selected_items = _browse_and_select_items(base_path)
    if not selected_items:
        print("Nessun elemento selezionato. Operazione annullata.")
        return

    # 3. Seleziona il bucket di destinazione
    target_buckets = settings.GCS_TARGET_BUCKETS
    if not target_buckets:
        print("ERRORE: Nessun bucket di destinazione configurato in 'settings.py'.")
        return

    selected_bucket_index = _prompt_selection_from_list(
        options=target_buckets,
        title="Seleziona il bucket di destinazione su GCS:",
        display_key='name'
    )
    if selected_bucket_index is None:
        print("Operazione annullata.")
        return
    selected_bucket = target_buckets[selected_bucket_index]

    # 4. Riepilogo e conferma
    print("\n--- Riepilogo Caricamento ---")
    print(f"Destinazione: {selected_bucket['path']} (Progetto: {selected_bucket['project_id']})")
    print("Elementi da caricare:")
    for item in selected_items:
        item_type = "Cartella" if os.path.isdir(item) else "File"
        print(f"- {os.path.basename(item)} ({item_type})")

    confirm = input("\nProcedere? (s/n): ").lower()
    if confirm != 's':
        print("Caricamento annullato.")
        return

    # 5. Esecuzione dell'upload con gcloud storage
    project_id = selected_bucket['project_id']
    destination_gcs_path = selected_bucket['path']

    success_count = 0
    failure_count = 0

    for item_path in selected_items:
        item_name = os.path.basename(item_path)
        command = ['gcloud', 'storage', '--project', project_id]

        try:
            # Percorso di destinazione GCS
            destination_gcs_full_path = f"{destination_gcs_path}{item_name if os.path.isfile(item_path) else ''}"

            print(f"Caricamento di '{item_name}' ({'File' if os.path.isfile(item_path) else 'Cartella'})...")

            # Usa la funzione di utility centralizzata che gestisce correttamente il project_id
            if upload_to_gcs(item_path, destination_gcs_full_path, project_id):
                print(f"✅ Upload di '{item_name}' completato con successo.")
                success_count += 1
            else:
                print(f"\n--- ERRORE durante l'upload di '{item_name}'! ---")
                failure_count += 1

        except Exception as e:
            print(f"\nSi è verificato un errore imprevisto durante l'upload di '{item_name}': {e}")
            failure_count += 1
    
    print("\n--- Risultato Finale ---")
    print(f"File caricati con successo: {success_count}")
    print(f"Operazioni fallite: {failure_count}")
    print("-------------------------")

def _generate_policy_sql(policy_decisions, metadata, base_name):
    """Genera i file SQL per popolare le tabelle di policy su BigQuery secondo lo schema corretto."""
    logger.info("--- Avvio Generazione File SQL da file .policies.json ---")

    sql_dir = os.path.join(settings.POLICIES_DIR, 'sql')
    os.makedirs(sql_dir, exist_ok=True)
    policy_gcp_sql_path = os.path.join(sql_dir, f"{base_name}.policy_gcp.sql")
    policy_profile_sql_path = os.path.join(sql_dir, f"{base_name}.policy_profile.sql")

    try:
        target_table = metadata['entity_logica']
        target_schema = metadata['mastercat']['dataset_bigquery']
        retention = metadata['mastercat'].get('gpdb_retention', 99)
        retention_frequency = metadata['mastercat'].get('gpdb_retention_frequency', 'MONTH')
        data_quality = metadata['mastercat'].get('data_quality', 'N') == 'Y'
    except KeyError as e:
        logger.error(f"Chiave metadati essenziale non trovata: {e}. Impossibile procedere.")
        return

    profile_name = input("Inserisci il nome del profilo a cui associare queste policy (es. 'DMZ1'): ").strip()
    if not profile_name:
        logger.warning("Nome profilo non inserito. Annullamento.")
        return

    generated_policies = []

    # 1. Genera SQL per la tabella policy_gcp
    with open(policy_gcp_sql_path, 'w', encoding='utf-8') as f_gcp:
        f_gcp.write(f"-- Policy per la tabella: {target_schema}.{target_table}\n")
        f_gcp.write(f"-- Profilo associato: {profile_name}\n\n")

        order_id_counter = 1
        for decision in policy_decisions:
            column_name = decision.get('column_name')
            if not column_name:
                continue

            is_masked = decision.get('masked', False)
            policy_id = str(uuid.uuid4().hex)
            generated_policies.append(policy_id)

            values = {
                'id': f"'{policy_id}'",
                'policy_type': "'Column'",
                'table_pol': f"'{target_table}'",
                'schema_pol': f"'{target_schema}'",
                'order_id': order_id_counter,
                'column_name': f"'{column_name}'",
                'visibility': "'True'",
                'mask': f"'{is_masked}'",
                'anonym': "'False'",
                'row_level': "'NO'"
            }
            order_id_counter += 1

            columns_str = ', '.join(map(str, values.keys()))
            values_str = ', '.join(map(str, values.values()))
            sql = f"INSERT INTO `{settings.GCP_PROJECT_ID}.{settings.BIGQUERY_METADATA_DATASET}.policy_gcp` ({columns_str}) VALUES ({values_str});\n"
            f_gcp.write(sql)

    # 2. Genera SQL per la tabella policy_profile_ass_gcp
    with open(policy_profile_sql_path, 'w', encoding='utf-8') as f_profile:
        f_profile.write(f"-- Associazioni Policy-Profilo per: {target_schema}.{target_table}\n\n")
        if not generated_policies:
            f_profile.write("-- Nessuna policy di masking applicata.\n")
        else:
            for policy_id in generated_policies:
                values = {
                    'profile_name': f"'{profile_name}'",
                    'policy_id': f"'{policy_id}'",
                    'schema_name': f"'{target_schema}'",
                    'view_name': f"'{target_table}'",
                    'project_id': f"'{settings.GCP_PROJECT_ID}'",
                    'retention': retention,
                    'retention_frequency': f"'{retention_frequency}'",
                    'data_quality': data_quality
                }
                columns_str = ', '.join(map(str, values.keys()))
                values_str = ', '.join(map(str, values.values()))
                sql = f"INSERT INTO `{settings.GCP_PROJECT_ID}.{settings.BIGQUERY_METADATA_DATASET}.policy_profile_ass_gcp` ({columns_str}) VALUES ({values_str});\n"
                f_profile.write(sql)

    logger.info(f"File SQL generati con successo in: {sql_dir}")
