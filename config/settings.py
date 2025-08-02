import os
from dotenv import load_dotenv

# Carica le variabili d'ambiente da un file .env
load_dotenv()

# --- Percorsi Fondamentali ---
# Path di base del progetto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Directory dei file di dati, come da convenzione richiesta
FILES_DATA = os.path.join(BASE_DIR, 'files_data')

# Directory per i metadati generati
METADATA_DIR = os.path.join(BASE_DIR, 'metadata')

# Directory per i file SIF (Specifiche di Interfaccia Funzionale)
# Mantenuto per retrocompatibilità, punta a FIELD_SPECIFICATIONS_DIR
FIELD_SPECIFICATIONS_DIR = os.path.join(BASE_DIR, 'field_specifications')
SIF_DIR = FIELD_SPECIFICATIONS_DIR

# Sottodirectory per i JSON estratti da SIF (es. da PDF, DOCX)
SIF_METADATA_DIR = os.path.join(FIELD_SPECIFICATIONS_DIR, 'SIF_METADATA')

# Directory per i template
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')

# Directory per i report generati
REPORTS_DIR = os.path.join(BASE_DIR, 'reports')

# Directory per i report statistici
STATISTICS_DIR = os.path.join(BASE_DIR, 'statistics')

# Directory per i file di log
LOGS_DIR = os.path.join(BASE_DIR, 'logs')
LOG_FILE = os.path.join(LOGS_DIR, 'smart_ingestion.log')

# Directory per la cache dell'applicazione
CACHE_DIR = os.path.join(BASE_DIR, 'cache')
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_FORMAT = os.getenv('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Impostazioni di default per la codifica dei file
DEFAULT_ENCODING = os.getenv('DEFAULT_ENCODING', 'utf-8-sig')  # Usa utf-8-sig per gestire correttamente i file con BOM
FALLBACK_ENCODINGS = ['latin-1', 'ISO-8859-1', 'cp1252']

# Impostazioni per i file CSV
DEFAULT_SEPARATOR = os.getenv('DEFAULT_SEPARATOR', ';')

# Directory per gli script SQL generati
SQL_SCRIPTS_DIR = os.path.join(BASE_DIR, 'sql_scripts')

# Cache per lo stato dell'applicazione (es. ultima esecuzione DAG)
STATE_FILE = os.path.join(BASE_DIR, '.last_run_state.json')


# --- Configurazione Google Cloud ---
GCP_PROJECT_ID = os.getenv('GCP_PROJECT_ID', 'tim-cdc-prd-cu00001873p15-l30')
AGENTSPACE_PROJECT_ID = os.getenv('AGENTSPACE_PROJECT_ID', 'tim-cdc-svi-cu00003509p1-l30')
BIGQUERY_PROJECT = os.getenv('BIGQUERY_PROJECT', 'tim-cdc-prd-cu00001873p15-l30')

# Bucket GCS
GCS_BUCKET_NAME = os.getenv('GCS_BUCKET_NAME', 'cs-smartingestion-dml-area-prod-edlgcp-hg85k8')

# --- Configurazione Workflow di Upload ---
# Dizionario delle directory sorgente per l'upload. La chiave è il nome visualizzato nel menu.
UPLOAD_SOURCE_DIRECTORIES = {
    "File Dati": FILES_DATA,
    "Metadati": METADATA_DIR,
    "Specifiche SIF": SIF_DIR
}
GCS_INPUT_PATH = 'input'
GCS_WORK_PATH = 'work'

# Elenco dei bucket di destinazione per l'upload interattivo
GCS_TARGET_BUCKETS = [
    {
        'name': 'Cartella di Input (input)',
        'project_id': GCP_PROJECT_ID,
        'path': f"gs://{GCS_BUCKET_NAME}/{GCS_INPUT_PATH}/"
    },
    {
        'name': 'Cartella di Lavoro (work)',
        'project_id': GCP_PROJECT_ID,
        'path': f"gs://{GCS_BUCKET_NAME}/{GCS_WORK_PATH}/"
    }
]

# Composer
COMPOSER_LOCATION = os.getenv('COMPOSER_LOCATION', 'europe-west8')
COMPOSER_ENVIRONMENT = os.getenv('COMPOSER_ENVIRONMENT', 'comp2-prod-bc-edlgcp')
COMPOSER_PROJECT_ID = os.getenv('COMPOSER_PROJECT_ID', 'tim-cdc-prd-cu00001873p2-l30')
COMPOSER_DAG_NAME = os.getenv('COMPOSER_DAG_NAME', 'smart_ingestion')


# --- Configurazione AI Provider (Gemini) ---
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-1.5-flash-latest')


# --- Inizializzazione delle Directory ---
def initialize_directories():
    """Crea tutte le directory necessarie se non esistono."""
    dirs_to_create = [
        FILES_DATA,
        METADATA_DIR,
        FIELD_SPECIFICATIONS_DIR,
        SIF_METADATA_DIR,
        TEMPLATES_DIR,
        REPORTS_DIR,
        SQL_SCRIPTS_DIR,
        LOGS_DIR,
        STATISTICS_DIR,
        CACHE_DIR,
    ]
    for dir_path in dirs_to_create:
        os.makedirs(dir_path, exist_ok=True)

# Esegui l'inizializzazione all'avvio
initialize_directories()
