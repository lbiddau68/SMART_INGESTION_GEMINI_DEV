import logging
import subprocess
import time
import requests
from typing import Optional, Dict, Any
from config import settings

logger = logging.getLogger(__name__)

class ComposerManager:
    """Gestisce l'interazione con l'API di Google Cloud Composer usando il metodo manuale.
    
    Questo metodo si basa sull'ottenimento di un access token tramite il comando `gcloud`
    e sull'utilizzo di questo token per chiamare direttamente l'API REST di Airflow.
    È la soluzione di fallback quando le librerie client standard sono bloccate da policy.
    """

    def __init__(self):
        """Inizializza il manager recuperando dinamicamente l'URL dell'API di Airflow."""
        self.dag_name = settings.COMPOSER_DAG_NAME
        self.api_url = self._get_airflow_api_url()
        if self.api_url:
            logger.info(f"ComposerManager (metodo gcloud) inizializzato per DAG '{self.dag_name}'")
            logger.info(f"URL Airflow API: {self.api_url}")
        else:
            logger.error("Inizializzazione di ComposerManager fallita: impossibile recuperare l'URL dell'API.")

    def _get_airflow_api_url(self) -> Optional[str]:
        """Recupera l'URL dell'interfaccia web di Airflow usando gcloud."""
        try:
            logger.info("Recupero dell'URL dell'API di Airflow dall'ambiente Composer...")
            command = [
                'gcloud', 'composer', 'environments', 'describe',
                settings.COMPOSER_ENVIRONMENT,
                '--location', settings.COMPOSER_LOCATION,
                '--project', settings.COMPOSER_PROJECT_ID,
                '--format=value(config.airflowUri)'
            ]
            api_url = subprocess.check_output(command, text=True, stderr=subprocess.PIPE, timeout=60).strip()
            if not api_url:
                logger.error("Il comando gcloud per recuperare l'URL di Airflow ha restituito un valore vuoto.")
                return None
            return api_url
        except FileNotFoundError:
            logger.error("Comando 'gcloud' non trovato. Assicurati che Google Cloud SDK sia installato e nel PATH.")
            return None
        except subprocess.CalledProcessError as e:
            logger.error(f"Errore durante il recupero dell'URL di Airflow: {e.stderr}")
            print(f"\n❌ Impossibile ottenere i dettagli dell'ambiente Composer '{settings.COMPOSER_ENVIRONMENT}'.")
            print("   Verifica che il nome dell'ambiente e la region siano corretti in 'config/settings.py'.")
            return None
        except subprocess.TimeoutExpired:
            logger.error("Timeout scaduto durante il recupero dell'URL di Airflow.")
            return None

    def _get_access_token(self) -> Optional[str]:
        """
        Recupera un access token di gcloud tramite riga di comando.

        Returns:
            str: Il token di accesso se ottenuto con successo, altrimenti None.
        """
        try:
            logger.info("Recupero del token di accesso tramite 'gcloud auth print-access-token'...")
            token = subprocess.check_output(
                ['gcloud', 'auth', 'print-access-token'],
                text=True,
                stderr=subprocess.PIPE,
                timeout=15  # Aggiunto timeout di 15 secondi
            ).strip()
            if not token:
                logger.error("Il comando 'gcloud' ha restituito un token vuoto.")
                return None
            logger.info("Token di accesso recuperato con successo.")
            return token
        except FileNotFoundError:
            logger.error("Comando 'gcloud' non trovato. Assicurati che Google Cloud SDK sia installato e nel PATH.")
            return None
        except subprocess.CalledProcessError as e:
            logger.error(f"Errore durante l'esecuzione di 'gcloud auth print-access-token': {e.stderr}")
            return None
        except subprocess.TimeoutExpired:
            logger.error("Timeout scaduto durante l'attesa di 'gcloud auth print-access-token'.")
            logger.error("Il comando potrebbe essere in attesa di un input interattivo.")
            print("\n❌ Il recupero del token sta richiedendo troppo tempo.")
            print("   Prova a eseguire l'opzione '8) Autenticazione Google Cloud' dal menu principale.")
            return None

    def _make_api_request(self, endpoint: str, method: str = 'GET', json_data: Optional[Dict] = None, params: Optional[Dict] = None, is_json: bool = True) -> Optional[Dict]:
        """
        Esegue una richiesta generica all'API di Composer e gestisce gli errori.

        Args:
            endpoint (str): L'endpoint API da chiamare (es. 'dags/my_dag/dagRuns').
            method (str): Il metodo HTTP (GET, POST, etc.).
            json_data (Optional[Dict]): I dati JSON da inviare nel corpo della richiesta (per POST).
            is_json (bool): Se True, si aspetta una risposta JSON. Altrimenti, restituisce il testo.

        Returns:
            Optional[Dict]: La risposta JSON dall'API, o un dizionario con il contenuto testuale, o None se si verifica un errore.
        """
        # Verifica che l'API URL sia stato recuperato correttamente
        if not self.api_url:
            logger.error("Impossibile eseguire la richiesta API: URL dell'API Airflow non disponibile.")
            print("\n❌ Impossibile comunicare con Composer: URL dell'API non disponibile.")
            print("   Verifica la connessione di rete e le impostazioni del progetto GCP.")
            return None
            
        token = self._get_access_token()
        if not token:
            return None

        url = f"{self.api_url.rstrip('/')}/api/v1/{endpoint}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        try:
            if method.upper() == 'POST':
                response = requests.post(url, headers=headers, json=json_data, timeout=30)
            else: # Default a GET
                response = requests.get(url, headers=headers, params=params, timeout=15)
            
            response.raise_for_status()

            if is_json and 'application/json' in response.headers.get('Content-Type', ''):
                return response.json()
            elif not is_json:
                return {'content': response.text}
            else:
                logger.warning(f"La risposta da {endpoint} non era JSON come atteso.")
                return {'content': response.text}

        except requests.exceptions.HTTPError as e:
            logger.error(f"Errore HTTP nella richiesta a {endpoint}: {e.response.status_code} {e.response.text}")
            print(f"\n❌ Errore API: {e.response.status_code} - {e.response.text}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Errore di connessione nella richiesta a {endpoint}: {e}")
            print(f"\n❌ Errore di connessione: {e}")
            return None
        except Exception as e:
            logger.error(f"Errore imprevisto nella richiesta a {endpoint}: {e}", exc_info=True)
            print(f"\n❌ Errore imprevisto: {e}")
            return None

    def trigger_dag(self, dag_to_trigger: str = None) -> Optional[str]:
        """
        Attiva un DAG nell'ambiente Composer.

        Args:
            dag_to_trigger (str, optional): L'ID del DAG da attivare. Se None, usa quello di default.

        Returns:
            Optional[str]: Il dag_run_id in caso di successo, altrimenti None.
        """
        dag_id = dag_to_trigger if dag_to_trigger else self.dag_name
        logger.info(f"Tentativo di attivare il DAG: '{dag_id}'...")

        # Verifica che l'API URL sia stato recuperato correttamente
        if not self.api_url:
            logger.error("Impossibile attivare il DAG: URL dell'API Airflow non disponibile.")
            print(f"\n❌ Impossibile attivare il DAG '{dag_id}': URL dell'API non disponibile.")
            print("   Verifica la connessione di rete e le impostazioni del progetto GCP.")
            return None
            
        token = self._get_access_token()
        if not token:
            logger.error("Impossibile procedere senza un token di accesso.")
            return None

        endpoint = f"api/v1/dags/{dag_id}/dagRuns"
        url = f"{self.api_url.rstrip('/')}/{endpoint}"
        headers = {"Authorization": f"Bearer {token}"}
        json_data = {'conf': {}}

        try:
            response = requests.post(url, headers=headers, json=json_data, timeout=45)
            response.raise_for_status()  # Solleva un'eccezione per status code 4xx/5xx

            response_json = response.json()
            dag_run_id = response_json.get('dag_run_id')
            logger.info(f"Richiesta di attivazione per '{dag_id}' inviata con successo.")
            logger.info(f"DAG '{dag_id}' attivato con successo. Run ID: {dag_run_id}")
            print(f"\n✅ Il DAG '{dag_id}' è stato attivato con successo.")
            print(f"   DAG Run ID: {dag_run_id}")
            return dag_run_id

        except requests.exceptions.HTTPError as http_err:
            logger.error(f"Errore HTTP durante l'attivazione del DAG: {http_err}")
            if http_err.response.status_code == 404:
                logger.error(f"Il DAG '{dag_id}' non è stato trovato nell'ambiente Composer.")
                print(f"\n❌ Errore: Il DAG '{dag_id}' non è stato trovato. Verifica che sia stato deployato correttamente.")
            elif http_err.response.status_code == 403:
                logger.error("Errore di autorizzazione (403 Forbidden). Il token potrebbe essere scaduto o non avere i permessi.")
                print("\n❌ Errore: Non autorizzato. Prova a ri-autenticarti con 'gcloud auth login'.")
            else:
                logger.error(f"Dettagli errore: {http_err.response.text}")
                print(f"\n❌ Errore HTTP ({http_err.response.status_code}) durante l'attivazione del DAG.")
            return False
        except requests.exceptions.RequestException as req_err:
            logger.error(f"Errore di connessione durante l'attivazione del DAG: {req_err}")
            print(f"\n❌ Errore di connessione: Impossibile raggiungere l'URL di Airflow. Verifica la connessione di rete.")
            return False
        except Exception as e:
            logger.error(f"Errore imprevisto durante l'attivazione del DAG: {e}")
            print("\n❌ Si è verificato un errore imprevisto.")
            return None

    def get_dag_run_state(self, dag_id: str, dag_run_id: str) -> Optional[Dict]:
        """Recupera lo stato di una specifica DAG run."""
        endpoint = f"dags/{dag_id}/dagRuns/{dag_run_id}"
        return self._make_api_request(endpoint)

    def get_task_instances(self, dag_id: str, dag_run_id: str) -> Optional[list]:
        """Recupera le istanze dei task per una specifica DAG run."""
        endpoint = f'dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances'
        response_data = self._make_api_request(endpoint)
        return response_data.get('task_instances', []) if response_data else None

    def get_task_logs(self, dag_id: str, dag_run_id: str, task_id: str, task_try_number: int) -> Optional[str]:
        """Recupera i log per una specifica istanza di task."""
        endpoint = f'dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances/{task_id}/logs/{task_try_number}'
        # I log vengono restituiti come testo semplice, quindi is_json=False
        response_text = self._make_api_request(endpoint, is_json=False)
        return response_text

