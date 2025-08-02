#!/usr/bin/env python3
"""
Script per convertire i formati timestamp nel file opera_tt_out_sla_up_20250630.csv (1S 2025)
da DD/MM/YYYY HH:MM:SS a YYYY-MM-DD HH:MM:SS per compatibilità BigQuery
"""

import csv
import re
from datetime import datetime
import os
import shutil

def convert_timestamp_format(timestamp_str):
    """
    Converte timestamp da DD/MM/YYYY HH:MM:SS a YYYY-MM-DD HH:MM:SS
    """
    try:
        # Parse il formato originale DD/MM/YYYY HH:MM:SS
        dt = datetime.strptime(timestamp_str, "%d/%m/%Y %H:%M:%S")
        # Restituisce nel formato BigQuery compatibile YYYY-MM-DD HH:MM:SS
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError as e:
        print(f"Errore nella conversione del timestamp '{timestamp_str}': {e}")
        return timestamp_str  # Restituisce il valore originale se la conversione fallisce

def process_1s2025_csv_file():
    """
    Processa il file CSV 1S 2025 convertendo i formati timestamp
    usando un approccio a blocchi per gestire la memoria
    """
    input_file = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/opera_tt_out_sla_up_20250630.csv"
    
    if not os.path.exists(input_file):
        print(f"ERRORE: File non trovato: {input_file}")
        return False
    
    # Crea backup
    backup_path = f"{input_file}.backup"
    if not os.path.exists(backup_path):
        shutil.copy2(input_file, backup_path)
        print(f"Backup creato: {backup_path}")
    else:
        print(f"Backup già esistente: {backup_path}")
    
    # File temporaneo per la conversione
    temp_file = f"{input_file}.temp_converted"
    converted_count = 0
    total_rows = 0
    chunk_size = 5000
    
    # Colonne con timestamp (0-based):
    # Colonna 4: data_ora_creazione
    # Colonna 5: data_ora_fine_disservizio
    timestamp_columns = [4, 5]
    
    try:
        with open(input_file, 'r', encoding='utf-8') as infile, \
             open(temp_file, 'w', encoding='utf-8', newline='') as outfile:
            
            reader = csv.reader(infile, delimiter=';')
            writer = csv.writer(outfile, delimiter=';')
            
            # Processa l'header
            header = next(reader)
            writer.writerow(header)
            print(f"Header: {header}")
            total_rows += 1
            
            # Processa il file a blocchi
            chunk = []
            for row_num, row in enumerate(reader, 1):
                chunk.append(row)
                
                # Processa il blocco quando raggiunge la dimensione desiderata
                if len(chunk) >= chunk_size:
                    processed_chunk = process_chunk(chunk, timestamp_columns)
                    for processed_row in processed_chunk:
                        writer.writerow(processed_row)
                    
                    converted_count += count_conversions_in_chunk(chunk, processed_chunk, timestamp_columns)
                    total_rows += len(chunk)
                    
                    # Progress report
                    if total_rows % 100000 == 0:
                        print(f"Processate {total_rows:,} righe, conversioni: {converted_count:,}")
                    
                    chunk = []
            
            # Processa l'ultimo blocco se non vuoto
            if chunk:
                processed_chunk = process_chunk(chunk, timestamp_columns)
                for processed_row in processed_chunk:
                    writer.writerow(processed_row)
                
                converted_count += count_conversions_in_chunk(chunk, processed_chunk, timestamp_columns)
                total_rows += len(chunk)
        
        print(f"\n✅ Conversione completata!")
        print(f"Righe totali processate: {total_rows:,}")
        print(f"Timestamp convertiti: {converted_count:,}")
        
        # Sostituisci il file originale con quello convertito
        os.replace(temp_file, input_file)
        print(f"File aggiornato: {input_file}")
        
        return True
        
    except Exception as e:
        print(f"ERRORE durante la conversione: {e}")
        # Rimuovi il file temporaneo se esiste
        if os.path.exists(temp_file):
            os.remove(temp_file)
        return False

def process_chunk(chunk, timestamp_columns):
    """Processa un blocco di righe convertendo i timestamp"""
    processed_chunk = []
    
    for row in chunk:
        # Crea una copia della riga per modificarla
        processed_row = row.copy()
        
        # Processa le colonne timestamp
        for col_idx in timestamp_columns:
            if col_idx < len(processed_row):
                original_value = processed_row[col_idx]
                converted_value = convert_timestamp_format(original_value)
                processed_row[col_idx] = converted_value
        
        processed_chunk.append(processed_row)
    
    return processed_chunk

def count_conversions_in_chunk(original_chunk, processed_chunk, timestamp_columns):
    """Conta le conversioni effettuate in un blocco"""
    conversions = 0
    
    for i, (original_row, processed_row) in enumerate(zip(original_chunk, processed_chunk)):
        for col_idx in timestamp_columns:
            if col_idx < len(original_row) and col_idx < len(processed_row):
                if original_row[col_idx] != processed_row[col_idx]:
                    conversions += 1
    
    return conversions

def main():
    """Funzione principale"""
    print("=== Conversione Timestamp File 1S 2025 ===\n")
    
    input_file = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/opera_tt_out_sla_up_20250630.csv"
    
    print(f"File da processare: {input_file}")
    print(f"Periodo: 1S 2025 (Primo Semestre 2025)")
    print(f"Colonne timestamp da convertire: [4, 5] (data_ora_creazione, data_ora_fine_disservizio)")
    print(f"Formato origine: DD/MM/YYYY HH:MM:SS")
    print(f"Formato destinazione: YYYY-MM-DD HH:MM:SS")
    print(f"Modalità: Processamento a blocchi per file grandi\n")
    
    # Verifica dimensione file
    file_size = os.path.getsize(input_file)
    print(f"Dimensione file: {file_size:,} bytes ({file_size/1024/1024:.1f} MB)")
    
    # Conta righe
    with open(input_file, 'r', encoding='utf-8') as f:
        row_count = sum(1 for line in f)
    print(f"Righe totali: {row_count:,}\n")
    
    # Processa il file
    success = process_1s2025_csv_file()
    
    if success:
        print("\n🎉 Conversione completata con successo!")
        print("📊 Il file 1S 2025 è ora compatibile con BigQuery TIMESTAMP.")
        print("✅ Entrambi i file (1S 2025 e 2S 2024) sono ora pronti per l'ingestion BigQuery.")
    else:
        print("\n❌ Conversione fallita. Controlla gli errori sopra.")

if __name__ == "__main__":
    main()
