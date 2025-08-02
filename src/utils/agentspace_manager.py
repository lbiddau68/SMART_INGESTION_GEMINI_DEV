"""
Modulo per la gestione delle interazioni con l'API di Google Discovery Engine (Agentspace).
"""

import subprocess
import json
from config import settings

def _run_curl_command(url, method='GET', data=None):
    """Funzione helper per eseguire comandi cURL e restituire l'output JSON."""
    token = subprocess.check_output(["gcloud", "auth", "print-access-token"]).decode('utf-8').strip()
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'X-Goog-User-Project': settings.AGENTSPACE_PROJECT_ID
    }

    cmd = [
        'curl', '-X', method,
        '--fail',  # Aggiunto per far fallire il comando in caso di errore HTTP
        '--silent',
        '-H', f"Authorization: {headers['Authorization']}",
        '-H', f"Content-Type: {headers['Content-Type']}",
        '-H', f"X-Goog-User-Project: {headers['X-Goog-User-Project']}",
        url
    ]

    if data:
        cmd.extend(['-d', data])

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Errore durante l'esecuzione del comando cURL: {e}")
        print(f"Stderr: {e.stderr}")
        return None
    except json.JSONDecodeError as e:
        print(f"Errore: Impossibile decodificare la risposta JSON. Risposta ricevuta: {result.stdout}")
        return None

def list_data_stores():
    """Recupera l'elenco dei data store (collections) dal progetto."""
    print("Recupero elenco dei Data Store da Agentspace...")
    project_number = settings.PROJECT_NUMBER
    url = f"https://eu-discoveryengine.clients6.google.com/v1alpha/projects/{project_number}/locations/eu/collections"
    
    response = _run_curl_command(url)
    
    if response and 'collections' in response:
        return response['collections']
    else:
        print("Nessun data store trovato o errore nella risposta.")
        return []

def list_connector_runs(datastore_id):
    """Recupera la cronologia delle esecuzioni per un connettore specifico."""
    print(f"Recupero cronologia importazioni per il Data Store {datastore_id}...")
    project_number = settings.PROJECT_NUMBER
    # L'ID del datastore che riceviamo è già il nome completo della collection
    # quindi non dobbiamo ricostruire l'URL con 'collections/{id}'
    # ma usare direttamente il nome che è projects/.../collections/...
    # Tuttavia, per listare i runs, dobbiamo aggiungere /dataConnector/connectorRuns
    # Il datastore_id che passiamo è solo l'ID breve, quindi l'URL va costruito.
    url = f"https://eu-discoveryengine.clients6.google.com/v1alpha/projects/{project_number}/locations/eu/collections/{datastore_id}/dataConnector/connectorRuns"
    
    response = _run_curl_command(url)
    
    if response and 'connectorRuns' in response:
        return response['connectorRuns']
    else:
        print("Nessuna esecuzione trovata o errore nella risposta.")
        return []

def run_datastore_import(datastore_id: str, full_refresh: bool = False):
    """
    Avvia una sincronizzazione (import) per un connettore specifico.

    Args:
        datastore_id (str): L'ID del data store da sincronizzare.
        full_refresh (bool): Se True, esegue una sincronizzazione completa. 
                             Altrimenti, esegue una sincronizzazione incrementale.
    """
    mode = "COMPLETA" if full_refresh else "INCREMENTALE"
    print(f"\nAvvio sincronizzazione {mode} per il Data Store {datastore_id}...")
    
    project_number = settings.PROJECT_NUMBER
    url = f"https://eu-discoveryengine.clients6.google.com/v1alpha/projects/{project_number}/locations/eu/collections/{datastore_id}/dataConnector:startConnectorRun"
    
    data = '{"forceRefreshContent": true}' if full_refresh else '{}'
    
    response = _run_curl_command(url, method='POST', data=data)
    
    if response and 'state' in response:
        return response
    else:
        print("Errore durante l'avvio della sincronizzazione.")
        return None


