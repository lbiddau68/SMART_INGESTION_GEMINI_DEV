import os
import re
from typing import List, Optional
import pandas as pd
from config import settings

def get_final_data_path(data_filename):
    """
    Restituisce il percorso completo del file di dati finale (pulito).
    """
    return os.path.join(settings.FILES_DATA, data_filename)

def merge_csv_files(file_paths: List[str]) -> Optional[pd.DataFrame]:
    """
    Unisce più file CSV in un unico DataFrame, verificando la coerenza degli header.

    Args:
        file_paths (List[str]): Una lista di percorsi completi ai file CSV da unire.

    Returns:
        Optional[pd.DataFrame]: Un DataFrame pandas contenente i dati uniti se gli header
                                 sono coerenti, altrimenti None.
    """
    if not file_paths or len(file_paths) < 2:
        print("ERRORE: Selezionare almeno due file da unire.")
        return None

    try:
        # Legge l'header del primo file come riferimento
        first_file_header = pd.read_csv(file_paths[0], nrows=0).columns.tolist()
    except Exception as e:
        print(f"ERRORE: Impossibile leggere il file {os.path.basename(file_paths[0])}: {e}")
        return None

    # Verifica che tutti gli altri file abbiano lo stesso header
    for file_path in file_paths[1:]:
        try:
            current_header = pd.read_csv(file_path, nrows=0).columns.tolist()
            if current_header != first_file_header:
                print(f"ERRORE: L'header del file {os.path.basename(file_path)} non corrisponde a quello del primo file.")
                print(f"Header atteso: {first_file_header}")
                print(f"Header trovato:  {current_header}")
                return None
        except Exception as e:
            print(f"ERRORE: Impossibile leggere il file {os.path.basename(file_path)}: {e}")
            return None

    # Se tutti gli header sono coerenti, unisce i file
    df_list = [pd.read_csv(file) for file in file_paths]
    merged_df = pd.concat(df_list, ignore_index=True)
    
    print("Verifica header completata con successo. I file sono compatibili.")
    return merged_df

def get_metadata_path(data_filename, accepted=False):
    """
    Costruisce il percorso completo per il file di metadati.
    Il nome base del metadato non include il suffisso della data.
    Esempio: 'my_data_20230101.csv' -> 'my_data.metadata.json'
    
    Args:
        data_filename (str): Il nome del file dati originale (es. 'my_data_20230101.csv').
        accepted (bool): Se True, aggiunge il suffisso '.accepted.json'.
    
    Returns:
        str: Il percorso completo del file di metadati.
    """
    # Rimuove l'estensione .csv
    base_name_with_date = os.path.splitext(data_filename)[0]
    
    # Rimuove il suffisso della data (es. _YYYYMMDD)
    base_name = re.sub(r'_(\d{8})$', '', base_name_with_date)
    
    suffix = ".metadata.accepted.json" if accepted else ".metadata.json"
    metadata_filename = f"{base_name}{suffix}"
    
    return os.path.join(settings.METADATA_DIR, metadata_filename)
