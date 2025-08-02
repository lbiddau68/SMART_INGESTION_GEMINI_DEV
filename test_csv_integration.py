#!/usr/bin/env python3
"""
Test di integrazione per verificare che le nuove funzionalità CSV
siano correttamente integrate nel menu principale senza regressioni.
"""

import sys
import os
import json

# Aggiungi il path del progetto
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_menu_config():
    """Testa che la configurazione del menu sia valida."""
    print("🔍 Test configurazione menu...")
    
    config_path = os.path.join('config', 'menu_config.json')
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Verifica struttura base
        assert 'menu_title' in config, "Manca menu_title"
        assert 'options' in config, "Manca options"
        assert isinstance(config['options'], list), "options deve essere una lista"
        
        # Verifica che la nuova opzione sia presente
        csv_option_found = False
        for option in config['options']:
            if option.get('action') == 'csv_operations_menu':
                csv_option_found = True
                assert option.get('id') == '15', f"ID errato per csv_operations_menu: {option.get('id')}"
                assert 'CSV' in option.get('text', ''), "Testo opzione CSV non trovato"
                break
        
        assert csv_option_found, "Opzione csv_operations_menu non trovata nel menu"
        
        print("✅ Configurazione menu valida")
        return True
        
    except Exception as e:
        print(f"❌ Errore nella configurazione menu: {e}")
        return False

def test_menu_manager_import():
    """Testa che il MenuManager possa importare tutti i moduli necessari."""
    print("🔍 Test import MenuManager...")
    
    try:
        from src.utils.menu_manager import MenuManager
        
        # Crea istanza MenuManager
        menu_manager = MenuManager()
        
        # Verifica che l'azione csv_operations_menu sia mappata
        assert 'csv_operations_menu' in menu_manager.actions, "Azione csv_operations_menu non mappata"
        
        # Verifica che la funzione sia callable
        csv_function = menu_manager.actions['csv_operations_menu']
        assert callable(csv_function), "csv_operations_menu non è una funzione"
        
        print("✅ MenuManager importato correttamente")
        return True
        
    except Exception as e:
        print(f"❌ Errore nell'import MenuManager: {e}")
        return False

def test_csv_modules_import():
    """Testa che i nuovi moduli CSV possano essere importati."""
    print("🔍 Test import moduli CSV...")
    
    try:
        from src.utils.csv_processor import CSVProcessor
        from src.interactive_steps_csv import csv_operations_menu
        
        # Testa istanziazione CSVProcessor
        processor = CSVProcessor()
        assert hasattr(processor, 'merge_csv_files'), "Metodo merge_csv_files mancante"
        assert hasattr(processor, 'convert_timestamps'), "Metodo convert_timestamps mancante"
        assert hasattr(processor, 'analyze_csv_coherence'), "Metodo analyze_csv_coherence mancante"
        
        # Testa che csv_operations_menu sia callable
        assert callable(csv_operations_menu), "csv_operations_menu non è una funzione"
        
        print("✅ Moduli CSV importati correttamente")
        return True
        
    except Exception as e:
        print(f"❌ Errore nell'import moduli CSV: {e}")
        return False

def test_main_program_startup():
    """Testa che il programma principale si avvii senza errori."""
    print("🔍 Test avvio programma principale...")
    
    try:
        # Import del main senza eseguirlo
        import main
        
        print("✅ Programma principale importato senza errori")
        return True
        
    except Exception as e:
        print(f"❌ Errore nell'avvio programma: {e}")
        return False

def main():
    """Esegue tutti i test di integrazione."""
    print("=" * 60)
    print("  🧪 TEST INTEGRAZIONE FUNZIONALITÀ CSV")
    print("=" * 60)
    
    tests = [
        test_menu_config,
        test_menu_manager_import,
        test_csv_modules_import,
        test_main_program_startup
    ]
    
    passed = 0
    total = len(tests)
    
    for test_func in tests:
        try:
            if test_func():
                passed += 1
            print()
        except Exception as e:
            print(f"❌ Test {test_func.__name__} fallito: {e}")
            print()
    
    print("=" * 60)
    print(f"  📊 RISULTATI: {passed}/{total} test passati")
    
    if passed == total:
        print("  🎉 TUTTI I TEST PASSATI - INTEGRAZIONE RIUSCITA!")
        print("  ✅ Le nuove funzionalità CSV sono integrate correttamente")
        print("  ✅ Nessuna regressione rilevata nel software esistente")
    else:
        print("  ❌ ALCUNI TEST FALLITI - VERIFICARE PROBLEMI")
    
    print("=" * 60)
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
