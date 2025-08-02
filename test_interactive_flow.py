import subprocess
import time
import os

def run_interactive_test(inputs):
    """
    Esegue un test interattivo del programma principale, fornendo una sequenza di input.

    Args:
        inputs (list): Una lista di stringhe, dove ogni stringa è un input per il programma.
    """
    command = [
        "/Users/lucabiddau/Documents/CODE/dev/bin/python",
        "main.py",
        "--interactive"
    ]
    
    # Converte la lista di input in una singola stringa con newline
    input_str = "\n".join(map(str, inputs)) + "\n"
    
    print(f"--- Avvio del test interattivo ---")
    print(f"Comando: {' '.join(command)}")
    print(f"Input fornito: {repr(input_str)}")
    print("-"*30)

    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=os.path.dirname(os.path.abspath(__file__))
    )

    try:
        # Fornisci l'input e cattura l'output
        stdout, stderr = process.communicate(input=input_str, timeout=15)
        
        print("--- Output (stdout) ---")
        print(stdout)

        if stderr:
            print("--- Output (stderr) ---")
            print(stderr)

        print(f"--- Test terminato con codice: {process.returncode} ---")
        return stdout, stderr, process.returncode

    except subprocess.TimeoutExpired:
        print("--- ERRORE: Timeout del test scaduto! ---")
        process.kill()
        stdout, stderr = process.communicate()
        print(stdout)
        print(stderr)
        return stdout, stderr, 1

if __name__ == "__main__":
    # Scenario di test: esecuzione del censimento asset
    # Simula l'input dell'utente: scegli l'opzione 1, poi 'n' per forzare il censimento
    # Nota: assicurati che il programma gestisca correttamente la fine dell'input
    inputs = ["1", "n"]
    output = run_interactive_test(inputs)
