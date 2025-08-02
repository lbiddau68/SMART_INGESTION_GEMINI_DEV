import csv
import json
import os
import logging
import pandas as pd
from datetime import datetime
from config import settings
from tabulate import tabulate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConformityAnalyzer:
    """
    Analizza la conformità dei dati rispetto alle specifiche SIF e genera metadati.
    
    IMPORTANTE: La generazione dei metadati DEVE sempre rispettare la struttura
    del template fornito (input_metadata.json). Non è consentito creare strutture
    personalizzate o modificare i campi del template.
    """

    def __init__(self, data_filepath: str, sif_data: dict, template_path: str, dataset_name: str, entity_name: str, entity_hive: str, partition_date: str = None):
        """Inizializza l'analizzatore."""
        if not os.path.exists(data_filepath):
            raise FileNotFoundError(f"File dati non trovato: {data_filepath}")
        
        self.data_filepath = data_filepath
        self.sif_data = sif_data
        self.template_path = template_path
        self.dataset_name = dataset_name
        self.partition_date = partition_date
        self.entity_name = entity_name.lower()
        self.entity_hive = entity_hive.lower()
        self.analysis_results = {}
        self.header_map = {}

    def analyze(self) -> tuple:
        """Esegue l'intero processo di analisi: conformità, statistiche, report e metadati."""
        try:
            data_header = self._read_data_header()
            if not data_header:
                return None, False

            # Standardizza i nomi dei campi SIF per il matching
            sif_fields_map = {self._standardize_field_name(field['NOME_CAMPO']): field for field in self.sif_data.get('fields', [])}
            if not sif_fields_map:
                logger.error("Nessun campo trovato nel dizionario SIF fornito.")
                return None, False

            logger.info("--- Avvio Controllo Conformità Header (Logica basata su Nomi) ---")
            # Standardizza gli header del file dati e crea una mappa per mantenere i nomi originali
            standardized_header = [self._standardize_field_name(h) for h in data_header]
            self.header_map = dict(zip(standardized_header, data_header)) # Mappa standard -> originale

            reordered_sif_fields, conformity_results = self._check_conformity_and_reorder(standardized_header, sif_fields_map)
            self.analysis_results.update(conformity_results)

            if reordered_sif_fields is None:
                logger.error("Analisi di conformità fallita. Impossibile procedere.")
                return None, False
            logger.info("--- Fine Controllo Conformità Header ---")

            quality_stats = self._analyze_data_quality()
            if not quality_stats:
                logger.error("Analisi della qualità dei dati fallita. Impossibile procedere.")
                return None, False
            self.analysis_results['quality_stats'] = quality_stats

            os.makedirs(settings.STATISTICS_DIR, exist_ok=True)
            self._generate_report(settings.STATISTICS_DIR)
            self._generate_statistics_file(quality_stats)

            os.makedirs(settings.METADATA_DIR, exist_ok=True)
            metadata_path = self._generate_metadata(
                output_dir=settings.METADATA_DIR,
                sif_fields_list=reordered_sif_fields,
                data_header=data_header,
                null_counts=quality_stats['null_counts']
            )
            if not metadata_path:
                logger.error("Generazione dei metadati fallita.")
                return None, False

            logger.info("Analisi, generazione metadati e report completata con successo.")
            conformity_ok = self.analysis_results.get('percentage', 0) == 100
            return metadata_path, conformity_ok

        except Exception as e:
            logger.error(f"Errore critico durante l'analisi: {e}", exc_info=True)
            return None, False

    def _read_data_header(self) -> list:
        """Legge l'header da un file CSV."""
        try:
            encodings_to_try = [settings.DEFAULT_ENCODING] + settings.FALLBACK_ENCODINGS
            for encoding in encodings_to_try:
                try:
                    with open(self.data_filepath, 'r', encoding=encoding, newline='') as f:
                        reader = csv.reader(f, delimiter=settings.DEFAULT_SEPARATOR)
                        raw_headers = next(reader)
                        # Normalizza gli header del CSV usando la stessa logica dei campi SIF
                        normalized_headers = [self._standardize_field_name(h) for h in raw_headers]
                        logger.info(f"Header CSV letti e normalizzati per l'analisi: {normalized_headers}")
                        return normalized_headers
                except (UnicodeDecodeError, StopIteration, csv.Error) as e:
                    logger.error(f"Impossibile leggere gli header dal file CSV '{self.data_filepath}' con separatore '{settings.DEFAULT_SEPARATOR}' ed encoding '{encoding}'. Errore: {e}")
                    continue
            logger.error(f"Impossibile leggere l'header del file {self.data_filepath} con le codifiche disponibili.")
            return []
        except Exception as e:
            logger.error(f"Errore durante la lettura dell'header: {e}")
            return []

    def _standardize_field_name(self, field_name: str) -> str:
        """Converte un nome di campo in formato standard: minuscolo, underscore, e max 32 caratteri."""
        if not isinstance(field_name, str):
            return ""
        
        # 1. Standardizzazione base (minuscolo, underscore)
        standardized_name = field_name.lower().replace(' ', '_').replace('-', '_').replace('\xa0', '_')

        # 2. Vincolo di lunghezza (max 32 caratteri)
        if len(standardized_name) > 32:
            truncated_name = standardized_name[:32]
            # Cerca l'ultimo underscore per non tagliare una parola a metà
            last_underscore = truncated_name.rfind('_')
            if last_underscore > 0:
                # Tronca all'ultima parola completa
                final_name = truncated_name[:last_underscore]
            else:
                # Se non ci sono underscore, tronca forzatamente
                final_name = truncated_name
            
            logger.warning(f"Il nome del campo '{standardized_name}' supera i 32 caratteri. Troncato a '{final_name}'.")
            return final_name
        
        return standardized_name

    def _check_conformity_and_reorder(self, standardized_data_header: list, sif_fields_map: dict) -> tuple:
        """Confronta i campi per nome, riordina le specifiche SIF e restituisce i risultati."""
        data_fields_set = set(standardized_data_header)
        sif_fields_set = set(sif_fields_map.keys())

        common_fields = data_fields_set.intersection(sif_fields_set)
        missing_in_data = sif_fields_set - data_fields_set
        extra_in_data = data_fields_set - sif_fields_set

        # Escludi 'partition_date' dal controllo di conformità, poiché è un metadato
        # e non una colonna fisica nel file di dati.
        if 'partition_date' in missing_in_data:
            logger.info("Ignorando 'partition_date' dal controllo di conformità dell'header.")
            missing_in_data.remove('partition_date')

        conformity_percentage = (len(common_fields) / len(sif_fields_set)) * 100 if sif_fields_set else 100

        analysis_results = {
            'total_data_fields': len(data_fields_set),
            'total_sif_fields': len(sif_fields_set),
            'common_fields': len(common_fields),
            'missing_in_data': list(missing_in_data),
            'extra_in_data': list(extra_in_data),
            'percentage': conformity_percentage
        }

        if missing_in_data:
            logger.error(f"Errore Critico: {len(missing_in_data)} campi SIF obbligatori non trovati nel file dati: {list(missing_in_data)}")
            return None, analysis_results

        if extra_in_data:
            logger.warning(f"Attenzione: {len(extra_in_data)} campi extra trovati nel file dati che non sono nel SIF: {list(extra_in_data)}")

        reordered_list = []
        for field_name in standardized_data_header:
            field_spec = sif_fields_map.get(field_name.lower())
            if field_spec:
                reordered_list.append(field_spec)
        
        original_sif_order = [field['NOME_CAMPO'].lower() for field in self.sif_data.get('fields', [])]
        reordered_sif_names = [field['NOME_CAMPO'].lower() for field in reordered_list]
        
        if original_sif_order != reordered_sif_names:
            logger.warning("L'ordine dei campi nel file dati differisce da quello del SIF. I metadati saranno generati seguendo l'ordine del file dati.")

        return reordered_list, analysis_results

    def _generate_report(self, output_dir: str):
        """Genera un file di testo con i risultati dell'analisi."""
        base_filename = os.path.splitext(os.path.basename(self.data_filepath))[0]
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        report_filename = f"{base_filename}_conformity_report_{timestamp}.txt"
        report_path = os.path.join(output_dir, report_filename)

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("RAPPORTO DI CONFORMITÀ E ANALISI\n")
            f.write(f"File: {os.path.basename(self.data_filepath)}\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("--- Conformità Strutturale ---\n")
            f.write(f"Conformità Header: {self.analysis_results.get('percentage', 0):.2f}%\n")
            f.write(f"Campi Corrispondenti: {self.analysis_results.get('common_fields', 0)}/{self.analysis_results.get('total_sif_fields', 0)}\n")
            f.write(f"Campi SIF Mancanti: {list(self.analysis_results.get('missing_in_data', []))}\n")
            f.write(f"Campi Extra nel File: {list(self.analysis_results.get('extra_in_data', []))}\n\n")
            f.write("--- Qualità Dati ---\n")
            quality_stats = self.analysis_results.get('quality_stats', {})
            f.write(f"Righe Totali: {quality_stats.get('total_rows', 'N/A')}\n")
            f.write("Valori Nulli per Colonna:\n")
            if quality_stats.get('null_counts'):
                for col, count in quality_stats['null_counts'].items():
                    f.write(f"  - {col}: {count}\n")

    def _generate_statistics_file(self, file_stats: dict):
        """Salva le statistiche generali del file in un file JSON dedicato."""
        base_filename = os.path.splitext(os.path.basename(self.data_filepath))[0]
        stats_filename = f"{base_filename}_statistics.json"
        stats_path = os.path.join(settings.STATISTICS_DIR, stats_filename)
        try:
            with open(stats_path, 'w', encoding='utf-8') as f:
                json.dump(file_stats, f, indent=4)
        except Exception as e:
            logger.error(f"Errore durante il salvataggio del file di statistiche: {e}")

    def _generate_metadata(self, output_dir: str, sif_fields_list: list, data_header: list, null_counts: dict) -> str:
        """
        Genera il file di metadati JSON basandosi sulla lista di campi SIF ordinata.
        
        IMPORTANTE: Questo metodo DEVE sempre rispettare la struttura del template fornito.
        Non è consentito creare strutture personalizzate o modificare i campi del template.
        La sezione 'detailcat' deve mantenere tutti i campi previsti dal template.
        """
        metadata_filename = f"{self.entity_hive}.metadata.json"
        metadata_path = os.path.join(output_dir, metadata_filename)

        try:
            with open(self.template_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        except FileNotFoundError:
            logger.error(f"Template non trovato: {self.template_path}")
            raise

        # Aggiorna i campi base del metadata seguendo le istruzioni operative
        # REGOLA: entity_logica SEMPRE in minuscolo
        metadata['entity_logica'] = self.entity_hive.lower()
        
        # REGOLA: entity_name deve essere il nome del file CSV senza suffisso data YYYYMMDD
        # Es. non infratel_map_20250127.csv ma infratel_map.csv
        base_filename = os.path.splitext(os.path.basename(self.data_filepath))[0]
        # Rimuovi suffisso data se presente (pattern _YYYYMMDD)
        import re
        clean_filename = re.sub(r'_\d{8}$', '', base_filename)
        metadata['entity_name'] = f"{clean_filename.lower()}.csv"
        
        # Aggiorna i campi mastercat secondo le istruzioni
        metadata['mastercat']['path_hdfs'] = self.entity_hive.lower()
        metadata['mastercat']['entity_hive'] = self.entity_hive.lower()
        metadata['mastercat']['path_hive'] = f"/apps/hive/warehouse/bq_edlgcp_smart.db/{self.entity_hive.lower()}"
        
        # REGOLA: dataset_bigquery deve essere placeholder o richiedere input manuale
        if self.dataset_name and self.dataset_name != "NOME_DATASET_BIGQUERY_DA_INSERIRE":
            metadata['mastercat']['dataset_bigquery'] = self.dataset_name
        else:
            metadata['mastercat']['dataset_bigquery'] = "NOME_DATASET_BIGQUERY_DA_INSERIRE"
        
        # REGOLA: separatore CSV deve essere ";" come da istruzioni
        metadata['mastercat']['separatore'] = ';'
        metadata['mastercat']['head'] = 'Y'
        
        # REGOLA: semaforo basato sul nome pulito del file
        metadata['mastercat']['semaforo'] = f"{clean_filename.lower()}.ok"

        # CRITICO: Rispetta la struttura del template per 'detailcat'
        # Non sovrascrivere con una struttura personalizzata!

        # REGOLA: Escludi 'partition_date' dalla lista dei campi in detailcat,
        # perché è un metadato a livello di file, non una colonna fisica.
        sif_fields_list_filtered = [f for f in sif_fields_list if f.get('NOME_CAMPO', '').lower() != 'partition_date']
        logger.info(f"Trovati {len(sif_fields_list)} campi SIF, ridotti a {len(sif_fields_list_filtered)} dopo aver escluso 'partition_date'.")

        metadata['detailcat'] = []
        header_map = {h.lower(): h for h in data_header}

        # Mappa i tipi SIF ai tipi del template
        def map_sif_type_to_template(sif_type):
            """Mappa i tipi SIF ai formati previsti dal template."""
            type_mapping = {
                'STRING': ('VARCHAR(255)', 'STRING'),
                'INTEGER': ('NUMBER', 'INTEGER'),
                'FLOAT': ('NUMBER', 'FLOAT64'),  # Corretto: usa FLOAT64 per BigQuery
                'TIMESTAMP': ('TIMESTAMP', 'TIMESTAMP'),
                'DATE': ('DATE', 'DATE'),
                'BOOLEAN': ('VARCHAR(1)', 'BOOLEAN')
            }
            return type_mapping.get(sif_type, ('VARCHAR(255)', 'STRING'))

        for sif_spec in sif_fields_list_filtered:
            # Usa la mappa per trovare il nome originale dell'header, necessario per il conteggio dei nulli
            standardized_name = self._standardize_field_name(sif_spec['NOME_CAMPO'])
            original_field_name = self.header_map.get(standardized_name)
            if not original_field_name:
                continue

            # Mappa i tipi correttamente
            data_type_o, data_type_d = map_sif_type_to_template(sif_spec['TIPO'])
            
            # RISPETTA LA STRUTTURA DEL TEMPLATE E LE ISTRUZIONI OPERATIVE
            field_info = {
                # REGOLA: column_name SEMPRE in minuscolo
                'column_name': sif_spec['NOME_CAMPO'].lower(),
                'primary_key': None,
                'table_reference': None,
                'nullo': null_counts.get(original_field_name, 0),
                'data_type_o': data_type_o,
                'data_type_d': data_type_d,
                # REGOLA: functional_name = descrizione funzionale da specifiche
                'functional_name': sif_spec.get('DESCRIZIONE', ''),
                'data_tecnica': None,
                'data_business': None,
                'lung_campo': sif_spec.get('LUNGHEZZA'),
                'source_cripted': None,
                'class_type': None,
                'mask_type': None,
                'data_trasformation': None,
                'data_type_o_format': None,
                'consenso': None,
                'consenso_sql': None,
                'concat_numero': None,
                'column_hide': None,
                'column_name_source': None,
                'repartition_date': None,
                'anonim': None,
                'consenso_gp': None,
                # REGOLA: data_type_cloud = tipo dato dal documento specifiche
                'data_type_cloud': sif_spec['TIPO']  # Usa il tipo originale dalla SIF
            }
            metadata['detailcat'].append(field_info)

        try:
            # Genera il file .metadata.json principale
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=4)
            logger.info(f"File di metadati salvato rispettando la struttura del template: {metadata_path}")
            
            # REQUISITO CRITICO: Genera anche il file .metadata.accepted.json
            # Questo file agisce come "semaforo" di autorizzazione per le pipeline
            accepted_filename = f"{self.entity_hive}.metadata.accepted.json"
            accepted_path = os.path.join(output_dir, accepted_filename)
            
            with open(accepted_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=4)
            logger.info(f"File di autorizzazione generato: {accepted_path}")
            
        except Exception as e:
            logger.error(f"Errore scrittura metadati: {e}")
            raise

        self._log_metadata_compliance_report(metadata)
        return metadata_path

    def _log_metadata_compliance_report(self, metadata: dict):
        """Genera una tabella di conformità dei metadati e la logga."""
        logger.info("--- Inizio Report Conformità Metadati Generati ---")
        expected_semaforo = f"{os.path.splitext(os.path.basename(self.data_filepath))[0]}.ok"

        # Controllo per campi FLOAT che devono essere FLOAT64
        float_validation = self._validate_float64_types(metadata)
        
        checks = [
            ['entity_logica', self.entity_hive, metadata.get('entity_logica'), '✅' if metadata.get('entity_logica') == self.entity_hive else '❌'],
            ['entity_name', self.entity_name, metadata.get('entity_name'), '✅' if metadata.get('entity_name') == self.entity_name else '❌'],
            ['mastercat.path_hdfs', self.entity_hive, metadata.get('mastercat', {}).get('path_hdfs'), '✅' if metadata.get('mastercat', {}).get('path_hdfs') == self.entity_hive else '❌'],
            ['mastercat.entity_hive', self.entity_hive, metadata.get('mastercat', {}).get('entity_hive'), '✅' if metadata.get('mastercat', {}).get('entity_hive') == self.entity_hive else '❌'],
            ['mastercat.dataset_bigquery', self.dataset_name, metadata.get('mastercat', {}).get('dataset_bigquery'), '✅' if metadata.get('mastercat', {}).get('dataset_bigquery') == self.dataset_name else '❌'],
            ['mastercat.separatore', ';', metadata.get('mastercat', {}).get('separatore'), '✅' if metadata.get('mastercat', {}).get('separatore') == ';' else '❌'],
            ['mastercat.head', 'Y', metadata.get('mastercat', {}).get('head'), '✅' if metadata.get('mastercat', {}).get('head') == 'Y' else '❌'],
            ['mastercat.semaforo', expected_semaforo, metadata.get('mastercat', {}).get('semaforo'), '✅' if metadata.get('mastercat', {}).get('semaforo') == expected_semaforo else '❌'],
            ['Tipi FLOAT64', 'Tutti i campi FLOAT devono essere FLOAT64', f"{float_validation['valid_count']}/{float_validation['total_count']} corretti", '✅' if float_validation['all_valid'] else '❌'],
        ]

        headers = ["Campo di Metadati", "Regola/Valore Atteso", "Valore Generato", "Esito"]
        table = tabulate(checks, headers=headers, tablefmt='grid')
        
        for line in table.split('\n'):
            logger.info(line)
        
        logger.info("--- Fine Report Conformità Metadati Generati ---")
        
        # Log dettagliato per campi FLOAT non conformi
        if not float_validation['all_valid']:
            logger.warning("⚠️ ATTENZIONE: Trovati campi con tipo FLOAT invece di FLOAT64:")
            for field_name in float_validation['invalid_fields']:
                logger.warning(f"   - Campo '{field_name}' usa FLOAT invece di FLOAT64")
            logger.warning("   Questi campi devono essere corretti per la compatibilità con BigQuery.")

    def _validate_float64_types(self, metadata: dict) -> dict:
        """Valida che tutti i campi di tipo FLOAT utilizzino FLOAT64 invece di FLOAT.
        
        Args:
            metadata: Dizionario dei metadati da validare
            
        Returns:
            dict: Report di validazione con conteggi e campi non conformi
        """
        invalid_fields = []
        total_float_fields = 0
        
        # Controlla tutti i campi nella sezione detailcat
        detailcat = metadata.get('detailcat', [])
        
        for field in detailcat:
            # Controlla i campi data_type_cloud e data_type_d per tipi FLOAT
            data_type_cloud = field.get('data_type_cloud', '')
            data_type_d = field.get('data_type_d', '')
            field_name = field.get('column_name', 'campo_sconosciuto')
            
            # Se il campo è di tipo FLOAT, conta e verifica se è FLOAT64
            if 'FLOAT' in data_type_cloud or 'FLOAT' in data_type_d:
                total_float_fields += 1
                
                # Verifica se usa FLOAT invece di FLOAT64
                if (data_type_cloud == 'FLOAT' or data_type_d == 'FLOAT'):
                    invalid_fields.append(field_name)
        
        valid_count = total_float_fields - len(invalid_fields)
        all_valid = len(invalid_fields) == 0
        
        return {
            'all_valid': all_valid,
            'total_count': total_float_fields,
            'valid_count': valid_count,
            'invalid_fields': invalid_fields
        }

    def _analyze_data_quality(self) -> dict:
        """Legge l'intero file di dati per calcolare le statistiche di qualità."""
        try:
            logger.info(f"Avvio analisi qualità dati per il file: {self.data_filepath}")
            encodings_to_try = [settings.DEFAULT_ENCODING] + settings.FALLBACK_ENCODINGS
            df = None
            for encoding in encodings_to_try:
                try:
                    df = pd.read_csv(self.data_filepath, sep=settings.DEFAULT_SEPARATOR, encoding=encoding, low_memory=False, na_values=['', 'NA', 'N/A'])
                    if encoding != settings.DEFAULT_ENCODING:
                        logger.warning(f"File letto con codifica di fallback '{encoding}'.")
                    break
                except UnicodeDecodeError:
                    continue
                except Exception as e:
                    logger.error(f"Errore lettura file {self.data_filepath} con {encoding}: {e}")
                    raise

            if df is None:
                logger.error(f"Impossibile leggere il file {self.data_filepath} con le codifiche disponibili.")
                raise UnicodeDecodeError(f"Tutte le codifiche hanno fallito per {self.data_filepath}")

            record_count = len(df)
            null_counts = df.isnull().sum().to_dict()
            
            for col, count in null_counts.items():
                null_counts[col] = int(count)

            logger.info(f"Analisi qualità completata: {record_count} righe trovate.")
            return {
                'total_rows': record_count,
                'null_counts': null_counts
            }
        except Exception as e:
            logger.error(f"Errore analisi statistica del file {self.data_filepath}: {e}", exc_info=True)
            return {}
