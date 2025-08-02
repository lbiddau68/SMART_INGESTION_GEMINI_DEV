"""
Gestore del menu interattivo.
Carica la configurazione da un file JSON e gestisce l'interazione con l'utente.
"""
import json
import os
from config import settings
import src.interactive_steps as interactive_steps
import src.interactive_steps_csv as interactive_steps_csv

class MenuManager:
    def __init__(self, config_path=os.path.join(settings.BASE_DIR, 'config', 'menu_config.json')):
        self.config = self._load_config(config_path)
        self.actions = self._map_actions()

    def _load_config(self, config_path):
        """Carica la configurazione del menu dal file JSON."""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Errore: File di configurazione non trovato in {config_path}")
            exit(1)
        except json.JSONDecodeError:
            print(f"Errore: Formato JSON non valido in {config_path}")
            exit(1)

    def _map_actions(self):
        """Mappa le stringhe delle azioni alle funzioni effettive."""
        return {
            'run_asset_census': interactive_steps.run_asset_census_workflow,
            'list_data_files': interactive_steps.list_data_files,
            'generate_metadata_workflow': interactive_steps.generate_metadata_workflow,
            'upload_data_file': interactive_steps.upload_data_file,
            'upload_metadata_file': interactive_steps.upload_metadata_file,
            'run_dag': interactive_steps.run_dag,
            'monitor_last_run_workflow': interactive_steps.monitor_last_run_workflow, # NUOVA AZIONE

            'check_bigquery_data': interactive_steps.check_bigquery_data,
            'generate_access_policy': interactive_steps.generate_access_policy,
            'generate_policy_from_metadata': interactive_steps.generate_policy_from_metadata_workflow,
            'scan_bigquery_policies': interactive_steps.scan_bigquery_policies,
            'update_existing_policy': interactive_steps.update_existing_policy,
            'upload_files_to_gcs_workflow': interactive_steps.upload_files_to_gcs_workflow,
            'run_authentication': interactive_steps.run_authentication,
            'list_agentspace_datastores': interactive_steps.list_agentspace_datastores_workflow,
            'list_agentspace_imports': interactive_steps.list_agentspace_imports_workflow,
            'run_agentspace_import': interactive_steps.run_agentspace_import_workflow,
            'merge_data_files': interactive_steps.merge_data_files_workflow, # Aggiunta nuova azione
            'csv_operations_menu': interactive_steps_csv.csv_operations_menu, # Nuove operazioni CSV avanzate
            'test_gcs_connectivity': interactive_steps.test_gcs_connectivity_workflow, # Test connettività GCS
            'exit': interactive_steps.exit_program
        }

    def display_menu(self):
        """Mostra il menu all'utente."""
        print("\n" + "="*40)
        print(f"  {self.config.get('menu_title', 'Menu')}")
        print("="*40)
        for option in self.config.get('options', []):
            print(f"  {option['id']}) {option['text']}")
        print("-"*40)

    def get_user_choice(self):
        """Ottiene la scelta dell'utente e la valida."""
        valid_choices = [option['id'] for option in self.config.get('options', [])]
        while True:
            choice = input("Scegli un'opzione: ")
            if choice in valid_choices:
                return choice
            else:
                print("Scelta non valida. Riprova.")

    def run(self):
        """Esegue il ciclo principale del menu."""
        while True:
            self.display_menu()
            choice = self.get_user_choice()
            selected_option = next(item for item in self.config['options'] if item['id'] == choice)
            action_name = selected_option['action']

            if action_name == 'display_only':
                continue
            
            action_function = self.actions.get(action_name)
            if action_function:
                action_function()
            else:
                print(f"Azione '{action_name}' non definita.")
