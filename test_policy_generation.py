import os
import json
import sys
import logging
from unittest.mock import patch

# Aggiungi la root del progetto al path per permettere l'import dei moduli
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from src.interactive_steps import _generate_policy_sql

# Configura un logger di base per vedere l'output
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')

def run_integration_test():
    """Simula il workflow 'Genera SQL da policy esistente' per testare la correzione."""
    print("--- Esecuzione Test di Integrazione Mirato ---")
    
    base_name = 'openstream_standard'
    policy_filename = f"{base_name}.policies.json"
    metadata_filename = f"{base_name}.metadata.json"

    policy_path = os.path.join(settings.POLICIES_DIR, policy_filename)
    metadata_path = os.path.join(settings.METADATA_DIR, metadata_filename)

    print(f"Caricamento file policy: {policy_path}")
    try:
        with open(policy_path, 'r', encoding='utf-8') as f:
            policy_decisions = json.load(f)
        print("File policy caricato con successo.")
    except Exception as e:
        print(f"ERRORE nel caricamento del file policy: {e}")
        return False

    print(f"Caricamento file metadati: {metadata_path}")
    try:
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        print("File metadati caricato con successo.")
    except Exception as e:
        print(f"ERRORE nel caricamento del file metadati: {e}")
        return False

    # Simula l'input dell'utente per il nome del profilo
    with patch('builtins.input', return_value='test_profile_auto'):
        print("Chiamata a _generate_policy_sql con input simulato...")
        try:
            _generate_policy_sql(policy_decisions, metadata, base_name)
            print("--- TEST SUPERATO: _generate_policy_sql eseguita senza errori. ---")
            print("Verificare i file SQL generati in POLICIES/sql/")
            return True
        except Exception as e:
            print(f"--- TEST FALLITO: _generate_policy_sql ha sollevato un'eccezione: {e} ---")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    run_integration_test()
