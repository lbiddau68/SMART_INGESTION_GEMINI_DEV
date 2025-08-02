#!/usr/bin/env python3
"""
Test script per verificare il prompt di conferma del SifManager
quando esiste già un file JSON generato da Gemini.
"""

import sys
import os
sys.path.append('src')

from utils.sif_manager import SifManager
from config import settings

def test_sif_confirmation():
    """Test del prompt di conferma per file SIF già processati."""
    
    print("🧪 Test del prompt di conferma SifManager")
    print("=" * 50)
    
    # Inizializza il SifManager
    try:
        sif_manager = SifManager()
        print("✅ SifManager inizializzato correttamente")
    except Exception as e:
        print(f"❌ Errore nell'inizializzazione del SifManager: {e}")
        return False
    
    # Trova un file PDF che ha già un JSON generato
    pdf_file = "ENT_MKT_VISTA_STRATEGY_DEI_RICAVI_CON_PTF.pdf"
    pdf_path = os.path.join(settings.FIELD_SPECIFICATIONS_DIR, pdf_file)
    json_file = "ENT_MKT_VISTA_STRATEGY_DEI_RICAVI_CON_PTF.json"
    json_path = os.path.join(settings.SIF_METADATA_DIR, json_file)
    
    print(f"\n📄 File PDF di test: {pdf_file}")
    print(f"📁 Percorso PDF: {pdf_path}")
    print(f"🔍 File JSON esistente: {json_file}")
    print(f"📁 Percorso JSON: {json_path}")
    
    # Verifica che entrambi i file esistano
    if not os.path.exists(pdf_path):
        print(f"❌ File PDF non trovato: {pdf_path}")
        return False
        
    if not os.path.exists(json_path):
        print(f"❌ File JSON non trovato: {json_path}")
        return False
    
    print(f"✅ Entrambi i file esistono")
    
    print(f"\n🎯 ISTRUZIONI PER IL TEST:")
    print(f"1. Il sistema ti chiederà se vuoi rigenerare l'analisi")
    print(f"2. Rispondi 'N' per usare il file esistente")
    print(f"3. Oppure rispondi 's' per rigenerare con Gemini")
    print(f"\n🚀 Avvio del test...")
    
    # Questo dovrebbe mostrare il prompt di conferma
    try:
        result = sif_manager.get_sif_as_json(pdf_file)
        print(f"\n✅ Test completato!")
        print(f"📊 Campi trovati nel SIF: {len(result.get('fields', []))}")
        return True
    except Exception as e:
        print(f"❌ Errore durante il test: {e}")
        return False

if __name__ == "__main__":
    success = test_sif_confirmation()
    if success:
        print(f"\n🎉 Test completato con successo!")
    else:
        print(f"\n💥 Test fallito!")
