#!/usr/bin/env python3
"""
Script per unire correttamente i tre file CSV della directory 2S2024_FTTH
in un singolo file con tutti i dati
"""

import pandas as pd
import os
from datetime import datetime

def merge_csv_files_correctly():
    """Unisce i tre file CSV assicurando che tutti i dati vengano inclusi"""
    
    # Directory e file di input
    source_dir = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/2S2024_FTTH"
    output_file = "/Users/lucabiddau/Documents/CODE/SMART_INGESTION_GEMINI/FILES_DATA/opera_tt_out_sla_up_20250630.csv"
    
    # File da unire
    files_to_merge = [
        os.path.join(source_dir, "2S2024_ADSL.csv"),
        os.path.join(source_dir, "2S2024_FTTC.csv"),
        os.path.join(source_dir, "2S2024_FTTH.csv")
    ]
    
    print("=== Unione Corretta File CSV ===\n")
    
    # Verifica esistenza file
    for file_path in files_to_merge:
        if not os.path.exists(file_path):
            print(f"ERRORE: File non trovato: {file_path}")
            return False
    
    # Conta righe di ogni file per verifica
    print("📊 Conteggio righe file sorgente:")
    total_expected_rows = 0
    for file_path in files_to_merge:
        with open(file_path, 'r', encoding='utf-8') as f:
            row_count = sum(1 for line in f)
            data_rows = row_count - 1  # Esclude header
            total_expected_rows += data_rows
            print(f"  {os.path.basename(file_path)}: {row_count:,} righe totali ({data_rows:,} dati)")
    
    print(f"\n📈 Totale righe di dati attese: {total_expected_rows:,}")
    print(f"📈 Totale righe finali attese (con header): {total_expected_rows + 1:,}")
    
    # Leggi e unisci i file
    print("\n🔄 Processo di unione in corso...")
    dataframes = []
    
    for i, file_path in enumerate(files_to_merge):
        print(f"  Leggendo {os.path.basename(file_path)}...")
        try:
            # Leggi il CSV con separatore punto e virgola
            df = pd.read_csv(file_path, sep=';', encoding='utf-8')
            print(f"    ✅ Letto: {len(df):,} righe, {len(df.columns)} colonne")
            dataframes.append(df)
        except Exception as e:
            print(f"    ❌ Errore nella lettura: {e}")
            return False
    
    # Verifica compatibilità header
    base_columns = dataframes[0].columns.tolist()
    for i, df in enumerate(dataframes[1:], 1):
        if df.columns.tolist() != base_columns:
            print(f"❌ ERRORE: Header non compatibili nel file {i+1}")
            print(f"   Base: {base_columns}")
            print(f"   File {i+1}: {df.columns.tolist()}")
            return False
    
    print("✅ Tutti gli header sono compatibili")
    
    # Unisci i dataframe
    print("\n🔗 Unione dei dataframe...")
    merged_df = pd.concat(dataframes, ignore_index=True)
    
    print(f"✅ Unione completata: {len(merged_df):,} righe totali")
    
    # Verifica conteggio
    if len(merged_df) != total_expected_rows:
        print(f"⚠️  ATTENZIONE: Discrepanza nel conteggio!")
        print(f"   Attese: {total_expected_rows:,} righe")
        print(f"   Ottenute: {len(merged_df):,} righe")
    else:
        print("✅ Conteggio righe corretto!")
    
    # Salva il file unito
    print(f"\n💾 Salvataggio in: {output_file}")
    try:
        merged_df.to_csv(output_file, sep=';', index=False, encoding='utf-8')
        print("✅ File salvato con successo!")
        
        # Verifica finale
        with open(output_file, 'r', encoding='utf-8') as f:
            final_count = sum(1 for line in f)
        
        print(f"\n📊 Verifica finale:")
        print(f"   File finale: {final_count:,} righe totali")
        print(f"   Righe di dati: {final_count - 1:,}")
        
        if final_count == total_expected_rows + 1:
            print("🎉 SUCCESSO: Unione completata correttamente!")
            return True
        else:
            print("❌ ERRORE: Il file finale non ha il numero corretto di righe")
            return False
            
    except Exception as e:
        print(f"❌ Errore nel salvataggio: {e}")
        return False

if __name__ == "__main__":
    success = merge_csv_files_correctly()
    if success:
        print("\n✅ Operazione completata con successo!")
    else:
        print("\n❌ Operazione fallita. Controllare gli errori sopra.")
