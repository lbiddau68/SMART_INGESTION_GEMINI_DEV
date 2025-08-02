import os
import pandas as pd
import csv
from config import settings

def convert_excel_to_csv():
    """Gestisce la conversione di un file Excel in CSV con quoting corretto."""
    try:
        excel_files = [f for f in os.listdir(settings.FILES_DATA) if f.endswith(('.xlsx', '.xls'))]
        if not excel_files:
            print(f"\nNessun file Excel (con estensione .xlsx o .xls) trovato nella directory: {settings.FILES_DATA}\n")
            return

        print("\nSeleziona il file Excel da convertire:")
        for i, filename in enumerate(excel_files):
            print(f"  {i + 1}) {filename}")
        
        choice = input("\nScelta (o 'z' per annullare): ")
        if choice.lower() == 'z':
            print("Operazione annullata.")
            return

        selected_index = int(choice) - 1
        if not 0 <= selected_index < len(excel_files):
            print("Scelta non valida.")
            return

        selected_excel = excel_files[selected_index]
        input_path = os.path.join(settings.FILES_DATA, selected_excel)

        default_csv_name = os.path.splitext(selected_excel)[0] + ".csv"
        output_filename = input(f"Inserisci il nome del file CSV di output (default: {default_csv_name}): ")
        if not output_filename:
            output_filename = default_csv_name

        output_path = os.path.join(settings.FILES_DATA, output_filename)

        print(f"\nLeggendo il file Excel '{selected_excel}'...")
        # Forzo la lettura di tutte le colonne come stringhe per preservare formati come gli zeri iniziali
        df = pd.read_excel(input_path, dtype=str)

        print(f"Pulizia dei caratteri di interruzione di riga...")
        # Sostituisce tutti i caratteri di interruzione di riga con spazi
        # per evitare che le righe del CSV vengano spezzate, preservando i valori NaN
        for col in df.columns:
            if df[col].dtype == 'object':  # Solo per colonne di testo
                # Applica la pulizia solo ai valori non-null per preservare i NaN
                mask = df[col].notna()
                df.loc[mask, col] = df.loc[mask, col].astype(str).str.replace('\n', ' ', regex=False)
                df.loc[mask, col] = df.loc[mask, col].str.replace('\r', ' ', regex=False)

        print(f"Convertendo in CSV con separatore ';' e quoting corretto...")
        df.to_csv(
            output_path,
            sep=';',
            quotechar='"',
            quoting=csv.QUOTE_ALL,
            index=False,
            lineterminator='\n'
        )

        print(f"\n--- CONVERSIONE COMPLETATA ---")
        print(f"File CSV creato con successo in: {output_path}")
        print("--------------------------------\n")

    except (ValueError, IndexError):
        print("Input non valido. Per favore, inserisci un numero dalla lista.")
    except FileNotFoundError:
        print(f"Errore: Impossibile trovare il file selezionato a questo percorso: {input_path}")
    except Exception as e:
        print(f"Si è verificato un errore imprevisto: {e}")
