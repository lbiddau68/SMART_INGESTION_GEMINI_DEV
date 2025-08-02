#!/usr/bin/env python3
"""
Modulo per l'elaborazione avanzata di file CSV.
Contiene funzionalità per unione, conversione timestamp e analisi statistiche.
"""

import os
import csv
import shutil
import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

class CSVProcessor:
    """Classe per l'elaborazione avanzata di file CSV."""
    
    def __init__(self):
        self.supported_encodings = ['utf-8', 'latin-1', 'cp1252']
    
    def merge_csv_files(self, file_paths: List[str], output_path: str, 
                       verify_headers: bool = True) -> Dict[str, any]:
        """
        Unisce più file CSV in un singolo file.
        
        Args:
            file_paths: Lista dei percorsi dei file CSV da unire
            output_path: Percorso del file di output
            verify_headers: Se True, verifica che tutti i file abbiano lo stesso header
            
        Returns:
            Dict con statistiche dell'operazione
        """
        logger.info(f"Inizio unione di {len(file_paths)} file CSV")
        
        if not file_paths:
            raise ValueError("Lista file vuota")
        
        # Verifica esistenza file
        for file_path in file_paths:
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File non trovato: {file_path}")
        
        stats = {
            'input_files': len(file_paths),
            'total_rows': 0,
            'output_file': output_path,
            'success': False,
            'file_stats': []
        }
        
        try:
            # Analizza i file di input
            headers = []
            for file_path in file_paths:
                with open(file_path, 'r', encoding='utf-8') as f:
                    header = f.readline().strip()
                    headers.append(header)
                    
                    # Conta righe
                    row_count = sum(1 for line in f) + 1  # +1 per l'header
                    file_size = os.path.getsize(file_path)
                    
                    stats['file_stats'].append({
                        'file': os.path.basename(file_path),
                        'rows': row_count,
                        'size_mb': round(file_size / 1024 / 1024, 1)
                    })
            
            # Verifica compatibilità header
            if verify_headers and not all(h == headers[0] for h in headers):
                raise ValueError("Gli header dei file non sono compatibili")
            
            # Procedi con l'unione
            with open(output_path, 'w', encoding='utf-8') as outfile:
                # Scrivi header dal primo file
                outfile.write(headers[0] + '\n')
                stats['total_rows'] += 1
                
                # Aggiungi contenuto di tutti i file (senza header)
                for i, file_path in enumerate(file_paths):
                    with open(file_path, 'r', encoding='utf-8') as infile:
                        next(infile)  # Salta header
                        for line in infile:
                            outfile.write(line)
                            stats['total_rows'] += 1
            
            stats['success'] = True
            logger.info(f"Unione completata: {stats['total_rows']} righe totali")
            
        except Exception as e:
            logger.error(f"Errore durante l'unione: {e}")
            stats['error'] = str(e)
            raise
        
        return stats
    
    def convert_timestamps(self, file_path: str, timestamp_columns: List[int],
                          source_format: str = "%d/%m/%Y %H:%M:%S",
                          target_format: str = "%Y-%m-%d %H:%M:%S",
                          chunk_size: int = 5000) -> Dict[str, any]:
        """
        Converte i formati timestamp in un file CSV.
        
        Args:
            file_path: Percorso del file CSV
            timestamp_columns: Lista degli indici delle colonne con timestamp (0-based)
            source_format: Formato timestamp sorgente
            target_format: Formato timestamp destinazione
            chunk_size: Dimensione blocchi per processamento
            
        Returns:
            Dict con statistiche della conversione
        """
        logger.info(f"Inizio conversione timestamp per {file_path}")
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File non trovato: {file_path}")
        
        # Crea backup
        backup_path = f"{file_path}.backup"
        if not os.path.exists(backup_path):
            shutil.copy2(file_path, backup_path)
            logger.info(f"Backup creato: {backup_path}")
        
        stats = {
            'file': file_path,
            'total_rows': 0,
            'converted_timestamps': 0,
            'success': False,
            'backup_created': backup_path
        }
        
        temp_file = f"{file_path}.temp_converted"
        
        try:
            with open(file_path, 'r', encoding='utf-8') as infile, \
                 open(temp_file, 'w', encoding='utf-8', newline='') as outfile:
                
                reader = csv.reader(infile, delimiter=';')
                writer = csv.writer(outfile, delimiter=';')
                
                # Processa header
                header = next(reader)
                writer.writerow(header)
                stats['total_rows'] += 1
                
                # Processa file a blocchi
                chunk = []
                for row in reader:
                    chunk.append(row)
                    
                    if len(chunk) >= chunk_size:
                        processed_chunk, conversions = self._process_timestamp_chunk(
                            chunk, timestamp_columns, source_format, target_format
                        )
                        
                        for processed_row in processed_chunk:
                            writer.writerow(processed_row)
                        
                        stats['total_rows'] += len(chunk)
                        stats['converted_timestamps'] += conversions
                        
                        # Progress report
                        if stats['total_rows'] % 100000 == 0:
                            logger.info(f"Processate {stats['total_rows']:,} righe")
                        
                        chunk = []
                
                # Processa ultimo blocco
                if chunk:
                    processed_chunk, conversions = self._process_timestamp_chunk(
                        chunk, timestamp_columns, source_format, target_format
                    )
                    
                    for processed_row in processed_chunk:
                        writer.writerow(processed_row)
                    
                    stats['total_rows'] += len(chunk)
                    stats['converted_timestamps'] += conversions
            
            # Sostituisci file originale
            os.replace(temp_file, file_path)
            stats['success'] = True
            
            logger.info(f"Conversione completata: {stats['converted_timestamps']} timestamp convertiti")
            
        except Exception as e:
            logger.error(f"Errore durante la conversione: {e}")
            if os.path.exists(temp_file):
                os.remove(temp_file)
            stats['error'] = str(e)
            raise
        
        return stats
    
    def _process_timestamp_chunk(self, chunk: List[List[str]], 
                                timestamp_columns: List[int],
                                source_format: str, target_format: str) -> Tuple[List[List[str]], int]:
        """Processa un blocco di righe convertendo i timestamp."""
        processed_chunk = []
        conversions = 0
        
        for row in chunk:
            processed_row = row.copy()
            
            for col_idx in timestamp_columns:
                if col_idx < len(processed_row):
                    original_value = processed_row[col_idx]
                    try:
                        dt = datetime.strptime(original_value, source_format)
                        converted_value = dt.strftime(target_format)
                        processed_row[col_idx] = converted_value
                        conversions += 1
                    except ValueError:
                        # Mantieni valore originale se conversione fallisce
                        pass
            
            processed_chunk.append(processed_row)
        
        return processed_chunk, conversions
    
    def analyze_csv_coherence(self, directory_files: List[str], 
                             complete_file: str) -> Dict[str, any]:
        """
        Analizza la coerenza tra file di una directory e un file completo.
        
        Args:
            directory_files: Lista dei file CSV della directory
            complete_file: Percorso del file completo da confrontare
            
        Returns:
            Dict con statistiche di coerenza
        """
        logger.info("Inizio analisi coerenza CSV")
        
        stats = {
            'directory_files': [],
            'complete_file': {},
            'coherence': {},
            'success': False
        }
        
        try:
            # Analizza file directory
            total_dir_rows = 0
            for file_path in directory_files:
                with open(file_path, 'r', encoding='utf-8') as f:
                    row_count = sum(1 for line in f)
                    file_size = os.path.getsize(file_path)
                    
                    file_stats = {
                        'file': os.path.basename(file_path),
                        'rows': row_count,
                        'size_mb': round(file_size / 1024 / 1024, 1)
                    }
                    stats['directory_files'].append(file_stats)
                    
                    # Sottrai header tranne per il primo file
                    if file_path != directory_files[0]:
                        total_dir_rows += (row_count - 1)
                    else:
                        total_dir_rows += row_count
            
            # Analizza file completo
            with open(complete_file, 'r', encoding='utf-8') as f:
                complete_rows = sum(1 for line in f)
                complete_size = os.path.getsize(complete_file)
            
            stats['complete_file'] = {
                'file': os.path.basename(complete_file),
                'rows': complete_rows,
                'size_mb': round(complete_size / 1024 / 1024, 1)
            }
            
            # Calcola coerenza
            difference = complete_rows - total_dir_rows
            percentage = (difference / total_dir_rows * 100) if total_dir_rows > 0 else 0
            
            stats['coherence'] = {
                'directory_total_rows': total_dir_rows,
                'complete_file_rows': complete_rows,
                'difference': difference,
                'percentage_difference': round(percentage, 2),
                'is_coherent': abs(difference) <= 2  # Tolleranza di 2 righe
            }
            
            stats['success'] = True
            logger.info(f"Analisi completata: differenza {difference} righe ({percentage:.2f}%)")
            
        except Exception as e:
            logger.error(f"Errore durante l'analisi: {e}")
            stats['error'] = str(e)
            raise
        
        return stats
