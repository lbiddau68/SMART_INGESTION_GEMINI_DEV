# SMART INGESTION GEMINI

Questo progetto fornisce una suite di strumenti per automatizzare il processo di ingestion di dati, dall'analisi di conformità alla generazione di metadati e al caricamento su cloud. L'architettura è modulare e permette di eseguire l'intero flusso di lavoro o solo step specifici in base alle necessità.

## Architettura Modulare a Step

Lo script principale (`main.py`) è progettato per essere eseguito in modalità "step-based". Utilizzando l'argomento `--steps`, è possibile specificare una o più fasi del processo da eseguire. Se l'argomento `--steps` non viene fornito, lo script eseguirà un flusso di default pensato per l'ingestion completa: `clean`, `analyze`, `upload-data`, `upload-metadata`.

### Step Disponibili

Ecco la lista completa degli step disponibili:

| Step              | Descrizione                                                                                                                                                           | Argomenti Richiesti                                    |
|-------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------|
| `sif`             | Elabora il file delle Specifiche di Interfaccia Funzionale (SIF). Converte PDF/TXT in JSON.                                                                            | `--sif`                                                |
| `clean`           | Pulisce il file di dati, correggendo il separatore di campo a punto e virgola (`;`) e sovrascrivendo il file originale.                                                  | `--data`                                               |
| `analyze`         | Esegue l'analisi di conformità completa, generando il report statistico in `STATISTICS/` e il file di metadati in `METADATA/`.                                            | `--sif`, `--data`, `--partition-date`, `--dataset`       |
| `upload-data`     | Carica il file di dati finale (con suffisso data) su un bucket Google Cloud Storage.                                                                                   | `--data`, `--partition-date`, `--gcs-bucket`           |
| `upload-metadata` | Carica il file di metadati su GCS in due destinazioni: il file `.metadata.json` standard va nella cartella `input`, mentre una copia rinominata `.metadata.accepted.json` va nella cartella `work`. | `--data`, `--partition-date`                           |
| `trigger-dag`     | Avvia una DAG in Google Cloud Composer, passando i metadati generati come configurazione.                                                                             | `--sif`, `--data`, `--partition-date`, `--dataset`, `--dag-id` |

---

## Esempi di Utilizzo

Assicurarsi di aver attivato l'ambiente virtuale prima di eseguire i comandi:
```bash
source /Users/lucabiddau/Documents/CODE/dev/bin/activate
```

### Esecuzione di un Singolo Step

**1. Processare solo le specifiche SIF:**
```bash
python main.py --steps sif --sif "percorso/al/tuo/file.pdf"
```

**2. Pulire solo un file di dati:**
```bash
python main.py --steps clean --data "percorso/al/tuo/file.csv"
```

**3. Eseguire solo l'analisi completa (metadati e statistiche):**
```bash
python main.py --steps analyze \
    --sif "field_specifications/OF_DB_Copertura_AB v2.4.pdf" \
    --data "FILES_DATA/OPENSTREAM_STANDARD.csv" \
    --partition-date "2025-07-10" \
    --dataset "bq_edlgcp_od_competitors"
```

**4. Caricare solo il file di dati su GCS:**
```bash
python main.py --steps upload-data \
    --data "FILES_DATA/OPENSTREAM_STANDARD.csv" \
    --partition-date "2025-07-10" \
    --gcs-bucket "gs://tuo-bucket/tuo-percorso/"
```

### Esecuzione di un Flusso Completo

Per eseguire l'intero processo di pulizia, analisi e caricamento, puoi specificare tutti gli step o lanciare il comando senza `--steps` per usare il flusso di default.

```bash
python main.py \
    --steps clean analyze upload-data upload-metadata \
    --sif "field_specifications/OF_DB_Copertura_AB v2.4.pdf" \
    --data "FILES_DATA/OPENSTREAM_STANDARD.csv" \
    --partition-date "2025-07-10" \
    --dataset "bq_edlgcp_od_competitors" \
    --gcs-bucket "gs://tuo-bucket/tuo-percorso/"
```

### Triggerare una DAG in Google Cloud Composer

Questo step permette di avviare una DAG specificata in Composer, passando automaticamente i metadati generati come configurazione.

**Prerequisiti:**
- Lo step `analyze` deve essere stato eseguito con successo in una fase precedente o nella stessa esecuzione.
- Le variabili d'ambiente `COMPOSER_LOCATION` e `COMPOSER_ENVIRONMENT_NAME` devono essere configurate in `config/settings.py`.
- L'utente deve essere autenticato con Google Cloud (`gcloud auth login`).

L'argomento `--dag-id` è obbligatorio.

```bash
# Esegue l'analisi e immediatamente dopo triggera la DAG
python main.py \
    --sif "OF_DB_Copertura_AB v2.4.pdf" \
    --data "openstream_standard_20250710.csv" \
    --partition-date 2025-07-10 \
    --dataset "bq_edlgcp_smart" \
    --steps analyze trigger-dag \
    --dag-id "smart_ingestion_dag"
```

## Descrizione

Il programma `main.py` orchestra un flusso di analisi e generazione metadati basato su parametri forniti in input. Il flusso operativo è il seguente:

1.  **Riceve i percorsi** del file delle Specifiche di Interfaccia Funzionale (`--sif`) e del file dati (`--data`).
2.  **Carica le specifiche (SIF)**: Utilizza un gestore (`SifManager`) in grado di processare SIF in formato PDF, JSON o TXT. Se il file è un PDF, ne estrae il contenuto e usa l'API Gemini per generare una struttura JSON, che viene salvata per usi futuri.
3.  **Analizza la conformità**: Confronta l'header del file dati con i campi definiti nelle specifiche SIF.
4.  **Genera un Report**: Produce un file di testo con i dettagli della conformità, evidenziando i campi corrispondenti, quelli mancanti nel file dati e quelli extra.
5.  **Genera i Metadati**: Se l'analisi di conformità ha successo, genera un file `.metadata.json` seguendo le regole e i vincoli specificati nel template `input_metadata.json` e nelle istruzioni.

## Attivazione

1.  Assicurarsi di avere Python 3.9+ installato.
2.  Attivare l'ambiente virtuale:
    ```bash
    source /Users/lucabiddau/Documents/CODE/dev/bin/activate
    ```
3.  Installare le dipendenze:
    ```bash
    pip install -r requirements.txt
    ```
4.  Configurare le variabili d'ambiente nel file `.env`:
    ```
    GEMINI_API_KEY=your_gemini_api_key
    ```
5.  Eseguire lo script:
    ```bash
    # Esempio di esecuzione per analisi di conformità e generazione metadati
    python main.py --sif <percorso_file_sif> --data <percorso_file_dati_csv>
    ```

## Nuova Struttura del Progetto

Il progetto è stato riorganizzato con la seguente struttura:

```
SMART_INGESTION/
├── main.py                       # Script principale
├── main_metadata_generator.py     # Script legacy (mantenuto per compatibilità)
├── config/                       # Configurazioni
│   ├── __init__.py
│   └── settings.py               # Impostazioni globali
├── src/                          # Codice sorgente
│   ├── __init__.py
│   ├── ai_providers/             # Provider AI
│   ├── connectors/               # Connettori a servizi esterni
│   ├── generators/               # Generatori di file
│   └── utils/                    # Utilità varie
```

## Nuove Funzionalità

- **Generazione di Query SQL**: Il programma può generare query SQL per verificare la presenza di valori NULL in tabelle BigQuery.
- **Configurazione Centralizzata**: Le impostazioni globali sono ora gestite nel file `config/settings.py`.
- **Struttura Modulare**: Il codice è stato organizzato in moduli per una migliore manutenibilità.

## Vincoli nella composizione dei metadati

*   **File CSV di Input:**
    *   **Delimitatore Obbligatorio:** Il file deve **obbligatoriamente** usare il punto e virgola (`;`) come separatore di campo. I metadati generati riporteranno questo separatore, e qualsiasi discrepanza causerà errori nelle procedure di caricamento a valle.

*   **Nomi file CSV:**
    *   Devono essere in minuscolo.
    *   Devono seguire il formato `nome_YYYYMMDD.csv` (es. `infratel_20250202.csv`).
*   **File SIF:**
    *   Devono avere lo stesso nome base del file CSV, con estensione `.sif.txt` (es. `infratel_20250202.sif.txt`).
    *   Devono essere nella directory `field_specifications`.
    *   Ogni riga deve iniziare con il nome della colonna del CSV, seguito da `Type:` e `Descrizione funzionale:`.
*   **Template JSON:**
    *   Il file `input_metadata.json` contiene il template per i metadati.
    *   Il campo `mastercat.separatore` definisce il separatore di default.
*   **Output JSON:**
    *   Il file JSON dei metadati viene salvato nella directory corrente con il nome `nome_base.metadata.json`.
    *   La struttura del file JSON è composta da:
        *   `areadati`: area dati (sempre "SMART_INGESTION").
        *   `ambito`: ambito (sempre "M").
        *   `clientela`: clientela (sempre "Consumer").
        *   `entity_logica`: nome base del file CSV.
        *   `entity_name`: nome del file CSV senza data.
        *   `mastercat`: informazioni globali sul dataset.
            *   `path_fe`: percorso FE (sempre "/staging/bq_edlgcp_smart/").
            *   `path_hdfs`: nome base del file CSV.
            *   `path_hive`: percorso Hive.
            *   `entity_hive`: nome base del file CSV.
            *   `frequenza`: frequenza (sempre "UnaTantum").
            *   `logica_agg`: logica di aggregazione (sempre "Foto").
            *   `tipo_flusso`: tipo di flusso (sempre "separatore").
            *   `separatore`: separatore del file CSV.
            *   `head`: indica se il file ha header (sempre "Y").
            *   `tail`: indica se il file ha tail (sempre "N").
            *   `delimitatore`: delimitatore (sempre "\"").
            *   `write_mode`: modalità di scrittura (sempre "APPEND").
            *   `year_tag_index`: indice dell'anno (sempre "1").
            *   `month_tag_index`: indice del mese (sempre "1").
            *   `day_tag_index`: indice del giorno (sempre "1").
            *   `file_encoding`: encoding del file (sempre "UTF-8").
            *   `dataset_bigquery`: nome del dataset BigQuery (inserito dall'utente).
        *   `detailcat`: array di oggetti, uno per ogni colonna del CSV.
            *   `column_name`: nome della colonna in minuscolo.
            *   `functional_name`: nome funzionale della colonna (dal file SIF).
            *   `data_type_cloud`: tipo di dato per BigQuery (STRING, FLOAT64, INTEGER, DATE).
*   **Output:**
    *   Il file JSON dei metadati viene salvato nella directory corrente con il nome `nome_base.metadata.json`.

## Note

*   Il programma utilizza l'API Gemini per il confronto tra l'header del CSV e le specifiche del file SIF.
*   Il programma genera un report diagnostico in un file di testo.
*   Il programma richiede l'inserimento del nome del dataset BigQuery.