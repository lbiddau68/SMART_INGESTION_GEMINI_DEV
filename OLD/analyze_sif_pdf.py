import os
import fitz  # PyMuPDF
import json
import logging
from dotenv import load_dotenv
from ai_providers.gemini_provider import GeminiProvider

# Configura il logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def extract_text_from_pdf(pdf_path: str) -> str:
    """Estrae il testo da un file PDF."""
    if not os.path.exists(pdf_path):
        logging.error(f"File PDF non trovato: {pdf_path}")
        raise FileNotFoundError(f"File PDF non trovato: {pdf_path}")
    
    logging.info(f"Estrazione del testo da {pdf_path}...")
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    logging.info(f"Estrazione del testo completata. Caratteri totali: {len(text)}")
    return text

def analyze_specification_with_gemini(text_content: str, api_key: str) -> dict:
    """Analizza il testo della specifica usando Gemini e restituisce un JSON."""
    logging.info("Inizializzazione del provider Gemini...")
    # Utilizziamo un modello più avanzato per l'analisi di documenti, se disponibile
    # Assicurati che 'gemini-1.5-flash' sia nel tuo gemini_models.json o usa un modello valido
    try:
        gemini_provider = GeminiProvider(api_key=api_key, model="gemini-1.5-flash")
    except ValueError:
        logging.warning("Modello 'gemini-1.5-flash' non trovato, fallback a 'gemini-1.0-pro'")
        gemini_provider = GeminiProvider(api_key=api_key, model="gemini-1.0-pro")

    prompt = f"""
    Sei un analista di dati esperto. Il tuo compito è analizzare il testo seguente, estratto da una Specifica di Interfaccia Funzionale (SIF), e identificare la struttura del tracciato record. 
    Estrai l'elenco dei campi, includendo per ciascuno:
    - NOME_CAMPO: Il nome del campo.
    - TIPO: Il tipo di dato (es. AN, N, D -> alfanumerico, numerico, data).
    - LUNGHEZZA: La lunghezza del campo.
    - DESCRIZIONE: La descrizione del campo.

    Restituisci il risultato esclusivamente in formato JSON. Il JSON deve contenere una singola chiave 'fields' che è una lista di oggetti, dove ogni oggetto rappresenta un campo.
    Esempio di formato di output:
    {{ 
        "fields": [
            {{ 
                "NOME_CAMPO": "ID_SCALA", 
                "TIPO": "AN", 
                "LUNGHEZZA": 30, 
                "DESCRIZIONE": "Identificativo univoco della scala."
            }}
        ]
    }}

    Ecco il testo da analizzare:
    ---
    {text_content}
    ---
    """

    logging.info("Invio della richiesta di analisi a Gemini...")
    # La funzione generate_analysis del provider si aspetta un prompt diverso, 
    # la modifichiamo per accettare un prompt diretto o creiamo un metodo apposito.
    # Per ora, sovrascriviamo il comportamento per semplicità.

    # Temporaneamente, usiamo il modello direttamente per un prompt più flessibile
    response = gemini_provider.model.generate_content(prompt)

    try:
        # Estrai il JSON dalla risposta
        json_response_text = response.text.strip()
        if json_response_text.startswith('```json'):
            json_response_text = json_response_text[7:]
        if json_response_text.endswith('```'):
            json_response_text = json_response_text[:-3]
        
        logging.info("Analisi ricevuta da Gemini.")
        return json.loads(json_response_text)
    except (json.JSONDecodeError, AttributeError) as e:
        logging.error(f"Errore nella decodifica della risposta JSON da Gemini: {e}")
        logging.error(f"Risposta ricevuta: {response.text}")
        return None

def main():
    """Funzione principale dello script."""
    load_dotenv() # Carica le variabili dal file .env

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        logging.error("La variabile d'ambiente GEMINI_API_KEY non è stata impostata.")
        return

    pdf_filename = "OF_DB_Copertura_AB v2.4.pdf"
    pdf_path = os.path.join("field_specifications", pdf_filename)

    # Crea il nome del file di output basandosi sul nome del PDF
    output_filename = os.path.splitext(pdf_filename)[0] + ".json"
    output_json_path = os.path.join("field_specifications", output_filename)

    try:
        # 1. Estrai testo dal PDF
        sif_text = extract_text_from_pdf(pdf_path)

        # 2. Analizza con Gemini
        specification_json = analyze_specification_with_gemini(sif_text, gemini_api_key)

        # 3. Salva il risultato
        if specification_json:
            with open(output_json_path, 'w', encoding='utf-8') as f:
                json.dump(specification_json, f, indent=4, ensure_ascii=False)
            logging.info(f"Specifiche salvate con successo in: {output_json_path}")
        else:
            logging.error("Analisi fallita. Nessun file di output generato.")

    except FileNotFoundError as e:
        logging.error(e)
    except Exception as e:
        logging.error(f"Si è verificato un errore imprevisto: {e}")

if __name__ == "__main__":
    main()
