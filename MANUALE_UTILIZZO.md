# Manuale di Utilizzo - SMART_INGESTION

## Introduzione

SMART_INGESTION è un programma per la generazione di metadati a partire da file CSV e per la creazione di query SQL per l'analisi dei valori NULL in tabelle BigQuery. Questo manuale descrive come utilizzare il programma, i vincoli da rispettare e le configurazioni necessarie.

## Requisiti di Sistema

- Python 3.9 o superiore
- Virtual environment configurato in: `/Users/lucabiddau/Documents/CODE/dev/bin/activate`
- Accesso a Google BigQuery (per l'esecuzione delle query generate)

## Struttura del Progetto

```
SMART_INGESTION/
├── main.py                       # Script principale
├── main_metadata_generator.py     # Script per la generazione dei metadati
├── config/                       # Configurazioni
│   ├── __init__.py
│   └── settings.py               # Impostazioni globali
├── src/                          # Codice sorgente
│   ├── __init__.py
│   ├── ai_providers/             # Provider AI
│   ├── connectors/               # Connettori a servizi esterni
│   │   ├── authenticator_gcloud.py # Autenticazione Google Cloud
│   │   └── gcs_connector.py       # Connettore per Google Cloud Storage
│   ├── generators/               # Generatori di file
│   │   ├── ai_analysis_generator.py # Generatore di analisi AI
│   │   ├── genera_metadata_json.py # Generatore di metadati JSON
│   │   └── generate_sql_null_check_fixed.py # Generatore di query SQL
│   └── utils/                    # Utilità varie
├── FILES_DATA/                   # Directory per i file CSV
├── METADATA/                     # Directory per i file di metadati JSON
├── STATISTICS/                   # Directory per i report e i file SQL generati
├── field_specifications/         # Specifiche dei campi (SIF)
├── templates/                    # Directory per i template e istruzioni
├── logs/                         # Directory per i file di log e report
├── backup/                       # Script non più utilizzati
└── MANUALE_UTILIZZO.md           # Questo manuale
```

## Utilizzo del Programma via CLI

L'interfaccia a riga di comando (CLI) è il metodo principale per interagire con il programma. Permette di eseguire l'intero flusso di ingestion o singoli step in modo modulare.

### 1. Attivazione dell'Ambiente Virtuale

Prima di eseguire qualsiasi comando, attivare sempre l'ambiente virtuale:
```bash
source /Users/lucabiddau/Documents/CODE/dev/bin/activate
```

### 2. Comando Principale

Il comando base per avviare il programma è:
```bash
python main.py --steps [STEP...] --sif <NOME_FILE_SIF> --data <NOME_FILE_DATI> --partition-date <DATA_PARTIZIONE> [OPZIONI...]
```

### 3. Argomenti Principali
- `--steps`: (Obbligatorio) Uno o più step da eseguire. Gli step vengono eseguiti nell'ordine in cui vengono forniti.
- `--sif`: (Obbligatorio) Nome del file delle Specifiche di Interfaccia Funzionale (es. `mia_sif.pdf`). Il file deve trovarsi nella directory `field_specifications`.
- `--data`: (Obbligatorio) Nome del file dati (es. `mio_file_20250101.csv`). Il file deve trovarsi in `FILES_DATA`.
- `--partition-date`: (Obbligatorio) Data di partizione nel formato `YYYY-MM-DD`.

### 4. Descrizione degli Step Eseguibili

1.  **`sif`**: Processa il file SIF (PDF, TXT) e lo converte in un formato JSON standardizzato, salvandolo in `field_specifications`.
2.  **`clean`**: Esegue la pulizia del file dati. Questo include:
    *   **Controllo Codifica**: Verifica che il file sia in UTF-8. Se non lo è, lo converte automaticamente.
    *   **Controllo Delimitatore**: Assicura che il delimitatore di campo sia il punto e virgola (`;`).
    *   Crea una copia di backup del file originale (`<nome>_origin.csv`).
3.  **`analyze`**: Esegue l'analisi di conformità tra il file dati e le specifiche SIF, calcola statistiche e genera il file di metadati (`<nome>.metadata.json`) nella directory `METADATA`.
4.  **`upload-data`**: Carica il file dati pulito su Google Cloud Storage, nella destinazione `input` specificata in `config/settings.py`.
5.  **`upload-metadata`**: Gestisce un processo di upload critico per i metadati, assicurando che siano pronti per le pipeline di elaborazione a valle. Il processo si articola come segue:
    *   **Upload Iniziale**: Il file di metadati standard (es. `<nome_entita>.metadata.json`) viene caricato nella cartella `input` del bucket GCS, come specificato in `config/settings.py`.
    *   **Rinomina Locale**: Dopo l'upload, il file locale viene rinominato in `<nome_entita>.metadata.accepted.json`. Questa rinomina agisce come una marcatura, indicando che il file è stato accettato e inviato per l'elaborazione.
    *   **Upload Finale**: Il file rinominato (`.accepted.json`) viene quindi caricato nella cartella `work` dello stesso bucket GCS.
    *   **Scopo**: Questa procedura a due fasi permette di tracciare in modo robusto lo stato dei metadati: la versione in `input` rappresenta la richiesta originale, mentre la versione in `work` conferma la presa in carico da parte del sistema.
6.  **`trigger-dag`**: Attiva e monitora una DAG in Google Cloud Composer, passando la configurazione letta dal file di metadati.

### 5. Esempio di Esecuzione Completa

```bash
# Esegue l'intero flusso, dalla pulizia all'upload, per un determinato file
python main.py --steps clean analyze upload-data upload-metadata --sif "OF_DB_Copertura_AB v2.4.pdf" --data "openstream_standard_20250710.csv" --partition-date "2025-07-10"
```

## Vincoli e Configurazioni

### Formato dei File CSV

- I file CSV devono avere un header nella prima riga
- Il programma supporta automaticamente diverse codifiche (UTF-8, Latin-1)
- Il separatore viene rilevato automaticamente, ma è preferibile utilizzare `;` o `,`

### Output e File Generati

- **File di metadati JSON**: Vengono salvati nella directory `METADATA/`
- **File SQL per controllo NULL**: Vengono salvati nella directory `STATISTICS/`
- **Report di analisi**: Vengono salvati nella directory `logs/`
- **File di log**: Vengono salvati nella directory `logs/` con timestamp

### Struttura dei Metadati

Il file di metadati generato contiene:
- Informazioni generali sul file (`mastercat`)
- Dettagli sulle colonne (`detailcat`)
- Nome dell'entità logica (`entity_logica`)
- Dataset BigQuery (`mastercat.dataset_bigquery`)

### Generazione delle Query SQL

Per la generazione delle query SQL è necessario:
1. Specificare il nome del dataset BigQuery (parametro `--dataset`)
2. Avere un file di metadati valido con i nomi delle colonne corretti

Le query SQL generate includono:
- Query per verificare i NULL per partizione
- Query per verificare i NULL per colonna
- (Opzionale) Query per confrontare i NULL tra CSV e BigQuery

### Percorsi e Nomi File

- I file di metadati vengono salvati nella directory `METADATA/` come `<entity_name>.metadata.json`
- I file SQL vengono salvati nella directory `STATISTICS/` con i nomi:
  - `<entity_name>_null_check.sql` (per il controllo dei NULL)
  - `<entity_name>_comparison.sql` (per il confronto CSV-BigQuery)
- I report di analisi vengono salvati nella directory `logs/` come `business_analysis_report_<timestamp>.txt`
- I file di log vengono salvati nella directory `logs/` come `smart_ingestion_<timestamp>.log` o `metadata_generator_<timestamp>.log`

## File Necessari per il Funzionamento

Il programma SMART_INGESTION richiede diversi file per funzionare correttamente. Ecco una descrizione dettagliata di tutti i file necessari, sia obbligatori che opzionali, e le relazioni tra di essi.

### File Obbligatori

1. **File CSV da analizzare**
   - **Percorso**: Tipicamente nella directory `FILES_DATA/`
   - **Formato**: File CSV con separatore (preferibilmente `;` o `,`)
   - **Requisiti**: 
     - Deve avere un header nella prima riga
     - Deve essere leggibile (UTF-8 o Latin-1)
     - Deve contenere dati coerenti con l'header
   - **Esempio**: `FILES_DATA/egon_of_easy_del_20250128.csv`

2. **File `.env` con API key**
   - **Percorso**: Nella root del progetto
   - **Contenuto**: `GEMINI_API_KEY=your_api_key_here`
   - **Scopo**: Necessario per le funzionalità di analisi AI

3. **File template JSON**
   - **Percorso**: `templates/input_metadata.json`
   - **Scopo**: Fornisce la struttura base per il file di metadati generato
   - **Nota**: Viene utilizzato come punto di partenza per la generazione dei metadati

4. **File di istruzioni per la generazione dei metadati**
   - **Percorso**: `templates/istruzioni_generazione_metadata.txt`
   - **Scopo**: Contiene le istruzioni per la generazione dei metadati

### File Opzionali

1. **File SIF (Specifiche Informative File)**
   - **Percorso**: `field_specifications/<nome_file>.sif`
   - **Formato**: File di testo con specifiche per ogni colonna
   - **Naming Convention**: Deve avere lo stesso nome base del file CSV
   - **Esempio**: Se il CSV è `egon_of_easy_del_20250128.csv`, il SIF dovrebbe essere `egon_of_easy_del_20250128.sif` o `egon_of_easy_del.sif`
   - **Bypass**: Può essere ignorato usando l'opzione `--no-sif`

2. **File di metadati esistente**
   - **Percorso**: `METADATA/<entity_name>.metadata.json`
   - **Scopo**: Può essere utilizzato come input per generare solo le query SQL
   - **Utilizzo**: Con il parametro `--metadata`

### Relazioni e Vincoli tra i File

1. **Relazione CSV-SIF**:
   - Il file SIF deve avere lo stesso nome base del file CSV
   - Se il file SIF non esiste, è necessario usare l'opzione `--no-sif`
   - Il file SIF contiene specifiche dettagliate per ogni colonna del CSV

2. **Relazione CSV-Metadati**:
   - Il file di metadati generato prende il nome dall'entità logica estratta dal CSV
   - Il nome dell'entità logica è determinato dal nome del file CSV (senza estensione e timestamp)

3. **Relazione Metadati-SQL**:
   - I file SQL generati prendono il nome dal file di metadati
   - Richiedono che il dataset BigQuery sia specificato nei metadati

4. **Relazione con il file `.env`**:
   - Necessario per le funzionalità di analisi AI
   - Se mancante, alcune funzionalità avanzate non saranno disponibili

### Directory Necessarie

Il programma si aspetta che le seguenti directory esistano:

1. `FILES_DATA/` - Per i file CSV da analizzare
2. `METADATA/` - Per i file di metadati generati
3. `STATISTICS/` - Per i file SQL generati
4. `logs/` - Per i file di log e report
5. `templates/` - Per i template e le istruzioni
6. `field_specifications/` - Per i file SIF (opzionale)

Se queste directory non esistono, il programma tenterà di crearle automaticamente.

## Risoluzione dei Problemi

### Errori Comuni

1. **File CSV non trovato**:
   - Verificare che il percorso del file CSV sia corretto
   - Assicurarsi che il file abbia i permessi di lettura

2. **Errore di codifica**:
   - Il programma tenta automaticamente diverse codifiche
   - Se persistono problemi, convertire il file in UTF-8

3. **Errore durante la generazione SQL**:
   - Verificare che il dataset BigQuery sia specificato
   - Controllare che i nomi delle colonne nel file di metadati siano corretti

## Note Importanti

- Le query SQL generate sono specifiche per Google BigQuery
- Il programma presuppone che la tabella BigQuery abbia la stessa struttura del file CSV
- Per eseguire le query, è necessario avere accesso al progetto BigQuery `tim-cdc-prd-cu00001873p2-l30`

## Configurazione del Programma

Le configurazioni globali del programma si trovano nel file `config/settings.py`. Qui è possibile modificare:

- Directory per i dati (`DATA_DIR`)
- Directory per i metadati (`METADATA_DIR`)
- Directory per le statistiche (`STATISTICS_DIR`)
- Directory per i log (`LOGS_DIR`)
- Directory per i template (`TEMPLATES_DIR`)
- Progetto BigQuery
- Codifiche predefinite e separatori
- Livello di logging
- Provider AI predefinito

## Esempio di Flusso di Lavoro Completo

1. Attivare l'ambiente virtuale:
   ```bash
   source /Users/lucabiddau/Documents/CODE/dev/bin/activate
   ```

2. Eseguire il programma con un file CSV e specificare il dataset:
   ```bash
   python main.py --csv FILES_DATA/mio_file.csv --dataset mio_dataset
   ```

3. Verificare il file di metadati generato in `METADATA/`:
   ```bash
   cat METADATA/mio_file.metadata.json
   ```

4. Controllare le query SQL generate nella directory `STATISTICS/`:
   ```bash
   cat METADATA/STATISTICS/mio_file_null_check.sql
   ```

5. Eseguire le query in BigQuery per analizzare i valori NULL

6. Verificare i report di analisi generati nella directory `logs/`:
   ```bash
   cat logs/business_analysis_report_<timestamp>.txt
   ```

7. Confrontare i risultati con la tabella di distribuzione dei valori NULL mostrata dal programma
