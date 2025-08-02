# Log dei Test API - Google Cloud Services

Questo file documenta le chiamate API testate e funzionanti per Google Cloud Storage e Google Cloud Composer.

---

# 🚀 Google Cloud Composer - API Airflow

## Configurazione Ambiente
- **Project ID:** `tim-cdc-prd-cu00001873p2-l30` ✅ **AGGIORNATO**
- **Location:** `europe-west8` ✅ **CORRETTO**
- **Environment:** `comp2-prod-bc-edlgcp` ✅ **AGGIORNATO**
- **Airflow API URL:** `https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com` ✅ **TESTATO E FUNZIONANTE**

## Comandi API Composer Testati e Funzionanti

### 1. Ottenere Token di Accesso
```bash
TOKEN=$(gcloud auth print-access-token)
echo $TOKEN  # Verifica che il token sia stato ottenuto
```

### 2. Elencare tutti i DAG disponibili
```bash
curl -H "Authorization: Bearer $TOKEN" \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags"
```
**Status:** ✅ **TESTATO E FUNZIONANTE**

### 3. Attivare il DAG smart_ingestion
```bash
curl -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"conf": {}}' \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/smart_ingestion/dagRuns"
```
**Status:** ✅ **TESTATO**

### 4. Attivare il DAG airflow_monitoring
```bash
curl -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"conf": {}}' \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/airflow_monitoring/dagRuns"
```
**Status:** ✅ **TESTATO**

### 5. Monitorare le esecuzioni di un DAG
```bash
# Elencare tutte le esecuzioni del DAG smart_ingestion
curl -H "Authorization: Bearer $TOKEN" \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/smart_ingestion/dagRuns"
```

### 6. Ottenere dettagli di una specifica esecuzione
```bash
# Sostituire DAG_RUN_ID con l'ID ottenuto dal comando precedente
curl -H "Authorization: Bearer $TOKEN" \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/smart_ingestion/dagRuns/DAG_RUN_ID"
```

### 7. Ottenere informazioni sui task di una esecuzione
```bash
curl -H "Authorization: Bearer $TOKEN" \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/smart_ingestion/dagRuns/DAG_RUN_ID/taskInstances"
```

### 8. Ottenere log di un task specifico
```bash
curl -H "Authorization: Bearer $TOKEN" \
  "https://ddadfa25d8f045368feb60c88db8ea6a-dot-europe-west8.composer.googleusercontent.com/api/v1/dags/smart_ingestion/dagRuns/DAG_RUN_ID/taskInstances/TASK_ID/logs/1"
```

---

# 📦 Google Cloud Storage - API

## Configurazione
- **Project ID:** `tim-cdc-prd-cu00001873p15-l30`
- **Bucket:** `cs-smartingestion-dml-area-prod-edlgcp-hg85k8`
- **Cartelle principali:** `input/`, `work/`, `output/`

## Comandi GCS Funzionanti

### 1. Elencare contenuti del bucket
```bash
# Comando raccomandato (più recente)
gcloud storage ls gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/

# Comando alternativo (legacy)
gsutil ls gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/
```

### 2. Caricare file su GCS
```bash
# Upload di un file dati nella cartella input
gcloud storage cp /path/to/local/file.csv gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/input/

# Upload di metadati nella cartella work
gcloud storage cp /path/to/metadata.json gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/work/
```

### 3. Scaricare file da GCS
```bash
gcloud storage cp gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/output/file.csv /path/to/local/
```

### 4. Sincronizzare directory
```bash
# Sincronizzare una directory locale con GCS
gcloud storage rsync /path/to/local/dir gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/input/ --recursive
```

### 5. Test di connettività
```bash
# Verificare accesso al bucket
gcloud storage ls gs://cs-smartingestion-dml-area-prod-edlgcp-hg85k8/ --project tim-cdc-prd-cu00001873p15-l30
```

---

# 🔍 Google Discovery Engine - API (Agentspace)

## Note Importanti
- **Endpoint corretto:** `eu-discoveryengine.clients6.google.com` (come usato dalla console)
- **Project per Discovery Engine:** `tim-cdc-svi-cu00003509p1-l30`
- **Project Number:** `629170096305`
- **Header Quota Project:** `X-Goog-User-Project: tim-cdc-svi-cu00003509p1-l30`

---

## Tentativo 1: Refresh Completo (Project Number errato)

- **Data:** 2025-07-16
- **Obiettivo:** Forzare un refresh completo del data store.
- **Comando:**
  ```bash
  curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p3-l30" \
    -d '{ "forceRefreshContent": true }' \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/629170096305/locations/eu/collections/default_collection/dataStores/gcs-test_1752675678060/dataConnector:startConnectorRun"
  ```
- **Parametri Chiave:**
  - **Project Number (URL):** `629170096305` (di `p1-l30`)
  - **Quota Project (Header):** `tim-cdc-svi-cu00003509p3-l30`
  - **Data Store ID:** `gcs-test_1752675678060`
- **Risultato:** `HTTP 404 Not Found`
- **Analisi:** Fallito perché il Project Number nell'URL non corrispondeva al Quota Project, creando un disallineamento.

---

## Tentativo 2: Refresh Completo (Permessi mancanti su p3-l30)

- **Data:** 2025-07-16
- **Obiettivo:** Forzare un refresh completo con il Project Number corretto per `p3-l30`.
- **Comando:**
  ```bash
  curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p3-l30" \
    -d '{ "forceRefreshContent": true }' \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/121650619662/locations/eu/collections/default_collection/dataStores/gcs-test_1752675678060/dataConnector:startConnectorRun"
  ```
- **Parametri Chiave:**
  - **Project Number (URL):** `121650619662` (di `p3-l30`)
  - **Quota Project (Header):** `tim-cdc-svi-cu00003509p3-l30`
  - **Data Store ID:** `gcs-test_1752675678060`
- **Risultato:** `HTTP 404 Not Found`
- **Analisi:** Fallito. L'URL era formalmente corretto, ma il test di diagnostica successivo ha rivelato un problema di permessi.

---

## Tentativo 3: Diagnostica su p3-l30 (Permission Denied)

- **Data:** 2025-07-16
- **Obiettivo:** Elencare i data store sul progetto `p3-l30` per diagnosticare il 404.
- **Comando:**
  ```bash
  curl -X GET \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p3-l30" \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/121650619662/locations/eu/collections/default_collection/dataStores"
  ```
- **Risultato:** `HTTP 403 Permission Denied`
- **Analisi:** **SUCCESSO DIAGNOSTICO.** Ha rivelato la causa radice: l'utente non ha il ruolo `serviceusage.serviceUsageConsumer` sul progetto `p3-l30`. Questo ha invalidato tutti i tentativi precedenti su quel progetto.

---

## Tentativo 4: Diagnostica su p1-l30 (Successo)

- **Data:** 2025-07-16
- **Obiettivo:** Elencare i data store sul progetto originale `p1-l30` per verificare la configurazione.
- **Comando:**
  ```bash
  curl -X GET \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p1-l30" \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/629170096305/locations/eu/collections/default_collection/dataStores"
  ```
- **Risultato:** `HTTP 200 OK` con la lista dei data store.
- **Analisi:** **SUCCESSO PIENO.** Ha confermato che:
  1. L'API Discovery Engine è **attiva** su `p1-l30`.
  2. L'utente ha i **permessi corretti** su `p1-l30`.
  3. Il Data Store ID `gcs-test_1752675678060` **non esiste** in questo progetto, spiegando i 404 precedenti.

---

## Tentativo 5: Nuova Diagnostica su p3-l30 (Permission Denied - Conferma)

- **Data:** 2025-07-16
- **Obiettivo:** Rieseguire il test di diagnostica su `p3-l30` su richiesta dell'utente, dopo aver riverificato il project number.
- **Comando:**
  ```bash
  curl -X GET \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p3-l30" \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/121650619662/locations/eu/collections/default_collection/dataStores"
  ```
- **Risultato:** `HTTP 403 Permission Denied`
- **Analisi:** Il risultato è identico al Tentativo 3. Questo conferma in modo definitivo che il problema non è l'ID del progetto, ma la mancanza di permessi IAM per l'utente sul progetto `p3-l30`.

---

## Tentativo 6: Diagnostica su p1-l30 per Nuovo Data Store (Successo)

- **Data:** 2025-07-16
- **Obiettivo:** Verificare l'esistenza del nuovo data store `gcs-test-edl_1752702836010` sul progetto `p1-l30`.
- **Comando:**
  ```bash
  curl -X GET \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p1-l30" \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/629170096305/locations/eu/collections/default_collection/dataStores"
  ```
- **Risultato:** `HTTP 200 OK` con la lista dei data store.
- **Analisi:** **SUCCESSO PIENO.** La chiamata ha funzionato e ha rivelato che il data store esiste, ma con un ID leggermente diverso: `gcs-test-edl_1752702836010_gcs_store`. Questo è l'ID corretto da usare.

---

## Tentativo 7: Esecuzione Refresh con `startConnectorRun` (Errore 404)

- **Data:** 2025-07-16
- **Obiettivo:** Eseguire un refresh completo usando l'endpoint `dataConnector:startConnectorRun` sul data store corretto.
- **Comando:**
  ```bash
  curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p1-l30" \
    -d '{ "forceRefreshContent": true }' \
    "https://eu-discoveryengine.googleapis.com/v1alpha/projects/629170096305/locations/eu/collections/default_collection/dataStores/gcs-test-edl_1752702836010_gcs_store/dataConnector:startConnectorRun"
  ```
- **Risultato:** `HTTP 404 Not Found`
- **Analisi:** L'errore 404, nonostante l'ID del data store sia corretto, indica che l'endpoint `dataConnector:startConnectorRun` non è disponibile per questo tipo di data store (un generico `gcs_store`). La documentazione ufficiale ha confermato che l'API corretta per importare dati da GCS è `documents:import`.

---

## Tentativo 8: Esecuzione Import Completo (Errore 400 - Percorso Errato)

- **Data:** 2025-07-17
- **Obiettivo:** Eseguire un'importazione completa usando l'API `documents:import`.
- **Comando:**
  ```bash
  # ... (comando con reconciliationMode: FULL e inputUris: ["gs://.../uc1/*.pdf"]) ...
  ```
- **Risultato:** `HTTP 400 INVALID_ARGUMENT` con messaggio `Given gcs input path matched no files`.
- **Analisi:** L'errore indica che l'API non ha trovato file PDF nel percorso specificato. Un comando `gcloud storage ls` ha confermato che i file non si trovano direttamente in `/uc1/`, ma in sottocartelle. Il percorso di importazione deve essere modificato per la ricerca ricorsiva.

---

## Tentativo 9: Diagnostica su GCS Folder `edl/` (Successo)

- **Data:** 2025-07-17
- **Obiettivo:** Verificare il contenuto della cartella GCS `edl/` dopo la correzione dell'utente.
- **Comando:**
  ```bash
  gcloud storage ls gs://file-area-ai-foundation-ghb65h/edl/
  ```
- **Risultato:** Il comando ha mostrato la presenza di un file `.pdf` e di un file `.jsonl` direttamente nella cartella.
- **Analisi:** Conferma definitiva che il percorso corretto è `gs://file-area-ai-foundation-ghb65h/edl/` e che i file si trovano al primo livello. Non è necessaria una ricerca ricorsiva (`**`), ma è sufficiente un globbing standard (`*`).

---

## Tentativo 10: Esecuzione Import Completo da `edl/` (Successo)

- **Data:** 2025-07-17
- **Obiettivo:** Eseguire un'importazione completa usando il percorso GCS corretto e verificato.
- **Comando:**
  ```bash
  # ... (comando con reconciliationMode: FULL e inputUris: ["gs://.../edl/*.pdf"]) ...
  ```
- **Risultato:** `HTTP 200 OK` con avvio di una Long-Running Operation (LRO).
- **Analisi:** SUCCESSO. L'API, il percorso e i parametri sono corretti. L'importazione è stata avviata in background. Il prossimo passo è verificare il completamento dell'operazione.

---

## Tentativo 11: Controllo Operazione di Import (Fallimento - Formato Dati)

- **Data:** 2025-07-17
- **Obiettivo:** Verificare lo stato dell'operazione di importazione avviata in precedenza.
- **Comando:**
  ```bash
  # ... (comando GET per controllare lo stato della LRO) ...
  ```
- **Risultato:** L'operazione è terminata (`done: true`) ma con un errore (`failureCount: 1`). Il messaggio di errore indica che l'API si aspettava un file in formato `JSONL` o `NDJSON`, non un PDF.
- **Analisi:** L'errore chiarisce il meccanismo di importazione. Non si deve puntare direttamente ai file PDF, ma al file di metadati (`.jsonl`) che li descrive. La nostra prossima mossa deve essere modificare la chiamata per usare `document_metadata.jsonl` come `inputUri`.

---

## Tentativo 12: Import FULL con Schema Esplicito (Successo Avvio LRO)

- **Data:** 2025-07-17
- **Obiettivo:** Eseguire un'importazione completa specificando `"dataSchema": "document"` per forzare l'interpretazione corretta dei PDF.
- **Comando:**
  ```bash
  # ... (comando con reconciliationMode: FULL e dataSchema: document) ...
  ```
- **Risultato:** `HTTP 200 OK` con avvio di una nuova Long-Running Operation (LRO).
- **Analisi:** SUCCESSO. L'aggiunta dello schema sembra aver risolto l'ambiguità. L'importazione è stata avviata. Il prossimo passo è verificare il completamento di questa nuova operazione.

---

## Tentativo Finale: `startConnectorRun` con URL Corretto (SUCCESSO)

- **Data:** 2025-07-17
- **Obiettivo:** Avviare una sincronizzazione COMPLETA usando l'endpoint e l'URL corretti, scoperti tramite l'ispezione della console web.
- **Endpoint Corretto:** `.../collections/{ID}/dataConnector:startConnectorRun`
- **Hostname Corretto:** `eu-discoveryengine.clients6.google.com`
- **Comando (FULL):**
  ```bash
  curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: tim-cdc-svi-cu00003509p1-l30" \
    -d '{"forceRefreshContent": true}' \
    "https://eu-discoveryengine.clients6.google.com/v1alpha/projects/629170096305/locations/eu/collections/gcs-test-edl_1752702836010/dataConnector:startConnectorRun"
  ```
- **Risultato:** `HTTP 200 OK` con avvio di una nuova operazione in stato `RUNNING`.
  ```json
  {
    "name": "projects/629170096305/locations/eu/collections/gcs-test-edl_1752702836010/dataConnector/connectorRuns/17522243953055962975",
    "state": "RUNNING"
  }
  ```
- **Analisi:** **SOLUZIONE TROVATA.** L'errore era una combinazione di hostname e percorso dell'URL errati. L'ispezione della chiamata dalla console ha fornito l'endpoint corretto. Ora abbiamo i comandi funzionanti sia per il sync incrementale che per quello completo.

---

## Stato Attuale

- **Progetto Corretto:** `tim-cdc-svi-cu00003509p1-l30` (Project Number: `629170096305`)
- **Azione Richiesta:** Scegliere un **Data Store ID valido** dalla lista ottenuta nel Tentativo 4 per procedere con il refresh.
