import os
import csv
import logging
from datetime import datetime
from google.cloud import storage
from google.api_core.exceptions import NotFound, Forbidden

from config import settings

logger = logging.getLogger(__name__)

class AssetManager:
    """Gestisce il censimento degli asset locali e remoti (GCS)."""

    def __init__(self):
        """Inizializza il manager e definisce il percorso del file di cache."""
        os.makedirs(settings.CACHE_DIR, exist_ok=True)
        self.cache_file = os.path.join(settings.CACHE_DIR, 'asset_cache.csv')
        self.cache_header = ['asset_type', 'location', 'path', 'size_bytes', 'last_modified']

    def _scan_local_directory(self, asset_type: str, directory: str) -> list:
        """Scansiona una directory locale e restituisce una lista di asset."""
        local_assets = []
        logger.info(f"Scansione della directory locale per '{asset_type}': {directory}")
        try:
            for root, _, files in os.walk(directory):
                for filename in files:
                    if filename.startswith('.'):  # Ignora file nascosti come .DS_Store
                        continue
                    file_path = os.path.join(root, filename)
                    try:
                        stat = os.stat(file_path)
                        local_assets.append({
                            'asset_type': asset_type,
                            'location': 'local',
                            'path': os.path.relpath(file_path, settings.BASE_DIR),
                            'size_bytes': stat.st_size,
                            'last_modified': datetime.fromtimestamp(stat.st_mtime).isoformat()
                        })
                    except FileNotFoundError:
                        logger.warning(f"File non trovato durante la scansione: {file_path}")
                        continue
        except Exception as e:
            logger.error(f"Errore durante la scansione di {directory}: {e}")
        return local_assets

    def _scan_gcs_bucket(self, asset_type: str, bucket_info: dict) -> list:
        """Scansiona un bucket GCS e restituisce una lista di asset."""
        gcs_assets = []
        bucket_name = bucket_info['path'].replace('gs://', '').split('/')[0]
        prefix = '/'.join(bucket_info['path'].replace('gs://', '').split('/')[1:])
        logger.info(f"Scansione del bucket GCS '{bucket_name}' con prefisso '{prefix}' per '{asset_type}'...")

        try:
            storage_client = storage.Client()
            bucket = storage_client.bucket(bucket_name)
            blobs = storage_client.list_blobs(bucket, prefix=prefix)

            for blob in blobs:
                if blob.name.endswith('/'): # Ignora le "cartelle"
                    continue

                # Logica di classificazione migliorata
                final_asset_type = asset_type
                if '.sif.' in blob.name.lower():
                    final_asset_type = 'sif'
                elif '.metadata.json' in blob.name.lower():
                    final_asset_type = 'metadata'

                gcs_assets.append({
                    'asset_type': final_asset_type,
                    'location': 'gcs',
                    'path': f"gs://{bucket_name}/{blob.name}",
                    'size_bytes': blob.size,
                    'last_modified': blob.updated.isoformat()
                })
        except Forbidden as e:
            logger.warning(f"Accesso al bucket GCS '{bucket_name}' bloccato da una policy aziendale (VPC Service Controls).")
            logger.warning("La scansione GCS per questo bucket verrà saltata. Verranno mostrati solo gli asset locali.")
            logger.debug(f"Dettaglio errore Forbidden: {e}")
        except NotFound as e:
            logger.error(f"Bucket GCS non trovato: {bucket_name}. Dettagli: {e}")
        except Exception as e:
            logger.error(f"Errore imprevisto durante la scansione di GCS {bucket_name}: {e}")
        
        return gcs_assets

    def run_census(self, force_rebuild: bool = False) -> (list, str):
        """Esegue il censimento completo e aggiorna la cache."""
        logger.info("Avvio del censimento degli asset...")
        all_assets = []

        # Scansione asset locali
        all_assets.extend(self._scan_local_directory('data', settings.FILES_DATA))
        all_assets.extend(self._scan_local_directory('metadata', settings.METADATA_DIR))
        all_assets.extend(self._scan_local_directory('sif', settings.SIF_DIR))

        # Scansione asset GCS
        for bucket_info in settings.GCS_TARGET_BUCKETS:
            asset_type = bucket_info.get('asset_type', 'gcs_file') # Legge il tipo o usa un default
            all_assets.extend(self._scan_gcs_bucket(asset_type, bucket_info))

        # Scrittura della cache
        self._write_cache(all_assets)

        # Scrittura del report CSV
        report_path = os.path.join(settings.FILES_DATA, 'asset_census_report.csv')
        try:
            with open(report_path, 'w', newline='', encoding='utf-8') as f:
                if all_assets:
                    writer = csv.DictWriter(f, fieldnames=all_assets[0].keys())
                    writer.writeheader()
                    writer.writerows(all_assets)
                logger.info(f"Report del censimento salvato con successo in: {report_path}")
        except (IOError, csv.Error) as e:
            logger.error(f"Impossibile salvare il report del censimento: {e}")

        logger.info(f"Censimento completato. Cache aggiornata in: {self.cache_file}")
        return all_assets, report_path

    def _write_cache(self, assets: list):
        """Scrive la lista di asset nel file CSV di cache."""
        try:
            with open(self.cache_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=self.cache_header)
                writer.writeheader()
                writer.writerows(assets)
        except IOError as e:
            logger.error(f"Errore durante la scrittura del file di cache: {e}")

    def read_cache(self) -> list:
        """Legge e restituisce il contenuto della cache, se esiste."""
        if not os.path.exists(self.cache_file):
            logger.info("File di cache non trovato. Eseguire prima un censimento.")
            return []
        
        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                return list(reader)
        except Exception as e:
            logger.error(f"Errore durante la lettura del file di cache: {e}")
            return []
