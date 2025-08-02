#!/usr/bin/env python3
"""
Script per unire correttamente i file CSV della directory 1S2025_FTTH
e creare il file opera_tt_out_sla_up_20241231.csv con il conteggio corretto
"""

import os
import pandas as pd
from datetime import datetime

def merge_1s2025_files():
    """
    Unisce i tre file CSV della directory 1S2025_FTTH in un singolo file
    """
    print("=== Unione File CSV Directory 1S2025_FTTH ===\n")
    
    # Directory sorgente
    source_dir = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/1S2025_FTTH"
    output_file = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/opera_tt_out_sla_up_20241231.csv"
    
    # File da unire
    files_to_merge = [
        "1S2025_ADSL.csv",
        "1S2025_FTTC.csv", 
        "1S2025_FTTH.csv"
    ]
    
    print("File da unire:")
    total_expected_rows = 0
    
    # Verifica esistenza file e conta righe
    for filename in files_to_merge:
        filepath = os.path.join(source_dir, filename)
        if not os.path.exists(filepath):
            print(f"❌ ERRORE: File non trovato: {filepath}")
            return False
        
        # Conta righe
        with open(filepath, 'r', encoding='utf-8') as f:
            row_count = sum(1 for line in f)
        
        file_size = os.path.getsize(filepath)
        print(f"  - {filename}: {row_count:,} righe ({file_size/1024/1024:.1f} MB)")
        
        # Sottrai 1 per l'header (tranne per il primo file)
        if filename != files_to_merge[0]:
            total_expected_rows += (row_count - 1)
        else:
            total_expected_rows += row_count
    
    print(f"\nRighe totali attese: {total_expected_rows:,}")
    print(f"File di output: {output_file}")
    
    # Verifica header compatibility
    print("\n🔍 Verifica compatibilità header...")
    headers = []
    for filename in files_to_merge:
        filepath = os.path.join(source_dir, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            header = f.readline().strip()
            headers.append(header)
            print(f"  {filename}: {header}")
    
    # Verifica che tutti gli header siano identici
    if not all(h == headers[0] for h in headers):
        print("❌ ERRORE: Gli header dei file non sono identici!")
        return False
    
    print("✅ Header compatibili")
    
    # Procedi con l'unione usando comandi shell per efficienza
    print(f"\n🔄 Inizio unione file...")
    
    try:
        # Crea il file di output con l'header del primo file
        first_file = os.path.join(source_dir, files_to_merge[0])
        os.system(f"head -n 1 '{first_file}' > '{output_file}'")
        
        # Aggiungi tutti i file senza header
        for filename in files_to_merge:
            filepath = os.path.join(source_dir, filename)
            print(f"  Aggiungendo {filename}...")
            
            if filename == files_to_merge[0]:
                # Per il primo file, salta l'header
                os.system(f"tail -n +2 '{filepath}' >> '{output_file}'")
            else:
                # Per gli altri file, salta l'header
                os.system(f"tail -n +2 '{filepath}' >> '{output_file}'")
        
        # Verifica il risultato
        with open(output_file, 'r', encoding='utf-8') as f:
            final_row_count = sum(1 for line in f)
        
        final_file_size = os.path.getsize(output_file)
        
        print(f"\n✅ Unione completata!")
        print(f"File creato: {output_file}")
        print(f"Righe finali: {final_row_count:,}")
        print(f"Dimensione: {final_file_size/1024/1024:.1f} MB")
        
        # Verifica coerenza
        if final_row_count == total_expected_rows:
            print("✅ Conteggio righe CORRETTO!")
            return True
        else:
            print(f"❌ ERRORE: Conteggio righe non corretto!")
            print(f"   Atteso: {total_expected_rows:,}")
            print(f"   Ottenuto: {final_row_count:,}")
            print(f"   Differenza: {final_row_count - total_expected_rows:,}")
            return False
            
    except Exception as e:
        print(f"❌ ERRORE durante l'unione: {e}")
        return False

def main():
    """Funzione principale"""
    print("🔄 Ricreazione File opera_tt_out_sla_up_20241231.csv")
    print("📅 Periodo: 1S 2025 (Primo Semestre 2025)")
    print("📁 Sorgente: Directory 1S2025_FTTH\n")
    
    success = merge_1s2025_files()
    
    if success:
        print("\n🎉 File ricreato con successo!")
        print("📊 Il file ora contiene il numero corretto di record dalla directory 1S2025_FTTH")
        print("🔄 Prossimo step: Conversione formati timestamp per compatibilità BigQuery")
    else:
        print("\n❌ Errore nella ricreazione del file!")
        print("🔍 Controlla i messaggi di errore sopra per i dettagli")

if __name__ == "__main__":
    main()
