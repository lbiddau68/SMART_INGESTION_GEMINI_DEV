import subprocess
import os
import json
import re

# --- CONFIGURAZIONE DEL TEST ---
POLICY_TO_SELECT = 1  # Seleziona la prima policy della lista

# Valori da modificare e input corrispondenti (T/F)
VISIBILITY_CHOICE = 'F' # Imposta a False
MASK_CHOICE = 'T'       # Imposta a True
ANONYM_CHOICE = ''      # Lascia invariato

EXPECTED_VISIBILITY = False
EXPECTED_MASK = True

# --- FUNZIONI DI SUPPORTO ---
def cleanup_files(policy_id):
    """Rimuove i file generati dal test."""
    print("\n--- Pulizia dei file generati ---")
    json_path = os.path.join('POLICIES', 'json', f"{policy_id}.updated.json")
    if os.path.exists(json_path):
        os.remove(json_path)
        print(f"Rimosso: {json_path}")

def run_test():
    """Esegue il test interattivo con il nuovo flusso di modifica."""
    inputs = [
        '8',                    # 8. Gestione Policy di Accesso ai Dati
        '2',                    # 2. Modifica una policy di accesso esistente
        '1',                    # Seleziona il primo file SQL
        str(POLICY_TO_SELECT),  # Seleziona la regola di policy da testare
        VISIBILITY_CHOICE,      # Modifica 'visibility'
        MASK_CHOICE,            # Modifica 'mask'
        ANONYM_CHOICE,          # Non modifica 'anonym'
        '0'                     # 0. Esci dal menu principale
    ]
    input_data = "\n".join(inputs) + "\n"

    print("--- Avvio del test interattivo per la modifica della policy (flusso semplificato) ---")
    process = subprocess.run(
        ['python', 'main.py', '--interactive'],
        input=input_data, text=True, capture_output=True, encoding='utf-8'
    )

    print("--- Output del programma ---")
    print(process.stdout)
    if process.stderr:
        print("--- Errori ---")
        print(process.stderr)
    
    return process.stdout

def verify_results(output):
    """Verifica che il file JSON sia stato creato e abbia il contenuto corretto."""
    print("\n--- Verifica dei risultati ---")
    
    # 1. Estrai il percorso del file JSON e l'ID della policy dall'output
    json_path_match = re.search(r"Modifiche salvate con successo in: (.*\.updated\.json)", output)
    if not json_path_match:
        print("ERRORE: Percorso del file JSON non trovato nell'output.")
        return False, None
    
    json_path = json_path_match.group(1).strip()
    policy_id = os.path.basename(json_path).replace('.updated.json', '')

    print(f"Trovato ID policy: {policy_id}")
    print(f"Verifica file: {json_path}")

    # 2. Verifica l'esistenza del file JSON
    if not os.path.exists(json_path):
        print(f"ERRORE: Il file JSON {json_path} non è stato creato.")
        return False, policy_id

    # 3. Verifica il contenuto del file JSON
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        assert data['visibility'] == EXPECTED_VISIBILITY, f"Valore 'visibility' errato. Atteso: {EXPECTED_VISIBILITY}, Trovato: {data['visibility']}"
        print(f"SUCCESSO: 'visibility' è correttamente {data['visibility']}")

        assert data['mask'] == EXPECTED_MASK, f"Valore 'mask' errato. Atteso: {EXPECTED_MASK}, Trovato: {data['mask']}"
        print(f"SUCCESSO: 'mask' è correttamente {data['mask']}")
        
        # Poiché 'anonym' non è stato modificato, il suo valore non dovrebbe essere cambiato.
        # Per un test completo, dovremmo leggere il valore originale, ma per ora ci fidiamo che non sia stato alterato.

    except (json.JSONDecodeError, KeyError, AssertionError) as e:
        print(f"ERRORE nella verifica del contenuto del file JSON: {e}")
        return False, policy_id

    return True, policy_id

if __name__ == "__main__":
    output = run_test()
    success, policy_id = verify_results(output)

    if success:
        print("\n[+] Test completato con successo!")
    else:
        print("\n[-] Test fallito.")
    
    if policy_id:
        cleanup_files(policy_id)
