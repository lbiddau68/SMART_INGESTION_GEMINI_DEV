import csv
import json
import os
import re
from pathlib import Path

def genera_metadata_json(csv_filepath, sif_filepath, template_filepath, output_filepath, dataset_placeholder):
    """
    Genera un file di metadati JSON per un file CSV basandosi su un template,
    un file SIF (Specifiche Interfaccia File) e istruzioni predefinite.

    Args:
        csv_filepath (str): Percorso del file CSV di esempio.
        sif_filepath (str): Percorso del file SIF (Specifiche Interfaccia File).
        template_filepath (str): Percorso del file JSON template di metadati.
        output_filepath (str): Percorso del file JSON di metadati da generare.
        dataset_placeholder (str): Placeholder per il dataset BigQuery.
    """

    print(f"Generazione file di metadati JSON per: {csv_filepath}")

    # 1. Lettura Header CSV
    csv_header = leggi_header_csv(csv_filepath)
    print(f"Header CSV letto: {csv_header}")

    # 2. Lettura Specifiche Interfaccia File (SIF)
    sif_data = leggi_sif(sif_filepath)
    print(f"Dati SIF letti: {sif_data}")

    # 3. Lettura Template Metadati JSON
    metadata_template = leggi_template_metadata(template_filepath)
    print(f"Template metadati letto: {metadata_template.keys()}")

    # 4. Generazione Metadati JSON
    metadata_json = crea_metadata(csv_header, sif_data, metadata_template, dataset_placeholder, csv_filepath)
    print(f"Metadati JSON generati.")

    # 5. Scrittura File Metadati JSON
    scrivi_metadata_json(metadata_json, output_filepath)
    print(f"File di metadati JSON scritto in: {output_filepath}")

    print(f"Generazione file di metadati JSON completata.")


def leggi_header_csv(csv_filepath):
    """
    Legge l'header di un file CSV e restituisce una lista di nomi di colonna.
    """
    header = []
    try:
        with open(csv_filepath, 'r', newline='', encoding='utf-8') as csvfile:
            reader = csv.reader(csvfile, delimiter=';')
            header = next(reader) # Legge la prima riga come header
    except FileNotFoundError:
        print(f"Errore: File CSV non trovato: {csv_filepath}")
        return None
    except Exception as e:
        print(f"Errore durante la lettura dell'header CSV: {e}")
        return None
    return header


def leggi_sif(sif_filepath):
    """
    Legge il file SIF e restituisce i dati in un formato utile (es. dizionario).
    """
    sif_data = {}
    try:
        with open(sif_filepath, 'r', encoding='utf-8') as siffile:
            for line in siffile:
                line = line.strip()
                if line and not line.startswith('#'): # Ignora righe vuote e commenti
                    parts = line.split('.')
                    if len(parts) > 1:
                        field_name = parts[0].strip()
                        field_spec_text = line[line.find('.')+1:].strip() # Prende tutto dopo il primo punto
                        field_type = "STRING" # Default type
                        if "number" in field_spec_text.lower():
                            field_type = "NUMBER"
                        
                        description_parts = field_spec_text.split("Descrizione funzionale:")
                        functional_description = ""
                        if len(description_parts) > 1:
                            functional_description = description_parts[1].strip()

                        sif_data[field_name] = {
                            "type": field_type,
                            "description": functional_description
                        }
    except FileNotFoundError:
        print(f"Errore: File SIF non trovato: {sif_filepath}")
        return None
    except Exception as e:
        print(f"Errore durante la lettura del file SIF: {e}")
        return None
    return sif_data


def leggi_template_metadata(template_filepath):
    """
    Legge il file template di metadati JSON e lo restituisce come dizionario Python.
    """
    try:
        with open(template_filepath, 'r', encoding='utf-8') as templatefile:
            metadata_template = json.load(templatefile)
            return metadata_template
    except FileNotFoundError:
        print(f"Errore: File template metadata non trovato: {template_filepath}")
        return None
    except json.JSONDecodeError:
        print(f"Errore: File template metadata JSON non valido: {template_filepath}")
        return None
    except Exception as e:
        print(f"Errore durante la lettura del template metadata: {e}")
        return None


def crea_metadata(csv_header, sif_data, metadata_template, dataset_placeholder, csv_filepath):
    """
    Genera il JSON di metadati combinando header CSV, dati SIF e template.
    """
    metadata_json = metadata_template.copy() # Crea una copia per non modificare il template originale

    # Modifica mastercat
    entity_name_base = os.path.basename(csv_filepath).replace(".csv", "").lower()
    metadata_json['entity_name'] = os.path.basename(csv_filepath).replace(re.search(r'_\d{8}', os.path.basename(csv_filepath)).group(0), "").lower() if re.search(r'_\d{8}', os.path.basename(csv_filepath)) else os.path.basename(csv_filepath).lower()
    metadata_json['entity_logica'] = entity_name_base # entity_logica in minuscolo
    metadata_json['mastercat']['dataset_bigquery'] = dataset_placeholder # Placeholder dataset BigQuery
    metadata_json['mastercat']['path_hdfs'] = entity_name_base
    metadata_json['mastercat']['path_hive'] = f"/apps/hive/warehouse/bq_edlgcp_smart.db/{entity_name_base}"
    metadata_json['mastercat']['entity_hive'] = entity_name_base
    metadata_json['mastercat']['semaforo'] = f"{entity_name_base}.ok"

    # Modifica detailcat
    detailcat_list = []
    for column_name in csv_header:
        column_name_lower = column_name.lower() # Nomi colonne in minuscolo
        col_metadata = { # Copia la struttura di default da template per ogni colonna
            "column_name": column_name_lower,
            "primary_key": None,
            "table_reference": None,
            "nullo": None,
            "data_type_o": "VARCHAR(200)", # Default data_type_o
            "data_type_d": "STRING", # Default data_type_d - da sovrascrivere con SIF
            "functional_name": None, # Da sovrascrivere con SIF
            "data_tecnica": None,
            "data_business": None,
            "lung_campo": None,
            "source_cripted": None,
            "class_type": None,
            "mask_type": None,
            "data_trasformation": None,
            "data_type_o_format": None,
            "consenso": None,
            "consenso_sql": None,
            "concat_numero": None,
            "column_hide": None,
            "column_name_source": None,
            "repartition_date": None,
            "anonim": None,
            "consenso_gp": None,
            "data_type_cloud": "STRING" # Default data_type_cloud - da sovrascrivere con SIF
        }

        if column_name_lower in sif_data:
            field_sif = sif_data[column_name_lower]
            col_metadata['functional_name'] = field_sif.get("description") # functional_name da SIF
            
            field_type = field_sif.get("type")
            if field_type == "NUMBER":
                col_metadata['data_type_d'] = "NUMBER" # Sovrascrive data_type_d con NUMBER da SIF
                col_metadata['data_type_cloud'] = "FLOAT64" # Sovrascrive data_type_cloud con FLOAT64 per BigQuery
            elif field_type == "STRING":
                col_metadata['data_type_d'] = "STRING" # Sovrascrive data_type_d con STRING da SIF
                col_metadata['data_type_cloud'] = "STRING" # Sovrascrive data_type_cloud con STRING per BigQuery

        detailcat_list.append(col_metadata)
    metadata_json['detailcat'] = detailcat_list

    return metadata_json


def scrivi_metadata_json(metadata_json, output_filepath):
    """
    Scrive il dizionario dei metadati JSON in un file JSON formattato.
    """
    try:
        with open(output_filepath, 'w', encoding='utf-8') as outfile:
            json.dump(metadata_json, outfile, indent=4) # Scrive JSON formattato con indentazione
    except Exception as e:
        print(f"Errore durante la scrittura del file JSON di metadati: {e}")


if __name__ == "__main__":
    # --- Configurazione Iniziale ---
    CSV_FILE_PATH = '/Users/lucabiddau/Documents/CODE/SMART_INGESTION/infratel_map_sample.csv' # Percorso file CSV di esempio
    SIF_FILE_PATH = '/Users/lucabiddau/Documents/CODE/SMART_INGESTION/field_specifications/infratel_map_sample.sif.txt' # Percorso file SIF
    TEMPLATE_METADATA_PATH = '/Users/lucabiddau/Documents/CODE/SMART_INGESTION/infratel_map.metadata_orig.json' # Percorso template metadata JSON
    OUTPUT_METADATA_PATH = '/Users/lucabiddau/Documents/CODE/SMART_INGESTION/infratel_map.metadata.json' # Percorso output metadata JSON
    DATASET_BIGQUERY_PLACEHOLDER = "bq_edlgcp_smart" # Placeholder dataset BigQuery

    # Esecuzione principale della generazione metadata JSON
    genera_metadata_json(
        csv_filepath=CSV_FILE_PATH,
        sif_filepath=SIF_FILE_PATH,
        template_filepath=TEMPLATE_METADATA_PATH,
        output_filepath=OUTPUT_METADATA_PATH,
        dataset_placeholder=DATASET_BIGQUERY_PLACEHOLDER
    )
