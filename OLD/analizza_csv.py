import pandas as pd
import sys
import os
from tabulate import tabulate

file_path = '/Users/lucabiddau/Downloads/file_finale_3.csv'
output_dir = os.path.dirname(os.path.abspath(__file__))

try:
    df = pd.read_csv(file_path, sep=';', nrows=100000000) # Legge le prime 10000 righe per la sintesi

    colonne = df.columns.tolist()
    summary_data = []

    for colonna_selezionata in colonne:
        null_count = df[colonna_selezionata].isna().sum()
        non_null_count = df[colonna_selezionata].count()
        total_count = len(df[colonna_selezionata])

        null_percentage = (null_count / total_count) * 100 if total_count > 0 else 0
        non_null_percentage = (non_null_count / total_count) * 100 if total_count > 0 else 0

        summary_data.append({
            "Colonna": colonna_selezionata,
            "Valori Nulli (NaN)": f"{null_count} ({null_percentage:.2f}%)",
            "Valori Pieni": f"{non_null_count} ({non_null_percentage:.2f}%)"
        })

    table_headers = ["Colonna", "Valori Nulli (NaN)", "Valori Pieni"]
    print("\nTabella di sintesi della distribuzione dei valori (prime 10000 righe):")
    print(tabulate([data.values() for data in summary_data], headers=table_headers, tablefmt="grid"))

    print("\nAnalisi completata! Tabella di sintesi mostrata sopra.")

except FileNotFoundError:
    print(f"Errore: File non trovato: {file_path}", file=sys.stderr)
    sys.exit(1)
except Exception as e:
    print(f"Errore durante l'analisi del CSV: {str(e)}", file=sys.stderr)
    sys.exit(1)