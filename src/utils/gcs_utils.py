import subprocess
import logging
import os

logger = logging.getLogger(__name__)

def upload_to_gcs(local_path: str, gcs_destination_path: str, project_id: str) -> bool:
    """Carica un file locale su un bucket Google Cloud Storage utilizzando gcloud storage.

    Args:
        local_path (str): Il percorso del file locale da caricare.
        gcs_destination_path (str): Il percorso completo del bucket GCS di destinazione.

    Returns:
        bool: True se il caricamento ha avuto successo, altrimenti False.
    """
    if not os.path.exists(local_path):
        logger.error(f"[GCS Uploader] File locale non trovato: {local_path}. Caricamento annullato.")
        return False

    command = ["gcloud", "storage", "cp", local_path, gcs_destination_path, "--project", project_id]
    logger.info(f"[GCS Uploader] Esecuzione comando: {' '.join(command)}")

    try:
        result = subprocess.run(command, text=True, check=True, capture_output=True)
        logger.info(f"[GCS Uploader] Caricamento completato con successo. Output:\n{result.stdout}")
        return True
    except FileNotFoundError:
        logger.error("[GCS Uploader] Comando 'gcloud storage' non trovato. Assicurarsi che Google Cloud SDK sia installato e nel PATH.")
        return False
    except subprocess.CalledProcessError as e:
        logger.error(f"[GCS Uploader] Errore durante il caricamento con gcloud storage. Codice di ritorno: {e.returncode}")
        logger.error(f"[GCS Uploader] STDOUT: {e.stdout}")
        logger.error(f"[GCS Uploader] STDERR: {e.stderr}")
        return False
    except Exception as e:
        logger.error(f"[GCS Uploader] Si è verificato un errore imprevisto: {e}")
        return False

def check_gcs_file_exists(gcs_path: str, project_id: str) -> bool:
    """Verifica l'esistenza di un file in Google Cloud Storage utilizzando gcloud storage.

    Args:
        gcs_path (str): Il percorso completo del file su GCS.

    Returns:
        bool: True se il file esiste, altrimenti False.
    """
    logger.info(f"[GCS Checker] Verifica esistenza di {gcs_path} con 'gcloud storage stat'...")
    # Usiamo 'gcloud storage stat' che è più indicato per verificare un singolo oggetto.
    # Redirigiamo stdout e stderr a DEVNULL per evitare output inutili in caso di successo o fallimento atteso (file non trovato).
    command = ["gcloud", "storage", "stat", gcs_path, "--project", project_id]
    
    try:
        result = subprocess.run(
            command, 
            check=False, 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL
        )
        # 'gcloud storage stat' restituisce 0 se il file esiste, un valore diverso da 0 altrimenti.
        return result.returncode == 0
    except FileNotFoundError:
        logger.error("[GCS Checker] Comando 'gcloud storage' non trovato. Assicurarsi che Google Cloud SDK sia installato e nel PATH.")
        return False
    except Exception as e:
        logger.error(f"[GCS Checker] Si è verificato un errore imprevisto durante il check del file: {e}")
        return False

def test_gcs_connectivity(project_id: str, bucket_name: str) -> dict:
    """Testa la connettività e i permessi GCS.
    
    Args:
        project_id: ID del progetto Google Cloud
        bucket_name: Nome del bucket GCS
        
    Returns:
        dict: Report dello stato della connessione con dettagli
    """
    logger.info(f"[GCS Test] Verifica connettività per progetto '{project_id}' e bucket '{bucket_name}'...")
    
    results = {
        'success': False,
        'project_accessible': False,
        'bucket_accessible': False,
        'write_permissions': False,
        'errors': []
    }
    
    try:
        # Test 1: Verifica accesso al progetto
        logger.info("[GCS Test] Test 1: Verifica accesso al progetto...")
        project_test_cmd = ["gcloud", "config", "get-value", "project"]
        project_result = subprocess.run(project_test_cmd, capture_output=True, text=True, check=False)
        
        if project_result.returncode == 0:
            current_project = project_result.stdout.strip()
            logger.info(f"[GCS Test] Progetto corrente: {current_project}")
            results['project_accessible'] = True
        else:
            results['errors'].append("Impossibile accedere alle configurazioni del progetto Google Cloud")
            logger.error("[GCS Test] Errore accesso progetto")
            
    except FileNotFoundError:
        results['errors'].append("Comando 'gcloud' non trovato. Verificare l'installazione di Google Cloud SDK")
        logger.error("[GCS Test] gcloud CLI non trovato")
    except Exception as e:
        results['errors'].append(f"Errore durante il test del progetto: {e}")
        logger.error(f"[GCS Test] Errore test progetto: {e}")
    
    try:
        # Test 2: Verifica accesso al bucket
        logger.info("[GCS Test] Test 2: Verifica accesso al bucket...")
        bucket_test_cmd = ["gcloud", "storage", "ls", f"gs://{bucket_name}/", "--project", project_id]
        bucket_result = subprocess.run(bucket_test_cmd, capture_output=True, text=True, check=False)
        
        if bucket_result.returncode == 0:
            logger.info(f"[GCS Test] Bucket '{bucket_name}' accessibile")
            results['bucket_accessible'] = True
        else:
            error_msg = f"Bucket '{bucket_name}' non accessibile: {bucket_result.stderr.strip()}"
            results['errors'].append(error_msg)
            logger.error(f"[GCS Test] {error_msg}")
            
    except FileNotFoundError:
        results['errors'].append("Comando 'gcloud storage' non trovato. Verificare l'installazione di Google Cloud SDK")
        logger.error("[GCS Test] gcloud storage non trovato")
    except Exception as e:
        results['errors'].append(f"Errore durante il test del bucket: {e}")
        logger.error(f"[GCS Test] Errore test bucket: {e}")
    
    # Test 3: Verifica permessi di scrittura (solo se bucket accessibile)
    if results['bucket_accessible']:
        try:
            logger.info("[GCS Test] Test 3: Verifica permessi di scrittura...")
            import tempfile
            import time
            
            # Crea un file temporaneo di test
            test_content = f"Test connettività GCS - {time.time()}"
            with tempfile.NamedTemporaryFile(mode='w', suffix='.test', delete=False) as temp_file:
                temp_file.write(test_content)
                temp_file_path = temp_file.name
            
            try:
                # Tenta upload del file di test
                test_gcs_path = f"gs://{bucket_name}/test_connectivity_{int(time.time())}.txt"
                upload_success = upload_to_gcs(temp_file_path, test_gcs_path, project_id)
                
                if upload_success:
                    logger.info("[GCS Test] Permessi di scrittura verificati")
                    results['write_permissions'] = True
                    
                    # Pulizia: rimuovi il file di test
                    cleanup_cmd = ["gcloud", "storage", "rm", test_gcs_path, "--project", project_id]
                    subprocess.run(cleanup_cmd, capture_output=True, check=False)
                    logger.info("[GCS Test] File di test rimosso")
                else:
                    results['errors'].append("Permessi di scrittura insufficienti sul bucket")
                    logger.error("[GCS Test] Permessi di scrittura insufficienti")
                    
            finally:
                # Rimuovi il file temporaneo locale
                os.unlink(temp_file_path)
                
        except Exception as e:
            results['errors'].append(f"Errore durante il test dei permessi di scrittura: {e}")
            logger.error(f"[GCS Test] Errore test permessi: {e}")
    
    # Determina il successo complessivo
    results['success'] = (results['project_accessible'] and 
                         results['bucket_accessible'] and 
                         results['write_permissions'])
    
    if results['success']:
        logger.info("[GCS Test] ✅ Tutti i test di connettività superati")
    else:
        logger.warning("[GCS Test] ❌ Alcuni test di connettività falliti")
        for error in results['errors']:
            logger.warning(f"[GCS Test]   - {error}")
    
    return results
