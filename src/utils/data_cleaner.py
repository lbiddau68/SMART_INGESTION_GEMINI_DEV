import csv
import logging
import os
import chardet

from config import settings

logger = logging.getLogger(__name__)

class DataCleaner:
    """Gestisce la pulizia e la standardizzazione dei file di dati."""

    def __init__(self, input_filename: str):
        """Inizializza il DataCleaner.

        Args:
            input_filename (str): Il nome o il percorso completo del file di dati da pulire.
        """
        if not os.path.isabs(input_filename):
            full_input_path = os.path.join(settings.FILES_DATA, input_filename)
        else:
            full_input_path = input_filename

        if not os.path.exists(full_input_path):
            raise FileNotFoundError(f"Il file di input non esiste: {full_input_path}")
        
        self.input_path = full_input_path
        self.original_path = full_input_path # Manteniamo traccia del file originale

    def check_and_convert_encoding(self, target_encoding='utf-8') -> str:
        """Verifica e converte la codifica del file a quella di destinazione (default: UTF-8)."""
        with open(self.input_path, 'rb') as f:
            raw_data = f.read(100000) # Legge i primi 100KB per un rilevamento più affidabile
            result = chardet.detect(raw_data)
            detected_encoding = result['encoding']
            confidence = result['confidence']

        logger.info(f"Rilevata codifica: {detected_encoding} con confidenza: {confidence:.2f}")

        # Se la codifica è None, o è già quella target (o un suo subset sicuro come ascii), non fare nulla.
        if detected_encoding is None or detected_encoding.lower() in [target_encoding.lower(), 'ascii']:
            logger.info(f"La codifica del file è già compatibile con {target_encoding}. Nessuna conversione necessaria.")
            return self.input_path

        logger.warning(f"La codifica del file '{detected_encoding}' non è {target_encoding}. Avvio conversione...")
        
        base_name = os.path.basename(self.input_path)
        name, ext = os.path.splitext(base_name)
        converted_filename = f"{name}_utf8_converted{ext}"
        output_path = os.path.join(os.path.dirname(self.input_path), converted_filename)

        try:
            with open(self.input_path, 'r', encoding=detected_encoding, errors='ignore') as infile, open(output_path, 'w', encoding=target_encoding) as outfile:
                outfile.write(infile.read())
            
            logger.info(f"File convertito con successo in {target_encoding} e salvato in: {output_path}")
            # Aggiorna il percorso di input per i passaggi successivi
            self.input_path = output_path
            return output_path
        except Exception as e:
            logger.error(f"Errore durante la conversione della codifica: {e}")
            raise

    def _detect_delimiter(self) -> str:
        """Rileva il delimitatore del file CSV utilizzando csv.Sniffer."""
        # Usa self.input_path che potrebbe essere stato aggiornato dalla conversione di codifica
        with open(self.input_path, 'r', newline='', encoding='utf-8') as f:
            try:
                sample = f.read(4096)
                sniffer = csv.Sniffer()
                dialect = sniffer.sniff(sample)
                logger.info(f"Rilevato delimitatore: '{dialect.delimiter}'")
                return dialect.delimiter
            except (csv.Error, UnicodeDecodeError) as e:
                logger.warning(f"csv.Sniffer non è riuscito a rilevare il delimitatore: {e}. Probing con delimitatori comuni.")
                f.seek(0)
                first_line = f.readline()
                for delimiter in [';', '|', ',', '\t']:
                    if delimiter in first_line:
                        logger.info(f"Trovato delimitatore di fallback: '{delimiter}'")
                        return delimiter
                logger.error("Impossibile determinare il delimitatore del file.")
                raise ValueError("Delimitatore non rilevabile.")

    def clean_delimiter(self) -> str:
        """Converte il file CSV per utilizzare il punto e virgola come delimitatore."""
        original_delimiter = self._detect_delimiter()

        if original_delimiter == ';':
            logger.info("Il delimitatore è già corretto (';'). Nessuna conversione necessaria.")
            return self.input_path

        logger.info(f"Conversione del file da delimitatore '{original_delimiter}' a ';'.")
        base_name = os.path.basename(self.input_path)
        name, ext = os.path.splitext(base_name)
        cleaned_filename = f"{name}_cleaned{ext}"
        output_path = os.path.join(os.path.dirname(self.input_path), cleaned_filename)

        try:
            with open(self.input_path, 'r', newline='', encoding='utf-8') as infile:
                reader = csv.reader(infile, delimiter=original_delimiter)
                rows = list(reader)
            
            with open(output_path, 'w', newline='', encoding='utf-8') as outfile:
                writer = csv.writer(outfile, delimiter=';', quotechar='"', quoting=csv.QUOTE_MINIMAL)
                writer.writerows(rows)
            
            logger.info(f"Conversione del delimitatore completata con successo. File salvato in: {output_path}")
            self.input_path = output_path
            return output_path
        except Exception as e:
            logger.error(f"Errore durante la conversione del delimitatore: {e}")
            raise

    def run_cleaning(self) -> str:
        """Orchestra l'intero processo di pulizia del file.

        Esegue prima la conversione della codifica e poi la pulizia del delimitatore.
        Restituisce il percorso finale del file pulito.
        """
        logger.info(f"--- Avvio processo di pulizia per: {self.original_path} ---")
        # 1. Controlla e converte la codifica
        self.check_and_convert_encoding()

        # 2. Pulisce il delimitatore
        self.clean_delimiter()

        # Se il file è stato modificato, rinomina il file finale al nome originale
        # e il file originale con un suffisso _origin.
        if self.input_path != self.original_path:
            origin_backup_path = self.original_path.replace('.csv', '_origin.csv')
            logger.info(f"File modificato. Backup dell'originale in: {origin_backup_path}")
            os.rename(self.original_path, origin_backup_path)
            logger.info(f"Rinomino il file pulito con il nome originale: {self.original_path}")
            os.rename(self.input_path, self.original_path)
            return self.original_path
        
        logger.info(f"--- Processo di pulizia completato. Nessuna modifica necessaria per: {self.original_path} ---")
        return self.input_path
