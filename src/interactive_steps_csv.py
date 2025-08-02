#!/usr/bin/env python3
"""
Funzioni interattive per l'elaborazione avanzata di file CSV.
Integrazione nel menu principale per unione, conversione timestamp e analisi coerenza.
"""

import os
import logging
from typing import List, Optional
from tabulate import tabulate
import pandas as pd

from config import settings
from src.utils.csv_processor import CSVProcessor
from src.csv_operations import convert_excel_to_csv

logger = logging.getLogger(__name__)

def _select_csv_files(directory: str, title: str, allow_multiple: bool = True) -> Optional[List[str]]:
    """
    Seleziona uno o più file CSV da una directory.
    
    Args:
        directory: Directory da cui selezionare i file
        title: Titolo da mostrare all'utente
        allow_multiple: Se True, permette selezione multipla
        
    Returns:
        Lista dei percorsi dei file selezionati o None se annullato
    """
    print(f"\n{title}")
    
    if not os.path.exists(directory):
        print(f"❌ Directory non trovata: {directory}")
        return None
    
    # Trova file CSV
    csv_files = [f for f in os.listdir(directory) 
                 if f.endswith('.csv') and os.path.isfile(os.path.join(directory, f))]
    
    if not csv_files:
        print(f"❌ Nessun file CSV trovato in {directory}")
        return None
    
    csv_files.sort()
    
    # Mostra elenco file
    print("\nFile CSV disponibili:")
    for i, filename in enumerate(csv_files, 1):
        file_path = os.path.join(directory, filename)
        file_size = os.path.getsize(file_path)
        print(f"  {i}) {filename} ({file_size/1024/1024:.1f} MB)")
    
    if allow_multiple:
        print("\nInserisci i numeri dei file da selezionare (separati da virgola) o 'q' per annullare:")
        choice = input("Selezione: ").strip()
        
        if choice.lower() == 'q':
            return None
        
        try:
            indices = [int(x.strip()) - 1 for x in choice.split(',')]
            selected_files = []
            
            for idx in indices:
                if 0 <= idx < len(csv_files):
                    selected_files.append(os.path.join(directory, csv_files[idx]))
                else:
                    print(f"❌ Indice non valido: {idx + 1}")
                    return None
            
            return selected_files
            
        except ValueError:
            print("❌ Formato non valido. Usa numeri separati da virgola.")
            return None
    else:
        print("\nInserisci il numero del file da selezionare o 'q' per annullare:")
        choice = input("Selezione: ").strip()
        
        if choice.lower() == 'q':
            return None
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(csv_files):
                return [os.path.join(directory, csv_files[idx])]
            else:
                print(f"❌ Numero non valido: {choice}")
                return None
        except ValueError:
            print("❌ Inserisci un numero valido.")
            return None

def csv_merge_workflow():
    """
    Workflow interattivo per unire più file CSV.
    """
    print("\n" + "="*50)
    print("  📊 UNIONE FILE CSV")
    print("="*50)
    
    processor = CSVProcessor()
    
    # Selezione directory sorgente
    print("\n🔍 Seleziona la directory contenente i file CSV da unire:")
    print(f"1) Directory dati: {settings.FILES_DATA}")
    
    # Controlla se esistono sottodirectory
    subdirs = []
    if os.path.exists(settings.FILES_DATA):
        subdirs = [d for d in os.listdir(settings.FILES_DATA) 
                  if os.path.isdir(os.path.join(settings.FILES_DATA, d))]
    
    if subdirs:
        print("2) Sottodirectory disponibili:")
        for i, subdir in enumerate(subdirs, 3):
            print(f"   {i}) {subdir}")
    
    choice = input("\nScegli directory (numero): ").strip()
    
    try:
        choice_num = int(choice)
        if choice_num == 1:
            source_dir = settings.FILES_DATA
        elif choice_num >= 3 and choice_num - 3 < len(subdirs):
            source_dir = os.path.join(settings.FILES_DATA, subdirs[choice_num - 3])
        else:
            print("❌ Scelta non valida")
            return
    except ValueError:
        print("❌ Inserisci un numero valido")
        return
    
    # Selezione file da unire
    selected_files = _select_csv_files(
        source_dir, 
        f"📁 Selezione file CSV da {os.path.basename(source_dir)}:", 
        allow_multiple=True
    )
    
    if not selected_files or len(selected_files) < 2:
        print("❌ Seleziona almeno 2 file per l'unione")
        return
    
    # Nome file di output
    print(f"\n📝 Specifica il nome del file di output (sarà salvato in {settings.FILES_DATA}):")
    output_name = input("Nome file (senza estensione): ").strip()
    
    if not output_name:
        print("❌ Nome file obbligatorio")
        return
    
    output_path = os.path.join(settings.FILES_DATA, f"{output_name}.csv")
    
    # Conferma operazione
    print(f"\n📋 RIEPILOGO UNIONE:")
    print(f"File da unire: {len(selected_files)}")
    for file_path in selected_files:
        print(f"  - {os.path.basename(file_path)}")
    print(f"File di output: {os.path.basename(output_path)}")
    
    confirm = input("\nConfermi l'operazione? (s/N): ").strip().lower()
    if confirm != 's':
        print("❌ Operazione annullata")
        return
    
    # Esegui unione
    try:
        print("\n🔄 Unione in corso...")
        stats = processor.merge_csv_files(selected_files, output_path)
        
        if stats['success']:
            print("\n✅ UNIONE COMPLETATA CON SUCCESSO!")
            print(f"📊 Statistiche:")
            print(f"  - File uniti: {stats['input_files']}")
            print(f"  - Righe totali: {stats['total_rows']:,}")
            print(f"  - File di output: {os.path.basename(stats['output_file'])}")
            
            # Mostra dettagli file
            print(f"\n📁 Dettagli file di input:")
            table_data = []
            for file_stat in stats['file_stats']:
                table_data.append([
                    file_stat['file'],
                    f"{file_stat['rows']:,}",
                    f"{file_stat['size_mb']} MB"
                ])
            
            print(tabulate(table_data, headers=['File', 'Righe', 'Dimensione'], tablefmt='grid'))
        else:
            print(f"❌ Errore durante l'unione: {stats.get('error', 'Errore sconosciuto')}")
            
    except Exception as e:
        logger.error(f"Errore nell'unione CSV: {e}")
        print(f"❌ Errore durante l'unione: {e}")

def csv_timestamp_conversion_workflow():
    """
    Workflow interattivo per convertire i formati timestamp in file CSV.
    """
    print("\n" + "="*50)
    print("  🕒 CONVERSIONE TIMESTAMP CSV")
    print("="*50)
    
    processor = CSVProcessor()
    
    # Selezione file
    selected_files = _select_csv_files(
        settings.FILES_DATA, 
        "📁 Seleziona il file CSV per la conversione timestamp:", 
        allow_multiple=False
    )
    
    if not selected_files:
        print("❌ Nessun file selezionato")
        return
    
    file_path = selected_files[0]
    
    # Mostra anteprima file
    print(f"\n🔍 Anteprima file: {os.path.basename(file_path)}")
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            header = f.readline().strip().split(';')
            sample_row = f.readline().strip().split(';')
        
        print("Header e prima riga:")
        for i, (col_name, value) in enumerate(zip(header, sample_row)):
            print(f"  {i}: {col_name} = {value}")
    
    except Exception as e:
        print(f"❌ Errore nella lettura del file: {e}")
        return
    
    # Selezione colonne timestamp
    print(f"\n📝 Specifica gli indici delle colonne con timestamp (0-based, separati da virgola):")
    print("Esempio: 4,5 per le colonne 4 e 5")
    
    cols_input = input("Colonne timestamp: ").strip()
    
    try:
        timestamp_columns = [int(x.strip()) for x in cols_input.split(',')]
        
        # Verifica validità indici
        max_col = len(header) - 1
        for col in timestamp_columns:
            if col < 0 or col > max_col:
                print(f"❌ Indice colonna non valido: {col} (max: {max_col})")
                return
        
    except ValueError:
        print("❌ Formato non valido. Usa numeri separati da virgola.")
        return
    
    # Formati timestamp
    print(f"\n📅 Formati timestamp:")
    print("1) DD/MM/YYYY HH:MM:SS → YYYY-MM-DD HH:MM:SS (BigQuery)")
    print("2) MM/DD/YYYY HH:MM:SS → YYYY-MM-DD HH:MM:SS (BigQuery)")
    print("3) DD/MM/YY HH:MM      → YYYY-MM-DD HH:MM:00")
    print("4) DD/MM/YY            → YYYY-MM-DD")
    print("5) Personalizzato")
    
    format_choice = input("Scegli formato (1-5): ").strip()
    
    if format_choice == '1':
        source_format = "%d/%m/%Y %H:%M:%S"
        target_format = "%Y-%m-%d %H:%M:%S"
    elif format_choice == '2':
        source_format = "%m/%d/%Y %H:%M:%S"
        target_format = "%Y-%m-%d %H:%M:%S"
    elif format_choice == '3':
        source_format = "%d/%m/%y %H:%M"
        target_format = "%Y-%m-%d %H:%M:00"
    elif format_choice == '4':
        source_format = "%d/%m/%y"
        target_format = "%Y-%m-%d"
    elif format_choice == '5':
        print("Inserisci i formati usando la sintassi Python strftime:")
        source_format = input("Formato sorgente (es. %d/%m/%Y %H:%M:%S): ").strip()
        target_format = input("Formato destinazione (es. %Y-%m-%d %H:%M:%S): ").strip()
    else:
        print("❌ Scelta non valida")
        return
    
    # Conferma operazione
    print(f"\n📋 RIEPILOGO CONVERSIONE:")
    print(f"File: {os.path.basename(file_path)}")
    print(f"Colonne timestamp: {timestamp_columns}")
    print(f"Formato sorgente: {source_format}")
    print(f"Formato destinazione: {target_format}")
    print(f"⚠️  Verrà creato un backup automatico del file originale")
    
    confirm = input("\nConfermi la conversione? (s/N): ").strip().lower()
    if confirm != 's':
        print("❌ Operazione annullata")
        return
    
    # Esegui conversione
    try:
        print("\n🔄 Conversione in corso...")
        stats = processor.convert_timestamps(
            file_path, timestamp_columns, source_format, target_format
        )
        
        if stats['success']:
            print("\n✅ CONVERSIONE COMPLETATA CON SUCCESSO!")
            print(f"📊 Statistiche:")
            print(f"  - Righe processate: {stats['total_rows']:,}")
            print(f"  - Timestamp convertiti: {stats['converted_timestamps']:,}")
            print(f"  - Backup creato: {os.path.basename(stats['backup_created'])}")
            print(f"  - File aggiornato: {os.path.basename(stats['file'])}")
        else:
            print(f"❌ Errore durante la conversione: {stats.get('error', 'Errore sconosciuto')}")
            
    except Exception as e:
        logger.error(f"Errore nella conversione timestamp: {e}")
        print(f"❌ Errore durante la conversione: {e}")

def csv_coherence_analysis_workflow():
    """
    Workflow interattivo per analizzare la coerenza tra file CSV di directory e file completi.
    """
    print("\n" + "="*50)
    print("  📈 ANALISI COERENZA CSV")
    print("="*50)
    
    processor = CSVProcessor()
    
    # Selezione directory con file sorgente
    print("\n🔍 Seleziona la directory contenente i file CSV sorgente:")
    print(f"1) Directory dati: {settings.FILES_DATA}")
    
    # Controlla sottodirectory
    subdirs = []
    if os.path.exists(settings.FILES_DATA):
        subdirs = [d for d in os.listdir(settings.FILES_DATA) 
                  if os.path.isdir(os.path.join(settings.FILES_DATA, d))]
    
    if subdirs:
        print("Sottodirectory disponibili:")
        for i, subdir in enumerate(subdirs, 2):
            print(f"   {i}) {subdir}")
    
    choice = input("\nScegli directory (numero): ").strip()
    
    try:
        choice_num = int(choice)
        if choice_num == 1:
            source_dir = settings.FILES_DATA
        elif choice_num >= 2 and choice_num - 2 < len(subdirs):
            source_dir = os.path.join(settings.FILES_DATA, subdirs[choice_num - 2])
        else:
            print("❌ Scelta non valida")
            return
    except ValueError:
        print("❌ Inserisci un numero valido")
        return
    
    # Selezione file della directory
    directory_files = _select_csv_files(
        source_dir, 
        f"📁 Seleziona i file CSV della directory {os.path.basename(source_dir)}:", 
        allow_multiple=True
    )
    
    if not directory_files:
        print("❌ Nessun file selezionato dalla directory")
        return
    
    # Selezione file completo da confrontare
    complete_files = _select_csv_files(
        settings.FILES_DATA, 
        "📄 Seleziona il file CSV completo da confrontare:", 
        allow_multiple=False
    )
    
    if not complete_files:
        print("❌ Nessun file completo selezionato")
        return
    
    complete_file = complete_files[0]
    
    # Esegui analisi
    try:
        print("\n🔄 Analisi coerenza in corso...")
        stats = processor.analyze_csv_coherence(directory_files, complete_file)
        
        if stats['success']:
            print("\n✅ ANALISI COMPLETATA!")
            
            # Mostra statistiche directory
            print(f"\n📁 File della directory:")
            table_data = []
            for file_stat in stats['directory_files']:
                table_data.append([
                    file_stat['file'],
                    f"{file_stat['rows']:,}",
                    f"{file_stat['size_mb']} MB"
                ])
            
            table_data.append([
                "TOTALE DIRECTORY",
                f"{stats['coherence']['directory_total_rows']:,}",
                "-"
            ])
            
            print(tabulate(table_data, headers=['File', 'Righe', 'Dimensione'], tablefmt='grid'))
            
            # Mostra statistiche file completo
            print(f"\n📄 File completo:")
            complete_stats = stats['complete_file']
            print(f"  - File: {complete_stats['file']}")
            print(f"  - Righe: {complete_stats['rows']:,}")
            print(f"  - Dimensione: {complete_stats['size_mb']} MB")
            
            # Mostra analisi coerenza
            coherence = stats['coherence']
            print(f"\n📊 ANALISI COERENZA:")
            print(f"  - Righe directory: {coherence['directory_total_rows']:,}")
            print(f"  - Righe file completo: {coherence['complete_file_rows']:,}")
            print(f"  - Differenza: {coherence['difference']:,} righe ({coherence['percentage_difference']:+.2f}%)")
            
            if coherence['is_coherent']:
                print("  - Stato: ✅ COERENTE")
            else:
                print("  - Stato: ❌ NON COERENTE")
                print("  - Azione consigliata: Verificare l'origine della discrepanza")
        else:
            print(f"❌ Errore durante l'analisi: {stats.get('error', 'Errore sconosciuto')}")
            
    except Exception as e:
        logger.error(f"Errore nell'analisi coerenza: {e}")
        print(f"❌ Errore durante l'analisi: {e}")

def csv_decimal_separator_conversion_workflow():
    """
    Workflow interattivo per convertire il separatore decimale da virgola a punto nei campi float di un CSV.
    """
    print("\n" + "="*60)
    print("  🔢 CONVERSIONE SEPARATORE DECIMALE (VIRGOLA → PUNTO)")
    print("="*60)
    print("Questa funzione converte i separatori decimali da virgola (,) a punto (.)")
    print("nei campi numerici float di un file CSV selezionato.")
    print("-"*60)
    
    # Selezione del file CSV
    csv_files = _select_csv_files(
        directory=settings.FILES_DATA,
        title="--- Seleziona il file CSV da convertire ---",
        allow_multiple=False
    )
    
    if not csv_files:
        print("❌ Nessun file selezionato. Operazione annullata.")
        return
    
    input_file = csv_files[0]
    print(f"\n📁 File selezionato: {os.path.basename(input_file)}")
    
    # Determina il nome del file di output
    base_name = os.path.splitext(os.path.basename(input_file))[0]
    output_file = os.path.join(settings.FILES_DATA, f"{base_name}_decimal_converted.csv")
    
    print(f"📁 File di output: {os.path.basename(output_file)}")
    
    # Conferma dell'utente
    confirm = input("\n❓ Procedere con la conversione? (s/n): ").strip().lower()
    if confirm != 's':
        print("❌ Operazione annullata dall'utente.")
        return
    
    try:
        # Leggi il file CSV con gestione robusta dell'encoding
        print("\n🔄 Lettura del file CSV...")
        
        # Prova diversi encoding come nel resto del progetto
        encodings_to_try = [settings.DEFAULT_ENCODING] + settings.FALLBACK_ENCODINGS
        df = None
        
        for encoding in encodings_to_try:
            try:
                print(f"   Tentativo lettura con encoding: {encoding}")
                # Forzo il tipo 'str' per tutte le colonne per preservare gli zeri iniziali e altri formati.
                df = pd.read_csv(input_file, sep=settings.DEFAULT_SEPARATOR, encoding=encoding, dtype=str)
                print(f"   ✅ Lettura riuscita con encoding: {encoding}")
                break
            except UnicodeDecodeError as e:
                print(f"   ⚠️  Encoding {encoding} fallito: {str(e)[:100]}...")
                continue
        
        if df is None:
            print(f"\n❌ Impossibile leggere il file con nessuno degli encoding disponibili.")
            print(f"   Encoding provati: {encodings_to_try}")
            return
        
        print(f"📊 Righe lette: {len(df)}")
        print(f"📊 Colonne: {len(df.columns)}")
        
        # Identifica le colonne che potrebbero contenere numeri con virgola
        converted_columns = []
        
        for column in df.columns:
            # Controlla se la colonna contiene stringhe che sembrano numeri con virgola
            if df[column].dtype == 'object':  # Solo colonne di tipo stringa
                # Campiona alcuni valori per verificare se contengono virgole come separatori decimali
                sample_values = df[column].dropna().astype(str).head(100)
                
                # Verifica se ci sono valori che sembrano numeri con virgola
                comma_numbers = sample_values[sample_values.str.match(r'^-?\d+,\d+$', na=False)]
                
                if len(comma_numbers) > 0:
                    print(f"\n🔍 Colonna '{column}': trovati {len(comma_numbers)} valori con virgola decimale")
                    print(f"   Esempi: {list(comma_numbers.head(3))}")
                    
                    # Converti virgola in punto per questa colonna
                    df[column] = df[column].astype(str).str.replace(',', '.', regex=False)
                    converted_columns.append(column)
                    
                    # Prova a convertire in tipo numerico, gestendo errori
                    original_non_null = df[column].notna().sum()
                    df[column] = pd.to_numeric(df[column], errors='coerce')
                    
                    # Controlla se la conversione ha introdotto valori nulli (NaN)
                    new_non_null = df[column].notna().sum()
                    
                    if new_non_null < original_non_null:
                        num_failed = original_non_null - new_non_null
                        print(f"   ⚠️  Conversione in tipo numerico parziale.")
                        print(f"       {num_failed} valori non sono stati convertiti e sono stati impostati a vuoto (NaN).")
                    else:
                        print(f"   ✅ Convertita con successo in tipo numerico.")
        
        if not converted_columns:
            print("\n❌ Nessuna colonna con separatori decimali a virgola trovata.")
            print("   Il file potrebbe già utilizzare il punto come separatore decimale.")
            return
        
        # Salva il file convertito con lo stesso encoding utilizzato per la lettura
        print(f"\n💾 Salvataggio del file convertito...")
        
        # Usa l'encoding che ha funzionato per la lettura, o DEFAULT_ENCODING come fallback
        output_encoding = encoding if 'encoding' in locals() else settings.DEFAULT_ENCODING
        print(f"   Salvataggio con encoding: {output_encoding}")
        
        df.to_csv(output_file, sep=settings.DEFAULT_SEPARATOR, index=False, encoding=output_encoding)
        
        print(f"\n✅ Conversione completata con successo!")
        print(f"📁 File salvato: {output_file}")
        print(f"🔢 Colonne convertite: {', '.join(converted_columns)}")
        print(f"📊 Totale righe: {len(df)}")
        
    except Exception as e:
        print(f"\n❌ Errore durante la conversione: {str(e)}")
        logging.error(f"Errore nella conversione separatore decimale: {str(e)}")


def csv_operations_menu():
    """
    Menu principale per le operazioni CSV avanzate.
    """
    while True:
        print("\n" + "="*50)
        print("  📊 OPERAZIONI CSV AVANZATE")
        print("="*50)
        print("  1) Unisci file CSV multipli")
        print("  2) Converti formati timestamp")
        print("  3) Analizza coerenza directory/file")
        print("  4) Converti Excel in CSV con quoting")
        print("  5) Converti separatore decimale (virgola → punto)")
        print("  0) Torna al menu principale")
        print("-"*50)
        
        choice = input("Scegli un'opzione: ").strip()
        
        if choice == '1':
            csv_merge_workflow()
        elif choice == '2':
            csv_timestamp_conversion_workflow()
        elif choice == '3':
            csv_coherence_analysis_workflow()
        elif choice == '4':
            convert_excel_to_csv()
        elif choice == '5':
            csv_decimal_separator_conversion_workflow()
        elif choice == '0':
            break
        else:
            print("❌ Scelta non valida. Riprova.")
