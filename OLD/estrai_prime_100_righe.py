import csv
import itertools
import sys
import os

try:
    with open('../SMART_INGESTION/infratel_map_sample.csv', 'r', newline='') as input_file:
        reader = csv.reader(input_file)
        header = next(reader)  # Legge l'header
        first_10_rows = list(itertools.islice(reader, 10)) # Leggi solo le prime 10 righe per brevità

        print(header) # Stampa l'header
        for row in first_10_rows: # Stampa le prime 10 righe
            print(row)

except FileNotFoundError:
    print("Errore: File di input non trovato", file=sys.stderr)
    sys.exit(1)
except Exception as e:
    print(f"Errore durante l'elaborazione: {str(e)}", file=sys.stderr)
    sys.exit(1)