import os
import json
import sys

# Aggiungi la directory 'src' al path per permettere gli import
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from utils.sif_manager import SifManager
from config import settings
from dotenv import load_dotenv

# Carica le variabili d'ambiente per la chiave API di Gemini
load_dotenv()

def main():
    """
    Testa l'estrazione dei campi da un file SIF in formato PDF.
    """
    sif_pdf_path = os.path.join(settings.FIELD_SPECIFICATIONS_DIR, "ENT_MKT_VISTA_STRATEGY_DEI_RICAVI_CON_PTF.pdf")
    
    # Pulisce il file JSON eventualmente cachato per forzare una nuova chiamata a Gemini
    output_dir = os.path.join(settings.FIELD_SPECIFICATIONS_DIR, 'SIF_METADATA')
    os.makedirs(output_dir, exist_ok=True) # Assicura che la directory esista
    base_name = os.path.basename(sif_pdf_path)
    json_file_name = os.path.splitext(base_name)[0] + '.json'
    json_output_path = os.path.join(output_dir, json_file_name)

    if os.path.exists(json_output_path):
        print(f"Rimuovo il file JSON cachato: {json_output_path}")
        os.remove(json_output_path)

    try:
        print(f"--- Avvio test di estrazione dal PDF: {sif_pdf_path} ---")
        sif_manager = SifManager()
        sif_data = sif_manager.get_sif_as_json(sif_pdf_path)
        
        print("\n--- Risultato Estrazione (JSON) ---")
        print(json.dumps(sif_data, indent=4, ensure_ascii=False))
        
        if sif_data and 'fields' in sif_data and sif_data['fields']:
            print(f"\n--- Test SUPERATO: Estratti {len(sif_data['fields'])} campi. ---")
        else:
            print("\n--- Test FALLITO: Nessun campo estratto o formato non valido. ---")

    except Exception as e:
        print(f"\n--- Errore durante il test: {e} ---")

if __name__ == "__main__":
    main()
