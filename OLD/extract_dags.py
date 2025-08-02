#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import time
import json
import logging
__version__ = "2.0.0"
import argparse
from datetime import datetime, timedelta
import pandas as pd
import requests
import pathlib
import re
import urllib.parse
import json # Aggiunto per parsare la risposta API
from tqdm import tqdm # Per la barra di avanzamento

# Import Selenium components
from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

# Import pyotp per la generazione di OTP
import pyotp

# Importa da authenticator_r3.py
try:
    from authenticator_r3 import (
        USERNAME_FIRST,
        USERNAME_SECOND,
        DOMAIN_PASSWORD,
        load_secret_key as auth_load_secret_key  # Rinominiamo per chiarezza
    )
    logger = logging.getLogger(__name__) # Assicurati che logger sia definito prima dell'uso
    logger.info("Credenziali e funzione load_secret_key caricate con successo da authenticator_r3.py")
except ImportError as e_import:
    # Logger potrebbe non essere ancora configurato se l'import fallisce qui
    print(f"CRITICAL ERROR: Failed to import from authenticator_r3.py: {e_import}. Ensure it's in PYTHONPATH.")
    sys.exit(1)
except Exception as e_auth_generic: # Cattura altri errori di importazione
    print(f"CRITICAL ERROR: Generic error during import from authenticator_r3.py: {e_auth_generic}")
    sys.exit(1)

# Configurazione del logging
logging.basicConfig(
    level=logging.DEBUG,  # Livello di debug per vedere più dettagli
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)



def setup_firefox_options():
    """
    Configura le opzioni per Firefox.
    """
    options = FirefoxOptions()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.set_preference("dom.webdriver.enabled", False)
    options.set_preference("useAutomationExtension", False)
    return options

def create_driver(options):
    """
    Crea un driver Firefox.
    """
    try:
        logger.info("Avvio del driver Firefox...")
        service = FirefoxService()
        driver = webdriver.Firefox(service=service, options=options)
        logger.info("Driver Firefox avviato con successo.")
        return driver
    except Exception as e:
        logger.error(f"Errore nell'avvio del driver Firefox: {str(e)}")
        sys.exit(1)

def generate_otp(secret_key):
    """
    Genera un OTP utilizzando la chiave segreta.
    """
    try:
        totp = pyotp.TOTP(secret_key)
        otp = totp.now()
        logger.debug(f"OTP generato: {otp}")
        return otp
    except Exception as e:
        logger.error(f"Errore nella generazione dell'OTP: {str(e)}")
        return None

def authenticate(driver, auth_url, otp_secret_file_path=None):
    """
    Autentica con Google e TIM.
    """
    try:
        # Vai alla pagina di autenticazione
        driver.get(auth_url)
        time.sleep(2)
        
        # Inserisci l'email Google
        email_field = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "identifierId"))
        )
        email_field.clear()
        email_field.send_keys(USERNAME_FIRST)
        
        # Clicca su Avanti
        next_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Avanti')]"))
        )
        next_button.click()
        time.sleep(5)
        
        # Inserisci le credenziali TIM
        username_field = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.NAME, "USER"))
        )
        username_field.clear()
        username_field.send_keys(USERNAME_SECOND)
        
        # Password
        password_field = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "id_password"))
        )
        password_field.clear()
        password_field.send_keys(DOMAIN_PASSWORD)
        
        # OTP
                # Usa il percorso fornito se presente, altrimenti lascia che auth_load_secret_key usi il suo default
        secret_key = auth_load_secret_key(otp_secret_file_path) if otp_secret_file_path else auth_load_secret_key()
        if not secret_key:
            logger.error("Chiave segreta non trovata o non valida.")
            return False
            
        otp = generate_otp(secret_key)
        if not otp:
            logger.error("Impossibile generare l'OTP.")
            return False
            
        otp_field = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "id_totp"))
        )
        otp_field.clear()
        otp_field.send_keys(otp)
        
        # Clicca su Login
        login_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "Login:loginButton"))
        )
        login_button.click()
        time.sleep(10)
        
        # Verifica se l'autenticazione è riuscita
        current_url = driver.current_url
        logger.info(f"URL corrente dopo il login: {current_url}")
        
        if "myaccount.google.com" in current_url or "success" in current_url:
            logger.info("Autenticazione riuscita in base all'URL")
            return True
            
        # Attendi un po' di più per vedere se ci sono reindirizzamenti
        time.sleep(5)
        current_url = driver.current_url
        logger.info(f"URL dopo attesa aggiuntiva: {current_url}")
        
        if "myaccount.google.com" in current_url or "success" in current_url:
            logger.info("Autenticazione riuscita dopo attesa aggiuntiva")
            return True
            
        logger.warning(f"Autenticazione non confermata dall'URL: {current_url}")
        
        # Prova a cercare elementi che indicano successo
        try:
            if len(driver.find_elements(By.XPATH, "//div[contains(text(), 'Account Google')]")) > 0:
                logger.info("Autenticazione riuscita in base agli elementi della pagina")
                return True
        except:
            pass
            
        return False
        
    except Exception as e:
        logger.error(f"Errore durante l'autenticazione: {str(e)}")
        return False


def get_dag_details(driver, webserver_url, dag_id):
    """
    Ottiene i dettagli per un singolo DAG interrogando l'API REST /api/v1/dags/{dag_id}/details.
    """
    api_url = f"{webserver_url}/api/v1/dags/{dag_id}/details"
    # logger.info(f"Chiamata API per dettagli DAG: {api_url}") # Rimosso per non interferire con tqdm

    # Script JavaScript per eseguire la chiamata fetch API
    # Questo script viene eseguito nel contesto del browser controllato da Selenium
    script = f"""
    return fetch('{api_url}', {{
        method: 'GET',
        headers: {{
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }}
    }})
    .then(response => {{
        if (!response.ok) {{
            // Se la risposta non è ok, cerca di leggere il corpo come testo per un errore più dettagliato
            return response.text().then(text => {{
                throw new Error('Network response was not ok: ' + response.status + ' ' + response.statusText + ' - Details: ' + text);
            }});
        }}
        return response.json(); // Parsa la risposta come JSON
    }})
    .catch(error => {{
        // Ritorna un oggetto errore per essere gestito da Python
        return {{'error': error.toString()}};
    }});
    """
    try:
        # Esegui lo script e attendi il risultato
        response_data = driver.execute_script(script)
        time.sleep(1)  # Una piccola pausa per consentire il completamento della chiamata asincrona

        if response_data and 'error' in response_data:
            logger.error(f"Errore API durante il recupero dei dettagli per DAG {dag_id}: {response_data['error']}")
            return None
        
        if response_data:
            logger.debug(f"Dettagli ricevuti per DAG {dag_id}: {json.dumps(response_data, indent=2)}")
            return response_data
        else:
            logger.warning(f"Nessun dato ricevuto per i dettagli del DAG {dag_id} dall'API: {api_url}")
            return None

    except TimeoutException:
        logger.error(f"Timeout durante il tentativo di ottenere i dettagli per il DAG {dag_id} da {api_url}")
        return None
    except WebDriverException as e:
        logger.error(f"WebDriverException durante il tentativo di ottenere i dettagli per il DAG {dag_id}: {str(e)}")
        # Un errore comune è se la risposta non è JSON valido, prova a loggare parte del sorgente pagina
        if "Failed to decode response from marionette" in str(e) or "JSON.parse" in str(e):
            try:
                page_source_snippet = driver.page_source[:500] # Prendi solo l'inizio per evitare log troppo lunghi
                logger.error(f"La risposta da {api_url} potrebbe non essere JSON. Inizio del page_source: {page_source_snippet}")
            except Exception as pse: #  page source exception
                logger.error(f"Impossibile ottenere page_source dopo errore WebDriverException: {pse}")
        return None
    except Exception as e:
        logger.error(f"Errore generico durante il recupero dei dettagli per DAG {dag_id} da {api_url}: {str(e)}")
        return None


def get_dags_from_airflow(driver, webserver_url, max_dags=None):
    """
    Ottiene i DAG dal webserver Airflow interrogando l'API REST /api/v1/dags con paginazione.
    """
    all_normalized_dags = []
    current_offset = 0
    PAGE_SIZE = 100  # Quanti DAG richiedere per chiamata API
    api_url_for_logging = "Non definito"

    try:
        # 1. Naviga a una pagina qualsiasi del dominio Airflow per stabilire il contesto corretto
        initial_page_on_airflow_domain = f"{webserver_url}/home"
        logger.info(f"Navigazione preliminare a: {initial_page_on_airflow_domain} per impostare il contesto del dominio.")
        driver.get(initial_page_on_airflow_domain)
        time.sleep(3)
        logger.info(f"URL corrente dopo navigazione preliminare: {driver.current_url}")

        api_endpoint = f"{webserver_url}/api/v1/dags"

        while True:
            current_limit_for_api = PAGE_SIZE
            if max_dags is not None:
                remaining_to_fetch = max_dags - len(all_normalized_dags)
                if remaining_to_fetch <= 0:
                    logger.info(f"Raggiunto il limite max_dags ({max_dags}). Interruzione estrazione.")
                    break
                current_limit_for_api = min(PAGE_SIZE, remaining_to_fetch)
            
            params = {'offset': current_offset, 'limit': current_limit_for_api}
            query_string = urllib.parse.urlencode(params)
            api_url = f"{api_endpoint}?{query_string}"
            api_url_for_logging = api_url # Aggiorna per il logging in caso di errore

            logger.info(f"Interrogazione API DAGs: {api_url}")

            script = f"""
            return fetch('{api_url}', {{
                method: 'GET',
                headers: {{
                    'Accept': 'application/json',
                    'Content-Type': 'application/json'
                }}
            }})
            .then(response => {{
                if (!response.ok) {{
                    return response.text().then(text => {{ 
                        throw new Error('Network response was not ok: ' + response.status + ' ' + response.statusText + ' - ' + text);
                    }});
                }}
                return response.json();
            }});
            """
            response_data = driver.execute_script(script)
            # logger.debug(f"Risposta grezza batch dall'API DAGs (offset {current_offset}): {response_data}")

            if response_data and 'dags' in response_data and response_data['dags']:
                dags_in_batch_api = response_data['dags']
                num_dags_in_batch = len(dags_in_batch_api)
                logger.info(f"Estratti {num_dags_in_batch} DAGs in questo batch (offset: {current_offset}, limit: {current_limit_for_api}).")
                
                for dag_data in dags_in_batch_api:
                    tags_list = [tag.get("name") for tag in dag_data.get("tags", []) if isinstance(tag, dict) and tag.get("name")]
                    schedule_interval_value = None
                    si = dag_data.get("schedule_interval")
                    if isinstance(si, dict):
                        schedule_interval_value = si.get("value")
                    elif isinstance(si, str):
                        schedule_interval_value = si
                        
                    normalized_dag = {
                        "dag_id": dag_data.get("dag_id"),
                        "description": dag_data.get("description", ""),
                        "schedule_interval": schedule_interval_value,
                        "is_paused": dag_data.get("is_paused"),
                        "is_active": dag_data.get("is_active"),
                        "tags": ", ".join(tags_list),
                        "owners": ", ".join(dag_data.get("owners", [])),
                        "last_parsed_time": dag_data.get("last_parsed_time"),
                        "last_pickled": dag_data.get("last_pickled"),
                        "default_view": dag_data.get("default_view"),
                        "max_active_runs": dag_data.get("max_active_runs"),
                        "next_dagrun": dag_data.get("next_dagrun"),
                        "has_task_concurrency_limits": dag_data.get("has_task_concurrency_limits")
                    }
                    all_normalized_dags.append(normalized_dag)
                
                current_offset += num_dags_in_batch
                if num_dags_in_batch < current_limit_for_api:
                    logger.info("L'API ha restituito meno DAG del limite richiesto, si presume sia l'ultima pagina.")
                    break # Fine dei DAG
                if max_dags is not None and len(all_normalized_dags) >= max_dags:
                    logger.info(f"Raggiunto/superato il limite max_dags ({max_dags}) dopo aver aggiunto il batch.")
                    break
            else:
                logger.info(f"Nessun DAG restituito per offset {current_offset} o formato di risposta inatteso. Interruzione paginazione.")
                if response_data:
                    logger.warning(f"Contenuto della risposta anomala: {response_data}")
                break # Fine dei DAG o errore
        
        if max_dags is not None and len(all_normalized_dags) > max_dags:
            logger.info(f"Troncamento lista DAGs da {len(all_normalized_dags)} a {max_dags} elementi.")
            all_normalized_dags = all_normalized_dags[:max_dags]
            
        logger.info(f"Totale DAGs estratti dopo paginazione: {len(all_normalized_dags)}")
        return all_normalized_dags

    except Exception as e:
        logger.error(f"Errore durante l'interrogazione paginata dell'API DAGs (ultimo URL tentato: {api_url_for_logging}): {str(e)}")
        logger.exception("Dettagli dell'errore API DAGs paginata:")
        try:
            body_content = driver.execute_script("return document.body.innerText || document.body.textContent;")
            logger.error(f"Contenuto testuale del corpo della pagina (in caso di errore API): {body_content[:1000]}...")
        except Exception as e_page:
            logger.error(f"Impossibile ottenere il corpo della risposta di errore dalla pagina: {e_page}")
        return [] # Restituisce quello che ha raccolto finora o una lista vuota

def save_dags_to_excel(dags, output_file='dags_report.xlsx', clean_temp=True, start_date=None, end_date=None):
    """Save DAGs information to Excel and CSV files."""
    if not dags:
        logger.warning("Nessun DAG da salvare nei file di output.")
        return
    
    # Genera nomi file con timestamp e informazioni
    base_name = os.path.splitext(output_file)[0]  # Nome base senza estensione
    
    # Convert to DataFrame
    try:
        df = pd.DataFrame(dags)
        
        csv_dir = "data/output"
        excel_dir = "reports"

        # Crea le directory se non esistono
        try:
            os.makedirs(csv_dir, exist_ok=True)
            logger.info(f"Directory per CSV assicurata/creata: {os.path.abspath(csv_dir)}")
        except Exception as e:
            logger.error(f"Impossibile creare la directory {csv_dir}: {e}")
        
        try:
            os.makedirs(excel_dir, exist_ok=True)
            logger.info(f"Directory per Excel assicurata/creata: {os.path.abspath(excel_dir)}")
        except Exception as e:
            logger.error(f"Impossibile creare la directory {excel_dir}: {e}")

        excel_output_path = os.path.join(excel_dir, f"{base_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
        csv_output_path = os.path.join(csv_dir, f"{base_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")

        try:
            df.to_excel(excel_output_path, index=False, engine='openpyxl')
            logger.info(f"Report Excel salvato in: {excel_output_path}")
        except Exception as e:
            logger.error(f"Errore durante il salvataggio del file Excel {excel_output_path}: {e}")
        
        try:
            df.to_csv(csv_output_path, index=False)
            logger.info(f"Report CSV salvato in: {csv_output_path}")
        except Exception as e:
            logger.error(f"Errore durante il salvataggio del file CSV {csv_output_path}: {e}")

        # Log delle statistiche sui DAG
        logger.info("----- Statistiche DAG -----")
        logger.info(f"Numero totale di DAG: {len(df)}")
        
        # Statistiche sullo stato dei DAG
        if 'status' in df.columns:
            status_counts = df['status'].value_counts()
            for status, count in status_counts.items():
                logger.info(f"DAG con status '{status}': {count}")
        
        # Restituisci i nomi dei file generati
        return {"excel": excel_file, "csv": csv_file}
        
    except Exception as e:
        logger.error(f"Errore durante il salvataggio dei file: {str(e)}")
        logger.debug("Traceback completo:", exc_info=True)

def main():
    parser = argparse.ArgumentParser(description="Estrai DAG da Google Cloud Composer")
    parser.add_argument("--webserver-url", default="https://f1127138fa5b6116fp-tp.appspot.com", help="URL del webserver Airflow")
    parser.add_argument("--days", type=int, default=30, help="Numero di giorni per cui estrarre i DAG")
    parser.add_argument("--output-file", default="dags", help="Nome base del file di output (senza estensione)")
    parser.add_argument("--max-dags", type=int, help="Numero massimo di DAG da estrarre (default: tutti)")
    parser.add_argument("--verbose", action="store_true", help="Mostra log dettagliati")
    parser.add_argument("--keep-temp", action="store_true", help="Mantieni i file temporanei dopo l'esecuzione")
    parser.add_argument("--otp-secret-file", default=None, help="Percorso al file della chiave segreta OTP. Se non specificato, usa il default di authenticator_r3.py.")
    
    args = parser.parse_args()
    
    # Calcola le date di inizio e fine
    end_date = datetime.now()
    start_date = end_date - timedelta(days=args.days)
    
    logger.info(f"Estrazione DAG dal {start_date.strftime('%Y-%m-%d')} al {end_date.strftime('%Y-%m-%d')}")
    
    # Configurazione di Firefox
    firefox_options = setup_firefox_options()
    
    driver = None
    try:
        # Crea il driver
        driver = create_driver(firefox_options)
        
        # Autentica con Google
        logger.info("Autenticazione con Google...")
        if not authenticate(driver, "https://accounts.google.com", otp_secret_file_path=args.otp_secret_file):
            logger.error("Autenticazione fallita, non si può procedere.")
            driver.quit()
            sys.exit(1)
        
        logger.info("Autenticazione completata con successo")
        
        # Ottieni i DAG
        dags_list = get_dags_from_airflow(driver, args.webserver_url, args.max_dags)

        processed_dags_with_details = []
        if dags_list:
            logger.info(f"Recuperati {len(dags_list)} DAG. Ora si procede al recupero dei dettagli per ciascuno.")
            # Usa tqdm per la barra di avanzamento
            for dag_data in tqdm(dags_list, desc="Recupero dettagli DAG", unit="dag"):
                dag_id = dag_data.get('dag_id')
                if dag_id:
                    # logger.info(f"Recupero dettagli per DAG ID: {dag_id}") # Rimosso per non interferire con tqdm
                    details = get_dag_details(driver, args.webserver_url, dag_id)
                    if details and isinstance(details, dict): # Assicurati che details sia un dizionario
                        for key, value in details.items():
                            # Appiattisci i dettagli, prefissando le chiavi per evitare collisioni
                            dag_data[f'detail_{key}'] = value
                    elif details: # Se details non è un dict ma esiste (es. errore tornato come stringa/lista)
                        dag_data['detail_error'] = str(details) # Salva l'errore o il dato anomalo
                    # Non serve impostare a None esplicitamente, se details è None, nessun campo detail_* verrà aggiunto per quel DAG
                    
                    processed_dags_with_details.append(dag_data)
                else:
                    logger.warning(f"Trovato un record DAG senza dag_id: {dag_data}, lo includo comunque senza dettagli.")
                    dag_data['detail_error'] = 'Missing dag_id in source data'
                    processed_dags_with_details.append(dag_data) # Mantieni il record anche se manca dag_id
            
            logger.info("Recupero dettagli DAG completato.")
            # Salva i DAG (ora con i dettagli appiattiti) in Excel e CSV
            save_dags_to_excel(processed_dags_with_details, args.output_file, clean_temp=not args.keep_temp, start_date=start_date, end_date=end_date)
        else:
            logger.warning("Nessun DAG recuperato dalla funzione get_dags_from_airflow. Nessun file di output verrà generato.")
        
    finally:
        # Chiudi il driver
        if driver:
            try:
                driver.quit()
                logger.info("Driver Firefox chiuso.")
            except Exception as e:
                logger.error(f"Errore durante la chiusura del driver: {str(e)}")

if __name__ == "__main__":
    main()
