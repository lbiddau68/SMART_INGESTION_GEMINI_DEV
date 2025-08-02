import os
import json
import logging
import pdfplumber
import docx
from PIL import Image
from pdf2image import convert_from_path, exceptions

from config import settings
from ai_providers.gemini_provider import GeminiProvider
from dotenv import load_dotenv

# Carica le variabili d'ambiente (per GEMINI_API_KEY)
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SifManager:
    """Gestisce il caricamento e la conversione delle Specifiche di Interfaccia Funzionale (SIF)."""

    def __init__(self, gemini_api_key: str = None):
        """Inizializza il manager.

        Args:
            gemini_api_key (str, optional): La chiave API per Gemini. 
                                            Se non fornita, viene letta da .env.
        """
        api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("La chiave API di Gemini non è stata fornita né trovata nel file .env")
        
        # Provider per analisi testuale (veloce ed economico)
        self.gemini_text_provider = GeminiProvider(api_key=api_key, model="gemini-1.5-flash-latest")
        # Provider per analisi multimodale (più potente, per immagini)
        self.gemini_vision_provider = GeminiProvider(api_key=api_key, model="gemini-1.5-pro-latest")

    def get_sif_as_json(self, sif_filename: str) -> dict:
        """Carica una specifica SIF, la converte in JSON se necessario,
        e la restituisce come dizionario Python.

        Args:
            sif_filename (str): Il nome o il percorso completo del file SIF.

        Returns:
            dict: La specifica SIF in formato dizionario.
        """
        sif_full_path = None
        
        # Determina il percorso completo del file
        if os.path.isabs(sif_filename):
            sif_full_path = sif_filename
        else:
            _, extension = os.path.splitext(sif_filename)
            extension = extension.lower()

            if extension == '.json':
                # Per i file JSON, cerca prima nella directory dei metadati SIF
                path_in_metadata = os.path.join(settings.SIF_METADATA_DIR, sif_filename)
                if os.path.exists(path_in_metadata):
                    sif_full_path = path_in_metadata
                else:
                    # Altrimenti, prova nella directory SIF principale come fallback
                    sif_full_path = os.path.join(settings.SIF_DIR, sif_filename)
            else:
                # Per tutti gli altri tipi di file, usa la directory SIF principale
                sif_full_path = os.path.join(settings.SIF_DIR, sif_filename)

        # Controlla l'esistenza del file prima di procedere
        if not os.path.exists(sif_full_path):
            logger.error(f"File SIF non trovato al percorso: {sif_full_path}")
            raise FileNotFoundError(f"File SIF non trovato: {sif_full_path}")

        # Gestisce il file in base all'estensione
        _, extension = os.path.splitext(sif_full_path)
        extension = extension.lower()

        if extension == '.pdf':
            logger.info(f"Rilevato file PDF, avvio analisi con Gemini...")
            return self._handle_pdf_sif(sif_full_path)
        elif extension == '.json':
            logger.info(f"Rilevato file JSON, caricamento diretto...")
            return self._handle_json_sif(sif_full_path)
        elif extension == '.docx':
            logger.info(f"Rilevato file DOCX, avvio analisi con Gemini...")
            return self._handle_docx_sif(sif_full_path)
        elif extension == '.txt':
            logger.info(f"Rilevato file TXT, avvio parsing...")
            return self._handle_txt_sif(sif_full_path)
        else:
            logger.error(f"Formato file SIF non supportato: {extension}")
            raise ValueError(f"Formato SIF non supportato: {extension}")

    def _handle_json_sif(self, file_path: str) -> dict:
        """Carica una specifica da un file JSON."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"Errore nel decodificare il file JSON SIF: {e}")
            raise
        except Exception as e:
            logger.error(f"Errore imprevisto durante la lettura del file JSON SIF: {e}")
            raise

    def _handle_txt_sif(self, file_path: str) -> dict:
        """Esegue il parsing di un file SIF in formato testo (.sif.txt)."""
        # Questa è una versione semplificata del parsing. 
        # Potrebbe essere migliorata per maggiore robustezza.
        sif_data = {}
        try:
            with open(file_path, 'r', encoding='utf-8') as siffile:
                for line in siffile:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    
                    # Logica di parsing basata sul formato legacy
                    parts = line.split('.')
                    if len(parts) > 1:
                        field_name = parts[0].strip()
                        spec_text = line[line.find('.')+1:].strip()
                        
                        field_type = "STRING"
                        if "number" in spec_text.lower():
                            field_type = "NUMBER"
                        
                        desc_parts = spec_text.split("Descrizione funzionale:")
                        description = desc_parts[1].strip() if len(desc_parts) > 1 else ""

                        sif_data[field_name] = {
                            "type": field_type,
                            "description": description
                        }
            # Per compatibilità, incapsuliamo in un oggetto 'fields'
            # simile a quello generato da Gemini.
            return {"fields": sif_data}
        except Exception as e:
            logger.error(f"Errore durante il parsing del file TXT SIF: {e}")
            raise

    def _handle_docx_sif(self, file_path: str) -> dict:
        """Estrae le specifiche da un DOCX usando Gemini e salva il risultato."""
        MIN_TEXT_LENGTH = 100  # Lunghezza minima del testo per evitare analisi di file vuoti

        base_name = os.path.basename(file_path)
        output_dir = settings.SIF_METADATA_DIR
        os.makedirs(output_dir, exist_ok=True)

        json_file_name = os.path.splitext(base_name)[0] + '.json'
        json_output_path = os.path.join(output_dir, json_file_name)

        # Se il JSON esiste già, chiedi all'utente se vuole rigenerarlo
        if os.path.exists(json_output_path):
            print(f"\n⚠️  ATTENZIONE: File JSON già esistente per '{base_name}'")
            print(f"📁 Percorso: {json_output_path}")
            print(f"🤖 Il file è stato generato precedentemente da Gemini.")
            
            choice = input("\nVuoi rigenerare l'analisi con Gemini? (s/N): ").strip().lower()
            
            if choice != 's':
                print(f"✅ Utilizzo del file JSON esistente.")
                logger.info(f"Utente ha scelto di utilizzare il file JSON esistente per {base_name}")
                return self._handle_json_sif(json_output_path)
            else:
                print(f"🔄 Rigenerazione dell'analisi SIF con Gemini...")
                logger.info(f"Utente ha richiesto la rigenerazione dell'analisi per {base_name}")
                # Continua con l'analisi Gemini (il file verrà sovrascritto)

        logger.info(f"Estrazione del testo dal DOCX: {file_path}")
        try:
            document = docx.Document(file_path)
            doc_text = "\n".join([p.text for p in document.paragraphs])
            
            # Estrai testo dalle tabelle
            for table in document.tables:
                for row in table.rows:
                    doc_text += " | ".join(cell.text for cell in row.cells) + "\n"

        except Exception as e:
            logger.error(f"Errore durante l'estrazione del testo dal DOCX: {e}")
            raise

        try:
            system_prompt_sif = """Sei un esperto nell'analisi di documenti di Specifica di Interfaccia Funzionale (SIF). Il tuo compito è estrarre in modo accurato e completo tutti i campi descritti nel documento fornito, restituendo un oggetto JSON con una chiave 'fields' contenente una lista di oggetti. Ogni oggetto deve rappresentare un campo con le seguenti chiavi: 'NOME_CAMPO', 'TIPO', 'LUNGHEZZA', 'DESCRIZIONE'."""
            prompt_instructions = """Analizza il seguente documento SIF e estrai i campi come richiesto. Restituisci solo il JSON."""

            # A differenza del PDF, per il DOCX non implementiamo l'analisi multimodale
            if len(doc_text.strip()) < MIN_TEXT_LENGTH:
                logger.warning(f"Testo estratto dal DOCX insufficiente ({len(doc_text.strip())} caratteri). L'analisi potrebbe non essere accurata.")

            logger.info("Invio della richiesta a Gemini per l'analisi testuale della SIF...")
            prompt = f"{prompt_instructions}\n\nTesto da analizzare:\n---\n{doc_text}\n---"
            analysis_result = self.gemini_text_provider.generate_analysis(prompt, system_prompt=system_prompt_sif)

            if not analysis_result or 'fields' not in analysis_result:
                raise ValueError("L'analisi di Gemini non ha prodotto un risultato valido o il formato non è corretto.")

            # Standardizza i nomi dei campi prima di salvare e restituire
            analysis_result = self._standardize_analysis_result(analysis_result)

            with open(json_output_path, 'w', encoding='utf-8') as f:
                json.dump(analysis_result, f, indent=4)
            logger.info(f"Analisi SIF salvata in: {json_output_path}")

            return analysis_result
        except Exception as e:
            logger.error(f"Errore durante l'analisi della SIF con Gemini: {e}")
            raise

    def _standardize_field_name(self, field_name: str) -> str:
        """Converte un nome di campo in formato standard: minuscolo, underscore, e max 32 caratteri."""
        if not isinstance(field_name, str):
            return ""
        
        # 1. Standardizzazione base (minuscolo, underscore)
        standardized_name = field_name.lower().replace(' ', '_').replace('-', '_').replace('\xa0', '_')

        # 2. Vincolo di lunghezza (max 32 caratteri)
        if len(standardized_name) > 32:
            truncated_name = standardized_name[:32]
            # Cerca l'ultimo underscore per non tagliare una parola a metà
            last_underscore = truncated_name.rfind('_')
            if last_underscore > 0:
                # Tronca all'ultima parola completa
                final_name = truncated_name[:last_underscore]
            else:
                # Se non ci sono underscore, tronca forzatamente
                final_name = truncated_name
            
            logger.warning(f"Il nome del campo '{standardized_name}' supera i 32 caratteri. Troncato a '{final_name}'.")
            return final_name
        
        return standardized_name

    def _standardize_analysis_result(self, analysis_result: dict) -> dict:
        """Standardizza i nomi dei campi in un risultato di analisi SIF."""
        if not analysis_result or 'fields' not in analysis_result or not isinstance(analysis_result['fields'], list):
            logger.warning("Risultato dell'analisi non valido o senza 'fields'. Standardizzazione saltata.")
            return analysis_result

        standardized_fields = []
        for field in analysis_result['fields']:
            if 'NOME_CAMPO' in field:
                original_name = field['NOME_CAMPO']
                standardized_name = self._standardize_field_name(original_name)
                if original_name != standardized_name:
                    logger.info(f"Standardizzazione campo SIF: '{original_name}' -> '{standardized_name}'")
                field['NOME_CAMPO'] = standardized_name
            standardized_fields.append(field)
        
        analysis_result['fields'] = standardized_fields
        return analysis_result

    def _handle_pdf_sif(self, file_path: str) -> dict:
        """Estrae le specifiche da un PDF usando Gemini e salva il risultato."""
        # Questa funzione riutilizza la logica di 'analyze_sif_pdf.py'
        # Soglia minima di caratteri per considerare il testo estratto valido
        MIN_TEXT_LENGTH = 250

        # I file JSON generati dall'AI vengono salvati in una sottocartella dedicata
        output_dir = os.path.join(settings.FIELD_SPECIFICATIONS_DIR, 'SIF_METADATA')
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
            
        base_name = os.path.basename(file_path)
        json_file_name = os.path.splitext(base_name)[0] + '.json'
        json_output_path = os.path.join(output_dir, json_file_name)

        # Se il JSON esiste già, chiedi all'utente se vuole rigenerarlo
        if os.path.exists(json_output_path):
            print(f"\n⚠️  ATTENZIONE: File JSON già esistente per '{base_name}'")
            print(f"📁 Percorso: {json_output_path}")
            print(f"🤖 Il file è stato generato precedentemente da Gemini.")
            
            choice = input("\nVuoi rigenerare l'analisi con Gemini? (s/N): ").strip().lower()
            
            if choice != 's':
                print(f"✅ Utilizzo del file JSON esistente.")
                logger.info(f"Utente ha scelto di utilizzare il file JSON esistente per {base_name}")
                return self._handle_json_sif(json_output_path)
            else:
                print(f"🔄 Rigenerazione dell'analisi SIF con Gemini...")
                logger.info(f"Utente ha richiesto la rigenerazione dell'analisi per {base_name}")
                # Continua con l'analisi Gemini (il file verrà sovrascritto)

        logger.info(f"Estrazione del testo dal PDF: {file_path}")
        pdf_text = ""
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    pdf_text += page.extract_text() or ""
                    # Estrae anche le tabelle, che sono cruciali per le SIF
                    tables = page.extract_tables()
                    for table in tables:
                        for row in table:
                            pdf_text += " | ".join(filter(None, row)) + "\n"
        except Exception as e:
            logger.error(f"Errore durante l'estrazione del testo dal PDF con pdfplumber: {e}")
            raise

        try:
            system_prompt_sif = """Sei un esperto nell'analisi di documenti di Specifica di Interfaccia Funzionale (SIF). Il tuo compito è estrarre in modo accurato e completo tutti i campi descritti nel documento fornito, restituendo un oggetto JSON con una chiave 'fields' contenente una lista di oggetti. Ogni oggetto deve rappresentare un campo con le seguenti chiavi: 'NOME_CAMPO', 'TIPO', 'LUNGHEZZA', 'DESCRIZIONE'."""
            prompt_instructions = """Analizza il seguente documento SIF e estrai i campi come richiesto. Restituisci solo il JSON."""

            analysis_result = None

            # Se il testo estratto è troppo corto, prova l'analisi multimodale
            if len(pdf_text.strip()) < MIN_TEXT_LENGTH:
                logger.warning(f"Testo estratto insufficiente ({len(pdf_text.strip())} caratteri). Tentativo di analisi multimodale del PDF come immagine.")
                try:
                    images = convert_from_path(file_path)
                    prompt_parts = [prompt_instructions] + images
                    
                    logger.info(f"Invio di {len(images)} pagine come immagini a Gemini 1.5 Pro per l'analisi...")
                    analysis_result = self.gemini_vision_provider.generate_multimodal_analysis(prompt_parts, system_prompt=system_prompt_sif)

                except exceptions.PDFInfoNotInstalledError:
                    logger.error("Errore: 'poppler' non è installato o non è nel PATH. L'analisi multimodale non può continuare.")
                    logger.error("Installare poppler (es. 'brew install poppler' su macOS o 'sudo apt-get install poppler-utils' su Debian/Ubuntu) e riprovare.")
                    raise
                except Exception as e:
                    logger.error(f"Errore durante la conversione del PDF in immagine: {e}")
                    raise
            else:
                # Se il testo è sufficiente, procedi con l'analisi testuale standard
                logger.info("Testo sufficiente estratto. Invio della richiesta a Gemini per l'analisi testuale della SIF...")
                prompt = f"{prompt_instructions}\n\nTesto da analizzare:\n---\n{pdf_text}\n---"
                analysis_result = self.gemini_text_provider.generate_analysis(prompt, system_prompt=system_prompt_sif)

            # Verifica finale del risultato
            if not analysis_result or 'fields' not in analysis_result:
                raise ValueError("L'analisi di Gemini non ha prodotto un risultato valido o il formato non è corretto.")

            # Standardizza i nomi dei campi prima di salvare e restituire
            analysis_result = self._standardize_analysis_result(analysis_result)

            # Salviamo il risultato per usi futuri
            with open(json_output_path, 'w', encoding='utf-8') as f:
                json.dump(analysis_result, f, indent=4)
            logger.info(f"Analisi SIF salvata in: {json_output_path}")

            return analysis_result
        except Exception as e:
            logger.error(f"Errore durante l'analisi della SIF con Gemini: {e}")
            raise
