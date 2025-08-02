#!/usr/bin/env python3
"""
Script ad hoc per convertire i formati timestamp nei file CSV
da DD/MM/YYYY HH:MM:SS a YYYY-MM-DD HH:MM:SS per compatibilità BigQuery
"""

import csv
import re
from datetime import datetime
import os
import shutil

def backup_file(filepath):
    """Crea un backup del file originale"""
    backup_path = f"{filepath}.backup"
    shutil.copy2(filepath, backup_path)
    print(f"Backup creato: {backup_path}")
    return backup_path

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

def process_csv_file(input_file, timestamp_columns):
    """
    Processa un file CSV convertendo i formati timestamp nelle colonne specificate
    
    Args:
        input_file (str): Percorso del file CSV da processare
        timestamp_columns (list): Lista degli indici delle colonne con timestamp (0-based)
    """
    if not os.path.exists(input_file):
        print(f"ERRORE: File non trovato: {input_file}")
        return False
    
    # Crea backup
    backup_path = backup_file(input_file)
    
    # Leggi e processa il file
    temp_file = f"{input_file}.temp"
    converted_count = 0
    
    try:
        with open(input_file, 'r', encoding='utf-8') as infile, \
             open(temp_file, 'w', encoding='utf-8', newline='') as outfile:
            
            reader = csv.reader(infile, delimiter=';')
            writer = csv.writer(outfile, delimiter=';')
            
            for row_num, row in enumerate(reader):
                if row_num == 0:
                    # Header - copia senza modifiche
                    writer.writerow(row)
                    print(f"Header: {row}")
                    continue
                
                # Processa le colonne timestamp
                for col_idx in timestamp_columns:
                    if col_idx < len(row):
                        original_value = row[col_idx]
                        converted_value = convert_timestamp_format(original_value)
                        
                        if original_value != converted_value:
                            row[col_idx] = converted_value
                            converted_count += 1
                            
                            if row_num <= 5:  # Mostra i primi 5 esempi
                                print(f"Riga {row_num}, Colonna {col_idx}: '{original_value}' -> '{converted_value}'")
                
                writer.writerow(row)
        
        # Sostituisci il file originale con quello convertito
        os.replace(temp_file, input_file)
        
        print(f"\n✅ Conversione completata!")
        print(f"File processato: {input_file}")
        print(f"Timestamp convertiti: {converted_count}")
        print(f"Backup disponibile: {backup_path}")
        
        return True
        
    except Exception as e:
        print(f"ERRORE durante la conversione: {e}")
        # Rimuovi il file temporaneo se esiste
        if os.path.exists(temp_file):
            os.remove(temp_file)
        return False

def main():
    """Funzione principale"""
    print("=== Conversione Formati Timestamp per BigQuery ===\n")
    
    # File da processare
    csv_file = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/opera_tt_out_sla_up_20250630.csv"
    
    # Colonne con timestamp (0-based):
    # Colonna 4: data_ora_creazione
    # Colonna 5: data_ora_fine_disservizio
    timestamp_columns = [4, 5]
    
    print(f"File da processare: {csv_file}")
    print(f"Colonne timestamp da convertire: {timestamp_columns}")
    print(f"Formato origine: DD/MM/YYYY HH:MM:SS")
    print(f"Formato destinazione: YYYY-MM-DD HH:MM:SS\n")
    
    # Processa il file
    success = process_csv_file(csv_file, timestamp_columns)
    
    if success:
        print("\n🎉 Conversione completata con successo!")
        print("Il file è ora compatibile con BigQuery TIMESTAMP.")
    else:
        print("\n❌ Conversione fallita. Controlla gli errori sopra.")

if __name__ == "__main__":
    main()
