import os
import json
import logging
from pathlib import Path
from config import settings

def generate_bigquery_null_check_sql(dataset_id: str, table_id: str, detailcat_fields: list) -> str:
    """
    Genera una stringa SQL per verificare la presenza di valori NULL in una tabella BigQuery.

    Args:
        dataset_id (str): L'ID del dataset BigQuery.
        table_id (str): L'ID della tabella BigQuery.
        detailcat_fields (list): La lista di dizionari dei campi dai metadati.

    Returns:
        str: La stringa della query SQL per il controllo dei nulli, o None se non ci sono campi.
    """
    # Estrai i nomi delle colonne da controllare
    columns = [field.get('column_name') for field in detailcat_fields if field.get('column_name')]
    if not columns:
        logging.warning("Nessuna colonna valida trovata in 'detailcat_fields' per generare la query.")
        return None

    full_table_id = f"`{settings.GCP_PROJECT_ID}.{dataset_id}.{table_id}`"

    # Costruisce una sottoquery per ogni colonna
    union_clauses = []
    for col in columns:
        # Ogni clausola è una query completa che calcola le statistiche per una colonna
        subquery = f"""(SELECT
        '{col}' AS column_name,
        COUNT(*) AS total_rows,
        COUNTIF({col} IS NULL) AS null_count,
        ROUND(SAFE_DIVIDE(COUNTIF({col} IS NULL), COUNT(*)) * 100, 2) AS null_percentage
    FROM {full_table_id})"""
        union_clauses.append(subquery)

    # Unisce tutte le sottoquery con UNION ALL
    final_query = "\nUNION ALL\n".join(union_clauses)

    return final_query

def generate_comparison_query(metadata_json, csv_nulls_data, output_dir):
    """
    Genera un file SQL con la query per confrontare la presenza di NULL tra file CSV e tabella BigQuery
    
    Args:
        metadata_json: Dizionario con i metadati del file
        csv_nulls_data: Dizionario con i dati sui NULL nel file CSV
        output_dir: Directory di output per il file SQL
    """
    # Crea la directory se non esiste
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        logging.info(f"Creata directory per le statistiche: {output_dir}")
    
    # Estrai il nome della tabella e il dataset
    entity_name = metadata_json['entity_logica']
    dataset_name = metadata_json['mastercat'].get('dataset_bigquery', 'dataset_sconosciuto')
    
    # Estrai i nomi delle colonne
    columns = [col['column_name'] for col in metadata_json['detailcat'] if 'column_name' in col]
    
    # Costruisci la query per confrontare i NULL
    union_clauses = []
    for col in columns:
        union_clauses.append(f"""SELECT
      '{col}' AS column_name,
      COUNTIF({col} IS NULL) AS null_count,
      ROUND(COUNTIF({col} IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF({col} IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF({col} IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.{dataset_name}.{entity_name}`""")
    
    struct_clauses = []
    for col in columns:
        null_count = csv_nulls_data.get(col, {}).get('null_count', 'N/A')
        null_percentage = csv_nulls_data.get(col, {}).get('null_percentage', 'N/A')
        struct_clauses.append(f"STRUCT('{col}' AS column_name, '{null_count}' AS null_count_csv, '{null_percentage}' AS null_percentage_csv)")
    
    union_part = " UNION ALL\n    ".join(union_clauses)
    struct_part = ",\n  ".join(struct_clauses)
    
    comparison_query = f"""-- Query per confrontare la presenza di NULL tra file CSV e tabella BigQuery per {dataset_name}.{entity_name}
WITH bigquery_nulls AS (
  SELECT
    column_name,
    null_count,
    null_percentage,
    non_null_count,
    non_null_percentage
  FROM (
    {union_part}
  )
)

-- Confronto tra CSV e BigQuery (questi valori CSV dovranno essere aggiornati manualmente)
SELECT
  column_name,
  -- Valori dal file CSV
  {csv_nulls_data.get('total_rows', 0)} AS csv_total_rows,
  CAST(null_count_csv AS INT64) AS csv_null_count,
  CAST(null_percentage_csv AS FLOAT64) AS csv_null_percentage,
  -- Valori da BigQuery
  non_null_count + null_count AS bq_total_rows,
  null_count AS bq_null_count,
  null_percentage AS bq_null_percentage,
  -- Differenze
  ABS(CAST(null_percentage_csv AS FLOAT64) - null_percentage) AS percentage_difference
FROM bigquery_nulls
LEFT JOIN UNNEST([
  {struct_part}
]) AS csv_data
ON bigquery_nulls.column_name = csv_data.column_name
ORDER BY column_name;
"""
    
    # Scrivi la query in un file SQL
    sql_filename = os.path.join(output_dir, f"{entity_name}_comparison.sql")
    try:
        with open(sql_filename, 'w', encoding='utf-8') as sql_file:
            sql_file.write(comparison_query)
        logging.info(f"File SQL per il confronto tra CSV e BigQuery generato in: {sql_filename}")
        return sql_filename
    except Exception as e:
        logging.error(f"Errore durante la scrittura del file SQL di confronto: {e}")
        return None

if __name__ == "__main__":
    # Test della funzione
    import sys
    if len(sys.argv) < 2:
        print("Utilizzo: python generate_sql_null_check.py <file_metadata.json>")
        sys.exit(1)
    
    # Configurazione logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    
    # Leggi il file JSON dei metadati
    metadata_file = sys.argv[1]
    try:
        with open(metadata_file, 'r', encoding='utf-8') as f:
            metadata_json = json.load(f)
        
        # Genera il file SQL
        output_dir = os.path.join(os.path.dirname(os.path.abspath(metadata_file)), 'STATISTICS')
        sql_file = generate_bigquery_null_check_sql(metadata_json, output_dir)
        
        if sql_file:
            print(f"File SQL generato in: {sql_file}")
    except Exception as e:
        logging.error(f"Errore: {e}")
        sys.exit(1)
