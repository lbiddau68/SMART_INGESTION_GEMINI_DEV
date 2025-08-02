import os
import json
import re
import csv
import logging
import argparse
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv
import google.generativeai as genai
import traceback
from pathlib import Path
from tabulate import tabulate
from collections import OrderedDict
import json5  # Più tollerante con JSON malformati
from json_cleaner import clean_and_parse_json  # Importa la funzione di pulizia JSON

# Importa la funzione per generare il file SQL
from src.generators.generate_sql_null_check_fixed import generate_bigquery_null_check_sql, generate_comparison_query

# Importa le configurazioni dal nuovo modulo settings
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config.settings import (
    BASE_DIR, DATA_DIR, METADATA_DIR, STATISTICS_DIR, 
    LOGS_DIR, TEMPLATES_DIR, LOG_LEVEL, LOG_FORMAT
)

# Configurazione logging (log sia su file che a video)
from datetime import datetime
log_file = os.path.join(LOGS_DIR, f"metadata_generator_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
os.makedirs(LOGS_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)

# Percorsi assoluti
INSTRUCTIONS_FILE = os.path.join(TEMPLATES_DIR, "istruzioni_generazione_metadata.txt")
SPECIFICATIONS_DIR = os.path.join(BASE_DIR, "field_specifications")
INPUT_DIR = DATA_DIR
TEMPLATE_FILE = os.path.join(TEMPLATES_DIR, "input_metadata.json")

def verifica_file(file_path: str, descrizione: str) -> str:
    """Verifica l'esistenza di un file e restituisce il percorso assoluto."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"{descrizione} non trovato: {file_path}")
    return file_path

def leggi_istruzioni(file_path: str) -> str:
    """Legge il file delle istruzioni."""
    file_path = verifica_file(file_path, "File delle istruzioni")
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        raise IOError(f"Errore durante la lettura del file delle istruzioni: {e}")

def leggi_specifiche(file_path: str, encoding='utf-8') -> str:
    """Legge il file delle specifiche."""
    file_path = verifica_file(file_path, "File delle specifiche")
    try:
        with open(file_path, 'r', encoding=encoding) as f:
            return f.read()
    except Exception as e:
        raise IOError(f"Errore durante la lettura del file delle specifiche con codifica {encoding}: {e}")

def estrai_partinome(nome_file: str) -> tuple:
    """
    Estrae il nome base e la data dal nome del file.
    Il formato atteso è: nome_YYYYMMDD.csv (tutto in minuscolo)
    """
    match = re.match(r"^(.+?)_(\d{8})\.csv$", nome_file)
    if not match:
        raise ValueError(
            f"Formato nome file non valido: {nome_file}. Il nome deve seguire il formato 'nome_YYYYMMDD.csv'."
        )
    return match.group(1).lower(), match.group(2)

def carica_template(template_json: str) -> dict:
    """Carica il template JSON e gestisce eventuali errori di parsing."""
    template_json = verifica_file(template_json, "Template JSON")
    try:
        with open(template_json, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        return metadata
    except json.JSONDecodeError as e:
        raise ValueError(f"Errore nel parsing del file JSON: {template_json}. Errore: {e}")
    except Exception as e:
        raise IOError(f"Errore durante la lettura del template JSON: {e}")

def analizza_csv(file_path: str, separator: str, encoding: str) -> dict:
    """
    Analizza il file CSV usando il separatore rilevato e restituisce un report per ogni colonna
    (tipo di dato e primi 10 valori).
    """
    try:
        df = pd.read_csv(file_path, sep=separator, encoding=encoding)
        report = {}
        for col in df.columns:
            report[col] = {
                "type": str(df[col].dtype),
                "first_10_rows": df[col].head(10).tolist()
            }
        return report
    except Exception as e:
        raise ValueError(f"Errore durante l'analisi del CSV: {e}")

def genera_metadata(file_csv: str, file_specifiche: str, template_json: str, separator: str, encoding: str) -> dict:
    """
    Genera il file JSON dei metadati a partire dal file CSV, dal file SIF (specifiche)
    e dal template JSON, utilizzando il separatore rilevato per suddividere l'header.
    Se file_specifiche è None, genera un metadata senza specifiche SIF.
    """
    logging.info("Avvio generazione metadati...")
    
    # Carica il template JSON
    metadata = carica_template(template_json)
    
    # Leggi il file CSV per ottenere l'header e analizzare le colonne
    logging.info(f"Lettura file CSV: {file_csv} con separatore '{separator}' e codifica {encoding}")
    try:
        df = pd.read_csv(file_csv, sep=separator, encoding=encoding)
        header_csv = df.columns.tolist()
        logging.info(f"Header CSV letto da Pandas: {header_csv}")

        # Analisi preliminare delle colonne (tipo, valori unici, null)
        analysis_report = {}
        null_distribution = pd.DataFrame({
            'Column': df.columns,
            'Null Count': df.isnull().sum(),
            'Null Percentage': (df.isnull().sum() / len(df)) * 100
        })
        null_distribution['Null Percentage'] = null_distribution['Null Percentage'].map('{:.2f}%'.format)
        logging.info("Tabella distribuzione valori NULL:\n" + tabulate(null_distribution, headers='keys', tablefmt='psql', showindex=False))

    except FileNotFoundError:
        logging.error(f"File CSV non trovato: {file_csv}")
        raise
    except pd.errors.EmptyDataError:
        logging.error(f"Il file CSV {file_csv} è vuoto.")
        raise ValueError(f"Il file CSV {file_csv} è vuoto.")
    except Exception as e:
        logging.error(f"Errore durante la lettura o analisi del CSV con Pandas: {e}")
        if isinstance(e, UnicodeDecodeError): # Controlla se è UnicodeDecodeError
            logging.error("Traceback dell'errore di decodifica in Pandas:")
            logging.error(traceback.format_exc()) # Stampa il traceback qui
        # Rilancia sempre come IOError per segnalare problema lettura/analisi
        raise IOError(f"Errore lettura o analisi CSV con Pandas: {e}") 

    # Leggi le specifiche SIF, se disponibili
    specifiche = ""
    header_sif = []
    if file_specifiche:
        # Prova diverse codifiche per il file SIF
        encodings_to_try = [encoding, 'latin-1', 'ISO-8859-1', 'cp1252', 'utf-8']
        sif_read_success = False
        
        for enc in encodings_to_try:
            try:
                specifiche = leggi_specifiche(file_specifiche, enc)
                # Estrai l'header dal SIF
                header_sif = [line.split(' Type:')[0].strip() for line in specifiche.splitlines() if ' Type:' in line]
                logging.info(f"Specifiche SIF lette con codifica {enc}. Header SIF estratto: {header_sif}")
                sif_read_success = True
                break  # Esci dal ciclo se la lettura ha avuto successo
            except Exception as e:
                logging.warning(f"Errore durante la lettura del file SIF con codifica {enc}: {e}")
        
        if not sif_read_success:
            logging.warning(f"Errore durante la lettura o parsing del file SIF {file_specifiche}: Impossibile leggere il file con nessuna delle codifiche provate. Procedo senza specifiche SIF.")
            specifiche = ""
            header_sif = []
            file_specifiche = None  # Assicura che non venga usato dopo
    else:
        logging.info("Nessun file SIF fornito o opzione --no-sif attiva.")

    # Prepara il prompt per Gemini API
    # Combina istruzioni, template, header CSV e SIF (se presente)
    prompt_parts = [
        leggi_istruzioni(INSTRUCTIONS_FILE), # Legge le istruzioni generali
        "--- TEMPLATE JSON ---",
        json.dumps(metadata, indent=2), # Includi la struttura del template
        "--- HEADER FILE CSV ---",
        ",".join(header_csv)
    ]
    if specifiche:
        prompt_parts.extend([
            "--- FILE SPECIFICHE SIF ---",
            specifiche
        ])
    else:
        prompt_parts.append("--- FILE SPECIFICHE SIF NON FORNITO ---")
        
    prompt = "\n".join(prompt_parts)

    # Carica API Key
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("API key Gemini non trovata. Assicurati di averla impostata nel file .env")
    genai.configure(api_key=api_key)

    # Configura e chiama l'API Gemini
    generation_config = {
        "temperature": 0.2,
        "top_p": 1,
        "top_k": 32,
        "max_output_tokens": 4096,
        "response_mime_type": "application/json",
    }
    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        generation_config=generation_config,
    )
    
    logging.info("Chiamata a Gemini API per generare i metadati...")
    try:
        response = model.generate_content(prompt)
        response.resolve() # Assicura che la risposta sia completa
        logging.debug(f"Risposta grezza dalla Gemini API: {response.text}")

        if not response.text or not response.text.strip():
             raise ValueError("La risposta della Gemini API è vuota.")

        # Parsing della risposta JSON
        try:
            # Usa la funzione di pulizia e parsing JSON avanzata
            metadata = clean_and_parse_json(response.text.strip())
            logging.info("Metadati generati correttamente da Gemini API.")
        except json.JSONDecodeError as e:
            logging.error(f"Errore nel parsing JSON della risposta Gemini: {e}\nRisposta ricevuta:\n{response.text}")
            raise ValueError(f"Errore parsing JSON Gemini: {e}")

    except Exception as e:
        logging.error(f"Errore durante la chiamata a Gemini API: {e}")
        # Aggiungere qui un fallback o una gestione specifica se necessario
        # Potrebbe generare un metadata di base solo con l'header?
        raise ConnectionError(f"Errore chiamata Gemini API: {e}")

    # Validazione e completamento metadati (se necessario)
    # Aggiungere qui logica per verificare se i campi essenziali sono presenti
    # Aggiungere il dataset BigQuery se fornito
    dataset_name = os.getenv('DATASET_NAME') # Leggi dalla variabile d'ambiente se impostata
    if dataset_name:
        if 'mastercat' in metadata and isinstance(metadata['mastercat'], dict):
            metadata['mastercat']['dataset_bigquery'] = dataset_name
            logging.info(f"Dataset BigQuery '{dataset_name}' aggiunto ai metadati.")
        else:
             logging.warning("Sezione 'mastercat' non trovata o non è un dizionario nei metadati. Impossibile aggiungere il dataset BigQuery.")

    # Verifica corrispondenza header CSV e metadati (se SIF non usato per generare)
    if 'detailcat' in metadata and isinstance(metadata['detailcat'], list):
        header_metadata = [item.get('nome_campo', '').lower() for item in metadata['detailcat']]
        header_csv_lower = [h.lower() for h in header_csv]
        if header_metadata != header_csv_lower:
            logging.warning("ATTENZIONE: L'header nel CSV e l'header nei metadati generati non corrispondono perfettamente!")
            logging.warning(f"Header CSV    : {header_csv_lower}")
            logging.warning(f"Header Metadati: {header_metadata}")
            # Potrebbe essere utile mostrare le differenze
            diff_csv = set(header_csv_lower) - set(header_metadata)
            diff_meta = set(header_metadata) - set(header_csv_lower)
            if diff_csv:
                logging.warning(f"Campi presenti solo nel CSV: {diff_csv}")
            if diff_meta:
                 logging.warning(f"Campi presenti solo nei Metadati: {diff_meta}")
        else:
            logging.info("Conferma: Header CSV e header metadati corrispondono.")
    else:
        logging.warning("Sezione 'detailcat' non trovata o non valida nei metadati. Impossibile verificare corrispondenza header.")

    # Logica di confronto SIF/CSV (opzionale, potrebbe essere ridondante se Gemini lo fa)
    """
    if header_sif:
        # Confronta header_csv e header_sif
        if [h.lower() for h in header_csv] != [h.lower() for h in header_sif]:
            logging.warning("Disallineamento tra header CSV e header SIF")
            # Dettagli sul disallineamento?
    """
    # Commentato perché Gemini dovrebbe già gestire il confronto se il SIF è fornito nel prompt

    # Confronto opzionale CSV/SIF tramite Gemini API (se SIF è disponibile)
    if file_specifiche and specifiche:
        logging.info("Avvio confronto Header CSV vs SIF tramite Gemini API...")
        comparison_prompt_parts = [
            "Sei un esperto di validazione dati. Confronta l'header del file CSV fornito con le specifiche del file SIF.",
            "Verifica se tutti i campi dell'header CSV sono presenti nel SIF e viceversa, ignorando maiuscole/minuscole.",
            "Rispondi solo con un JSON contenente una chiave 'match' (true/false) e opzionalmente 'discrepancies' (lista di stringhe descrittive).",
            "--- HEADER FILE CSV ---",
            ",".join(header_csv),
            "--- FILE SPECIFICHE SIF ---",
            specifiche
        ]
        comparison_prompt = "\n".join(comparison_prompt_parts)
        
        comparison_config = {
            "temperature": 0.1,
            "top_p": 1,
            "top_k": 1,
            "max_output_tokens": 512,
            "response_mime_type": "application/json",
        }
        comparison_model = genai.GenerativeModel(
            model_name="gemini-1.5-flash", # Usiamo flash anche qui per velocità
            generation_config=comparison_config,
        )
        
        try:
            response = comparison_model.generate_content(comparison_prompt)
            response.resolve()
            logging.debug(f"Risposta grezza dalla Gemini API (confronto): {response.text}")
            if not response.text.strip():
                logging.warning("Gemini API: risposta vuota. Fallback su header CSV.")
                diagnostic_messages.append("Gemini API: risposta vuota, fallback su header CSV.")
            else:
                try:
                    result = json.loads(response.text)
                except json.JSONDecodeError as e:
                    logging.warning(f"Decoding fallito: {e}. Fallback su header CSV.")
                    diagnostic_messages.append(f"Gemini API: decoding fallito, fallback su header CSV. Testo: {response.text}")
                else:
                    if not result.get('match', False):
                        logging.warning("Gemini API ha segnalato discrepanze tra header CSV e SIF.")
                        if 'discrepancies' in result:
                            for discrepancy in result['discrepancies']:
                                logging.warning(f"  - {discrepancy}")
                    else:
                        logging.info("Gemini API ha confermato la corrispondenza tra header CSV e SIF.")
        except Exception as e:
            logging.warning(f"Errore durante la chiamata a Gemini API per confronto CSV/SIF: {e}. Fallback su header CSV.")
            diagnostic_messages.append(f"Errore Gemini API: {e}. Fallback su header CSV.")

    logging.info("Generazione metadati completata.")
    return metadata, null_distribution # Restituisce anche la tabella dei null

def main():
    # Configurazione argparse per gli argomenti da riga di comando
    parser = argparse.ArgumentParser(description='Generatore di metadati per file CSV')
    parser.add_argument('--csv', type=str, help='Percorso del file CSV da analizzare')
    parser.add_argument('--dataset', type=str, help='Nome del dataset BigQuery')
    parser.add_argument('--no-sif', action='store_true', help='Bypassa il controllo del file SIF')
    args = parser.parse_args()
    
    try:
        diagnostic_messages = []
        skip_write = False  # Inizializza la variabile skip_write
        diagnostic_messages.append("=== Resoconto Analisi Business ===")
        diagnostic_messages.append(f"Data e ora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        logging.info("Avvio generazione metadati")
        diagnostic_messages.append("Avvio generazione metadati")

        # Lettura istruzioni
        istruzioni = leggi_istruzioni(INSTRUCTIONS_FILE)
        logging.info("Istruzioni lette correttamente")
        diagnostic_messages.append("Istruzioni lette correttamente.")

        # Ricerca file compatibili
        SUPPORTED_EXTENSIONS = ['.csv', '.xlsx', '.parquet']
        input_files = [f for f in os.listdir(INPUT_DIR) if os.path.splitext(f)[1].lower() in SUPPORTED_EXTENSIONS]
        if not input_files:
            raise ValueError(f"Nessun file compatibile in {INPUT_DIR}.")
        diagnostic_messages.append(f"File compatibili: {', '.join(input_files)}")

        # Filtra file con SIF (a meno che non sia specificato --no-sif)
        if not args.no_sif:
            files_with_sif = []
            for input_file in input_files:
                try:
                    nome_base, _ = estrai_partinome(Path(input_file).name)
                    sif_files = [f for f in os.listdir(SPECIFICATIONS_DIR) if f.startswith(nome_base) and f.endswith(".sif.txt")]
                    if sif_files:
                        files_with_sif.append(input_file)
                except Exception as e:
                    logging.warning(f"Saltato {input_file}: {e}")
            if not files_with_sif:
                raise ValueError("Nessun file con SIF corrispondente trovato.")
            input_files = files_with_sif
            diagnostic_messages.append(f"File con SIF: {', '.join(input_files)}")
        else:
            logging.info("L'opzione --no-sif è attiva: non verrà richiesto un file SIF corrispondente")
            diagnostic_messages.append("L'opzione --no-sif è attiva: non verrà richiesto un file SIF corrispondente")

        # Selezione file
        if args.csv:
            # Usa il file specificato da riga di comando
            csv_path = args.csv
            if os.path.isabs(csv_path):
                input_file = csv_path
            else:
                # Se è un percorso relativo, lo consideriamo relativo alla directory INPUT_DIR
                input_file = os.path.join(INPUT_DIR, csv_path)
            
            # Verifica che il file esista
            if not os.path.exists(input_file):
                raise FileNotFoundError(f"File CSV non trovato: {input_file}")
                
            # Verifica che il file abbia un SIF corrispondente (a meno che non sia stato specificato --no-sif)
            nome_base, _ = estrai_partinome(Path(input_file).name)
            sif_files = [f for f in os.listdir(SPECIFICATIONS_DIR) if f.startswith(nome_base) and f.endswith(".sif.txt")]
            if not sif_files and not args.no_sif:
                raise ValueError(f"Nessun file SIF trovato per {input_file}. Assicurati che esista un file SIF nella directory {SPECIFICATIONS_DIR} con nome {nome_base}.sif.txt")
            elif not sif_files and args.no_sif:
                logging.warning(f"Nessun file SIF trovato per {input_file}, ma il controllo è stato bypassato con --no-sif")
                diagnostic_messages.append(f"ATTENZIONE: Nessun file SIF trovato per {input_file}, ma il controllo è stato bypassato con --no-sif")
            
            # Verifica se esiste già un file di metadati per questo CSV
            metadata_filename = f"{nome_base}.metadata.json"
            metadata_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), metadata_filename)
            if os.path.exists(metadata_path):
                logging.info(f"Trovato file di metadati esistente: {metadata_path}")
                diagnostic_messages.append(f"Trovato file di metadati esistente: {metadata_path}")
                print(f"ATTENZIONE: Esiste già un file di metadati per questo CSV: {metadata_path}")
                overwrite = input("Vuoi sovrascriverlo? (s/n): ").lower()
                if overwrite != 's':
                    print("Operazione annullata dall'utente. Il file di metadati esistente non verrà sovrascritto.")
                    logging.info("Operazione annullata dall'utente. Il file di metadati esistente non verrà sovrascritto.")
                    # Imposta una flag per indicare che non dobbiamo sovrascrivere il file
                    skip_write = True
                else:
                    skip_write = False
                
            logging.info(f"File CSV specificato da riga di comando: {input_file}")
            diagnostic_messages.append(f"File CSV specificato da riga di comando: {input_file}")
        else:
            # Selezione interattiva del file
            print("File disponibili:")
            for i, file_name in enumerate(input_files):
                print(f"{i+1}. {file_name}")
            while True:
                try:
                    choice = int(input("Seleziona il numero del file da analizzare: "))
                    if 1 <= choice <= len(input_files):
                        input_file = os.path.join(INPUT_DIR, input_files[choice-1])
                        break
                    else:
                        print("Scelta non valida. Riprova.")
                except ValueError:
                    print("Input non valido. Inserisci un numero.")
        logging.info(f"File selezionato: {input_file}")
        diagnostic_messages.append(f"File selezionato: {input_file}")

        # Trova il file SIF corrispondente (a meno che non sia stato specificato --no-sif)
        nome_base, _ = estrai_partinome(Path(input_file).name)
        sif_files = [f for f in os.listdir(SPECIFICATIONS_DIR) if f.startswith(nome_base) and f.endswith(".sif.txt")]
        if not sif_files and not args.no_sif:
            raise ValueError(f"Nessun file SIF per {input_file}. Assicurati che esista un file SIF nella directory {SPECIFICATIONS_DIR} con nome {nome_base}.sif.txt")
        elif not sif_files and args.no_sif:
            logging.warning(f"Nessun file SIF trovato per {input_file}, ma il controllo è stato bypassato con --no-sif")
            diagnostic_messages.append(f"ATTENZIONE: Nessun file SIF trovato per {input_file}, ma il controllo è stato bypassato con --no-sif")
        # Gestione del file SIF
        if sif_files:
            if len(sif_files) > 1:
                print(f"ATTENZIONE: Trovati multipli file SIF per {input_file}:")
                for i, sif in enumerate(sif_files):
                    print(f"{i+1}. {sif}")
                while True:
                    try:
                        choice = int(input("Seleziona il numero del file SIF da utilizzare: "))
                        if 1 <= choice <= len(sif_files):
                            sif_file = os.path.join(SPECIFICATIONS_DIR, sif_files[choice-1])
                            break
                        else:
                            print("Scelta non valida. Riprova.")
                    except ValueError:
                        print("Input non valido. Inserisci un numero.")
            else:
                sif_file = os.path.join(SPECIFICATIONS_DIR, sif_files[0])
                
            logging.info(f"File SIF trovato: {sif_file}")
            diagnostic_messages.append(f"File SIF: {sif_file}")
        else:
            # Se non c'è un file SIF e --no-sif è attivo, creiamo un file SIF vuoto temporaneo
            if args.no_sif:
                sif_file = None
                logging.warning("Nessun file SIF disponibile, verrà generato un metadata senza specifiche SIF")
                diagnostic_messages.append("ATTENZIONE: Nessun file SIF disponibile, verrà generato un metadata senza specifiche SIF")
            else:
                # Questo caso non dovrebbe mai verificarsi grazie ai controlli precedenti
                raise ValueError(f"Nessun file SIF trovato per {input_file} e l'opzione --no-sif non è attiva")
        
        # Verifica se esiste già un file di metadati per questo CSV
        metadata_filename = f"{nome_base}.metadata.json"
        metadata_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), metadata_filename)
        if os.path.exists(metadata_path):
            logging.info(f"Trovato file di metadati esistente: {metadata_path}")
            diagnostic_messages.append(f"Trovato file di metadati esistente: {metadata_path}")
            print(f"ATTENZIONE: Esiste già un file di metadati per questo CSV: {metadata_path}")
            overwrite = input("Vuoi sovrascriverlo? (s/n): ").lower()
            if overwrite != 's':
                print("Operazione annullata dall'utente. Il file di metadati esistente non verrà sovrascritto.")
                logging.info("Operazione annullata dall'utente. Il file di metadati esistente non verrà sovrascritto.")
                # Imposta una flag per indicare che non dobbiamo sovrascrivere il file
                skip_write = True
            else:
                skip_write = False

        # Rilevamento del separatore dal solo header
        logging.info("Esecuzione controlli sul file CSV...")
        # Prova diverse codifiche (mettendo prima le più probabili per file non-UTF8)
        encodings = ['latin-1', 'iso-8859-1', 'cp1252', 'utf-8'] 
        detected_encoding = None # Initialize variable to store detected encoding
        for encoding in encodings:
            try:
                with open(input_file, 'r', encoding=encoding) as f:
                    sniffer = csv.Sniffer()
                    # Legge un campione più grande per il sniffer, gestendo la codifica
                    sample = f.read(2048) # Legge 2KB
                    dialect = sniffer.sniff(sample)
                    separator = dialect.delimiter
                    
                    logging.info(f"Separatore rilevato dal campione: '{separator}' con codifica {encoding}")
                    diagnostic_messages.append(f"Separatore rilevato dal campione: '{separator}' con codifica {encoding}")
                    
                    # Torna all'inizio e rileggi l'header
                    f.seek(0)
                    header_line = f.readline().strip()
                    header = [h.strip() for h in header_line.split(separator)]
                    logging.info(f"Header estratto: {', '.join(header)}")
                    diagnostic_messages.append(f"Header estratto: {', '.join(header)}")

                    # Legge le prime 5 righe di dati
                    first_five_rows = []
                    reader = csv.reader(f, delimiter=separator)
                    for i, row in enumerate(reader):
                        if i < 5:
                            # Decodifica esplicita e ricodifica sicura per JSON/logging
                            safe_row = []
                            for item in row:
                                try:
                                    # Prova a decodificare con l'encoding rilevato e ricodificare in UTF-8
                                    safe_item = item # Già stringa decodificata da csv.reader
                                    # Non serve ri-decodificare, basta assicurarsi che json.dumps gestisca l'encoding
                                except Exception as decode_err:
                                    logging.warning(f"Errore decodifica item '{item[:50]}...' in riga {i+1}: {decode_err}, uso repr()")
                                    safe_item = repr(item) # Usa repr come fallback
                                safe_row.append(safe_item)
                            first_five_rows.append(safe_row)
                        else:
                            break
                            
                    # Se arriviamo qui, la codifica funziona per header e prime righe
                    detected_encoding = encoding
                    break 
            except UnicodeDecodeError:
                logging.warning(f"Impossibile decodificare il file con codifica {encoding}")
                continue
        else:
            # Se arriviamo qui, nessuna codifica ha funzionato
            raise ValueError("Impossibile leggere il file CSV con le codifiche supportate")

        # Logga le prime 5 righe in modo sicuro
        try:
            logging.info("Prime 5 righe del CSV: " + json.dumps(first_five_rows, ensure_ascii=False))
            diagnostic_messages.append("Prime 5 righe del CSV: " + json.dumps(first_five_rows, ensure_ascii=False))
        except Exception as json_err:
            logging.error(f"Errore durante il dump JSON delle prime 5 righe: {json_err}")
            # Fallback: logga le righe come stringhe semplici
            logging.info("Prime 5 righe del CSV (raw): " + str(first_five_rows))
            diagnostic_messages.append("Prime 5 righe del CSV (raw): " + str(first_five_rows))

        # Estrazione colonne dal file SIF (se disponibile)
        if sif_file is not None:
            try:
                with open(sif_file, 'r', encoding=detected_encoding) as f_sif:  # Usa detected_encoding invece di utf-8
                    sif_lines = [line.strip() for line in f_sif if line.strip()]
                    header_sif = [line.split()[0].strip().lower() for line in sif_lines]
                logging.info(f"SIF da verificare: {header_sif}")
                diagnostic_messages.append(f"SIF da verificare: {header_sif}")

                # Lettura contenuto SIF
                specifiche = leggi_specifiche(sif_file, detected_encoding)  # Passa detected_encoding
                logging.info("Contenuto file SIF letto correttamente.")
                diagnostic_messages.append("Contenuto file SIF letto correttamente.")
            except Exception as e:
                logging.error(f"Errore durante la lettura del file SIF con codifica {detected_encoding}: {e}")
                logging.warning("Tentativo di lettura del SIF con utf-8 come fallback...")
                try:
                    with open(sif_file, 'r', encoding='utf-8') as f_sif:
                        sif_lines = [line.strip() for line in f_sif if line.strip()]
                        header_sif = [line.split()[0].strip().lower() for line in sif_lines]
                    logging.info(f"SIF da verificare (fallback utf-8): {header_sif}")
                    diagnostic_messages.append(f"SIF da verificare (fallback utf-8): {header_sif}")

                    # Lettura contenuto SIF
                    specifiche = leggi_specifiche(sif_file, 'utf-8')  # Fallback a utf-8
                    logging.info("Contenuto file SIF letto correttamente con utf-8.")
                    diagnostic_messages.append("Contenuto file SIF letto correttamente con utf-8.")
                except Exception as e2:
                    logging.error(f"Errore anche con fallback utf-8: {e2}")
                    logging.warning("Impossibile leggere il file SIF. Procedo senza SIF.")
                    header_sif = []
                    specifiche = ""
                    sif_file = None  # Imposta a None per indicare che non è disponibile
        else:
            # Se non c'è un file SIF, creiamo delle liste vuote
            header_sif = []
            specifiche = ""
            logging.info("Nessun file SIF disponibile, verranno utilizzati valori di default")
            diagnostic_messages.append("Nessun file SIF disponibile, verranno utilizzati valori di default")

        # Confronta il separatore rilevato con quello previsto dal template
        # Il template JSON è sempre in UTF-8 perché è un file creato manualmente
        with open(TEMPLATE_FILE, 'r', encoding='utf-8') as f:
            template_data = json.load(f)
        template_separator = template_data.get('mastercat', {}).get('separatore', ';')
        if separator != template_separator:
            logging.warning(f"Mismatch separatore: rilevato '{separator}', previsto '{template_separator}'.")
            diagnostic_messages.append(f"Mismatch separatore: rilevato '{separator}', previsto '{template_separator}'. Decisione: usare '{separator}'.")
        else:
            logging.info(f"Separatore corretto: '{separator}'.")
            diagnostic_messages.append(f"Separatore corretto: '{separator}'.")

        # Lettura del CSV in un unico DataFrame (caricato una sola volta)
        logging.info("Lettura del file CSV in un unico DataFrame per analisi multiple...")
        # Prova diverse codifiche
        encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
        for encoding in encodings:
            try:
                df = pd.read_csv(input_file, sep=separator, encoding=encoding)
                logging.info(f"File CSV letto correttamente con codifica {encoding}.")
                diagnostic_messages.append(f"File CSV letto in DataFrame correttamente con codifica {encoding}.")
                break
            except UnicodeDecodeError:
                logging.warning(f"Impossibile decodificare il file con codifica {encoding}")
                continue
        else:
            # Se arriviamo qui, nessuna codifica ha funzionato
            raise ValueError("Impossibile leggere il file CSV con le codifiche supportate")

        # Report per ogni colonna (primi 10 valori e tipo)
        report_csv = {}
        for col in df.columns:
            report_csv[col] = {
                "type": str(df[col].dtype),
                "first_10_rows": df[col].head(10).tolist()
            }
        report_csv_str = json.dumps(report_csv, indent=2)
        logging.info("Report analisi per colonne generato:")
        logging.info(report_csv_str)
        diagnostic_messages.append("Report per colonne:")
        diagnostic_messages.append(report_csv_str)

        # Report distribuzione dei valori nulli
        summary_data = []
        for col in df.columns:
            total_count = len(df[col])
            null_count = df[col].isna().sum()
            non_null_count = df[col].count()
            null_percentage = (null_count / total_count * 100) if total_count > 0 else 0
            non_null_percentage = (non_null_count / total_count * 100) if total_count > 0 else 0
            summary_data.append({
                "Colonna": col,
                "Valori Nulli (NaN)": f"{null_count} ({null_percentage:.2f}%)",
                "Valori Pieni": f"{non_null_count} ({non_null_percentage:.2f}%)"
            })
        nulls_report = tabulate([list(d.values()) for d in summary_data], headers=["Colonna", "Valori Nulli (NaN)", "Valori Pieni"], tablefmt="grid")
        logging.info("Report distribuzione valori nulli generato:")
        logging.info(nulls_report)
        diagnostic_messages.append("Report distribuzione valori nulli:")
        diagnostic_messages.append(nulls_report)

        # Richiesta nome dataset BigQuery
        if args.dataset:
            # Usa il dataset specificato da riga di comando
            dataset_bigquery = args.dataset
            logging.info(f"Dataset BigQuery specificato da riga di comando: {dataset_bigquery}")
            diagnostic_messages.append(f"Dataset BigQuery specificato da riga di comando: {dataset_bigquery}")
        else:
            # Richiesta interattiva del dataset
            logging.info("Richiedo il nome del dataset BigQuery...")
            dataset_bigquery = input("Inserisci il nome del dataset BigQuery: ")
            diagnostic_messages.append(f"Dataset BigQuery inserito: {dataset_bigquery}")

        # Genera il file JSON dei metadati
        metadata_json, null_distribution = genera_metadata(input_file, sif_file, TEMPLATE_FILE, separator, detected_encoding)
        metadata_json['mastercat']['dataset_bigquery'] = dataset_bigquery
        if separator != template_separator:
            metadata_json['mastercat']['separatore'] = separator
            diagnostic_messages.append(f"Nel metadata: separatore aggiornato a '{separator}'.")
            logging.info(f"Nel metadata, separatore aggiornato a '{separator}'.")
        else:
            diagnostic_messages.append(f"Nel metadata: separatore mantenuto come '{separator}'.")
        logging.info("Generazione file JSON dei metadati completata.")

        # Definizione del percorso di output per i metadati
        
        # Scrittura del file JSON dei metadati solo se non è stato deciso di saltare la scrittura
        output_file = os.path.join(METADATA_DIR, f"{metadata_json['entity_logica']}.metadata.json")
        if not skip_write:
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(metadata_json, f, indent=2)
                logging.info(f"File JSON dei metadati generato e salvato in: {output_file}")
                diagnostic_messages.append(f"File JSON dei metadati generato in: {output_file}")
            except Exception as e:
                logging.error(f"Errore durante la scrittura del file JSON: {e}")
                diagnostic_messages.append(f"Errore nella scrittura del file JSON: {e}")
                raise
        else:
            logging.info(f"Analisi completata senza sovrascrivere il file esistente: {output_file}")
            diagnostic_messages.append(f"Analisi completata senza sovrascrivere il file esistente: {output_file}")

        # Salvataggio del resoconto diagnostico in un file di report per analisi di business
        report_filename = os.path.join(LOGS_DIR, f"business_analysis_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        try:
            with open(report_filename, 'w', encoding='utf-8') as report_file:
                report_file.write("\n".join(diagnostic_messages))
            logging.info(f"Report diagnostico salvato in: {report_filename}")
        except Exception as e:
            logging.error(f"Errore nella scrittura del report diagnostico: {e}")

        # Generazione del file SQL per verificare i campi NULL in BigQuery
        statistics_dir = os.path.join(METADATA_DIR, 'STATISTICS')
        if 'dataset_bigquery' in metadata_json['mastercat']:
            try:
                # Estrai i dati sui NULL dal CSV per il confronto
                csv_nulls_data = {}
                csv_nulls_data['total_rows'] = len(df)
                for col in df.columns:
                    null_count = df[col].isna().sum()
                    null_percentage = round(null_count / len(df) * 100, 2) if len(df) > 0 else 0
                    csv_nulls_data[col] = {
                        'null_count': str(null_count),
                        'null_percentage': str(null_percentage)
                    }
                
                # Genera il file SQL per il controllo dei NULL
                generate_bigquery_null_check_sql(metadata_json, statistics_dir)
                
                # Genera il file SQL per il confronto tra CSV e BigQuery
                generate_comparison_query(metadata_json, csv_nulls_data, statistics_dir)
                
                logging.info(f"File SQL per il controllo dei NULL generati in: {statistics_dir}")
                diagnostic_messages.append(f"File SQL per il controllo dei NULL generati in: {statistics_dir}")
            except Exception as e:
                logging.error(f"Errore durante la generazione dei file SQL: {e}")
                diagnostic_messages.append(f"Errore durante la generazione dei file SQL: {e}")

        # Stampa a video del report diagnostico
        print("\n=== Resoconto Diagnostico Business Analysis ===")
        print("\n".join(diagnostic_messages))
        print("\nTabella distribuzione valori nulli:")
        print(nulls_report)

    except Exception as e:
        logging.error(f"Errore durante l'esecuzione: {e}")
        raise

if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        logging.error(f"Errore di configurazione o file mancante: {e}")
    except FileNotFoundError as e:
        logging.error(f"Errore: File non trovato - {e}")
    except UnicodeDecodeError as e:
        logging.error(f"Errore di decodifica diretta: {e}")
        logging.error(traceback.format_exc())
    except Exception as e:
        logging.error(f"Errore generico durante l'esecuzione: {e}")
        if isinstance(e, UnicodeDecodeError):
            logging.error("L'errore generico è un UnicodeDecodeError:")
            logging.error(traceback.format_exc())
        else:
            logging.exception("Dettagli dell'errore generico:")