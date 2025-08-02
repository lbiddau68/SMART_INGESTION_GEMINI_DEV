"""
Modulo per la gestione delle interazioni con Google BigQuery.
"""
import logging
import pandas as pd
from google.cloud import bigquery
from google.api_core.exceptions import NotFound
from typing import Optional, List, Dict, Any

from config import settings

logger = logging.getLogger(__name__)

class BigQueryManager:
    """Gestisce le operazioni su BigQuery come la verifica di tabelle e il conteggio dei record."""

    def __init__(self, project_id: str = None):
        """Inizializza il client di BigQuery."""
        self.project_id = project_id or settings.BIGQUERY_PROJECT
        try:
            self.client = bigquery.Client(project=self.project_id)
            logger.info(f"Client BigQuery inizializzato per il progetto '{self.project_id}'")
        except Exception as e:
            logger.error(f"Impossibile creare il client BigQuery: {e}", exc_info=True)
            self.client = None
            raise ConnectionError(f"Errore durante l'inizializzazione del client BigQuery: {e}")

    def check_table_exists(self, dataset_id: str, table_id: str) -> bool:
        """Verifica se una tabella esiste in un determinato dataset."""
        if not self.client:
            return False
        try:
            table_ref = self.client.dataset(dataset_id).table(table_id)
            self.client.get_table(table_ref)
            logger.info(f"La tabella '{self.project_id}.{dataset_id}.{table_id}' esiste.")
            return True
        except NotFound:
            logger.warning(f"La tabella '{self.project_id}.{dataset_id}.{table_id}' non è stata trovata.")
            return False
        except GoogleAPICallError as e:
            logger.error(f"Errore API durante la verifica della tabella '{table_id}': {e.message}")
            return None
        except Exception as e:
            logger.error(f"Errore durante la verifica della tabella '{table_id}': {e}", exc_info=True)
            return False

    def count_table_rows(self, dataset_id: str, table_id: str) -> Optional[int]:
        """Conta le righe in una tabella."""
        if not self.client:
            return None
        query = f"SELECT COUNT(*) as total_rows FROM `{self.project_id}.{dataset_id}.{table_id}`"
        try:
            query_job = self.client.query(query)
            results = query_job.result()  # Attende il completamento del job
            for row in results:
                count = row.total_rows
                logger.info(f"La tabella '{table_id}' contiene {count} righe.")
                return count
            return 0
        except Exception as e:
            logger.error(f"Errore durante il conteggio delle righe per la tabella '{table_id}': {e}", exc_info=True)
            return None

    def get_null_value_stats(self, dataset_id: str, table_id: str) -> Optional[Dict[str, Any]]:
        """Calcola le statistiche sui valori nulli per ogni colonna di una tabella."""
        if not self.client:
            return None

        schema = self.get_table_schema(dataset_id, table_id)
        if not schema:
            return None

        try:
            # Costruisce una singola query per contare i nulli su tutte le colonne
            select_clauses = [f"COUNTIF({field['name']} IS NULL) as null_{field['name']}" for field in schema]
            query = f"""
                SELECT
                    COUNT(*) as total_rows,
                    {', '.join(select_clauses)}
                FROM `{self.project_id}.{dataset_id}.{table_id}`
            """
            
            logger.info(f"Esecuzione query per statistiche nulli su '{table_id}'...")
            query_job = self.client.query(query)
            results = query_job.result()

            stats = {}
            for row in results:
                stats['total_rows'] = row.total_rows
                null_counts = {}
                for field in schema:
                    null_counts[field['name']] = row[f"null_{field['name']}"]
                stats['null_counts'] = null_counts
                break # Ci sarà sempre una sola riga di risultato
            
            logger.info(f"Statistiche sui nulli calcolate per '{table_id}'.")
            return stats

        except Exception as e:
            logger.error(f"Errore durante il calcolo delle statistiche sui nulli per '{table_id}': {e}", exc_info=True)
            return None

    def get_table_schema(self, dataset_id: str, table_id: str) -> Optional[List[Dict[str, str]]]:
        """Recupera lo schema di una tabella e lo formatta."""
        if not self.client:
            return None
        try:
            table_ref = self.client.dataset(dataset_id).table(table_id)
            table = self.client.get_table(table_ref)
            schema = [{'name': field.name, 'type': field.field_type} for field in table.schema]
            logger.info(f"Schema recuperato per la tabella '{table_id}'.")
            return schema
        except NotFound:
            logger.warning(f"Impossibile recuperare lo schema: tabella '{table_id}' non trovata.")
            return None
        except Exception as e:
            logger.error(f"Errore durante il recupero dello schema per la tabella '{table_id}': {e}", exc_info=True)
            return None

    def table_exists(self, dataset_id: str, table_id: str) -> bool:
        """Verifica se una tabella esiste in un dataset BigQuery."""
        try:
            self.client.get_table(f"{self.project_id}.{dataset_id}.{table_id}")
            return True
        except NotFound:
            return False

    def query_to_dataframe(self, query: str) -> Optional[pd.DataFrame]:
        """Esegue una query e restituisce i risultati come DataFrame pandas."""
        if not self.client:
            return None
        try:
            logger.info(f"Esecuzione query in corso...")
            query_job = self.client.query(query)
            df = query_job.to_dataframe()
            logger.info(f"Query eseguita con successo, {len(df)} righe restituite.")
            return df
        except Exception as e:
            logger.error(f"Errore durante l'esecuzione della query: {e}", exc_info=True)
            return None

    def execute_dml_query(self, query: str) -> bool:
        """Esegue una query DML (UPDATE, INSERT, DELETE) che non restituisce risultati."""
        if not self.client:
            return False
        try:
            logger.info(f"Esecuzione query DML in corso...")
            query_job = self.client.query(query)
            query_job.result()  # Attende il completamento del job

            if query_job.errors:
                logger.error(f"Errore durante l'esecuzione della query DML: {query_job.errors}")
                return False
            
            logger.info(f"Query DML eseguita con successo. Righe modificate: {query_job.num_dml_affected_rows}")
            return True
        except Exception as e:
            logger.error(f"Errore critico durante l'esecuzione della query DML: {e}", exc_info=True)
            return False

    def scan_policy_table(self, table_full_id: str, entity_name: str) -> Optional[pd.DataFrame]:
        """
        Scansiona una tabella di policy per un'entità specifica usando il metodo query_to_dataframe.

        Args:
            table_full_id (str): L'ID completo della tabella di policy (es. 'project.dataset.table').
            entity_name (str): Il nome dell'entità da cercare.

        Returns:
            Optional[pd.DataFrame]: Un DataFrame con i risultati, o None in caso di errore.
        """
        # Determina la colonna corretta su cui filtrare in base al nome della tabella
        if 'policy_profile_ass_gcp' in table_full_id:
            filter_column = 'view_name'  # Per la tabella delle associazioni, cerchiamo sulle viste
        else:
            filter_column = 'table_pol'  # Per la tabella policy_gcp, cerchiamo sul nome tabella

        # NOTA: query_to_dataframe non supporta query parametrizzate direttamente.
        # È necessario sanitizzare l'input se provenisse da fonti non fidate.
        # In questo contesto (CLI interna), l'iniezione non è un rischio primario.
        query = f"""
            SELECT *
            FROM `{table_full_id}`
            WHERE LOWER({filter_column}) = LOWER('{entity_name}')
        """
        
        logger.info(f"Esecuzione query per policy su '{table_full_id}' per entità '{entity_name}'...")
        results_df = self.query_to_dataframe(query)

        if results_df is not None and not results_df.empty:
            logger.info(f"Trovate {len(results_df)} policy per l'entità '{entity_name}'.")
        else:
            logger.info(f"Nessuna policy trovata per l'entità '{entity_name}'.")

        return results_df
