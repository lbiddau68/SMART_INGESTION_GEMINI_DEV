import logging
import uuid
import os
from typing import Dict, List, Optional
from .configuration_manager import ConfigurationManager
from .ai_providers import AIProvider, OpenAIProvider, AnthropicProvider, GoogleAIProvider, DeepSeekProvider, GeminiProvider

class AIAnalysisGenerator:
    """Generatore di analisi basato su AI"""

    def __init__(self, config_manager: ConfigurationManager, provider: AIProvider):
        self.config_manager = config_manager
        self.provider = provider
        self.logger = logging.getLogger(__name__)

        # Definizione dei tipi di step disponibili e loro parametri
        self.available_steps = {
            "load_input": {
                "description": "Carica un dataframe di input",
                "required_params": ["input_name"]
            },
            "transform": {
                "description": "Applica trasformazioni al dataframe",
                "required_params": ["input_df", "operations"]
            },
            "join": {
                "description": "Unisce due dataframe",
                "required_params": ["left_df", "right_df", "join_type", "left_on", "right_on"]
            },
            "group_by": {
                "description": "Raggruppa il dataframe per colonne specifiche",
                "required_params": ["input", "group_columns", "agg_columns"]
            },
            "count": {
                "description": "Conta occorrenze nel dataframe",
                "required_params": ["input_df", "count_columns"]
            }
        }

    @classmethod
    def create(cls, config_manager: ConfigurationManager, provider_type: str, api_key: str, **kwargs) -> 'AIAnalysisGenerator':
        """
        Factory method per creare un'istanza con il provider specificato
        
        Args:
            config_manager: Gestore delle configurazioni
            provider_type: Tipo di provider ('openai', 'anthropic', 'google', 'deepseek', 'gemini')
            api_key: Chiave API per il provider
            **kwargs: Parametri aggiuntivi per il provider
            
        Returns:
            AIAnalysisGenerator: Nuova istanza del generatore
        """
        providers = {
            'openai': OpenAIProvider,
            'anthropic': AnthropicProvider,
            'google': GoogleAIProvider,
            'deepseek': DeepSeekProvider,
            'gemini': GeminiProvider
        }
        
        if provider_type not in providers:
            raise ValueError(f"Provider non supportato: {provider_type}")
            
        provider_class = providers[provider_type]
        provider = provider_class(api_key, **kwargs)
        return cls(config_manager, provider)

    def generate_analysis(self, user_request: str) -> Dict:
        """
        Genera una configurazione di analisi basata sulla richiesta dell'utente
        
        Args:
            user_request: Descrizione in linguaggio naturale dell'analisi desiderata
            
        Returns:
            Dict: Configurazione dell'analisi generata
        """
        # Prepara il prompt per l'AI
        system_prompt = self._create_system_prompt()
        
        # Genera la configurazione usando il provider
        try:
            config = self.provider.generate_analysis(system_prompt + "\n" + user_request)
            if config and self._validate_analysis_config(config):
                return config
            else:
                self.logger.error("Configurazione generata non valida")
                return None
                
        except Exception as e:
            self.logger.error(f"Errore nella generazione dell'analisi: {str(e)}")
            return None

    def _create_system_prompt(self) -> str:
        """Crea il prompt di sistema per l'AI"""
        # Leggi le istruzioni dal file
        instructions_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                                       'config', 'ai_analysis_instructions.txt')
        try:
            with open(instructions_path, 'r', encoding='utf-8') as f:
                analysis_instructions = f.read()
        except Exception as e:
            self.logger.error(f"Errore nella lettura delle istruzioni: {str(e)}")
            analysis_instructions = ""

        prompt = """Sei un assistente specializzato nella generazione di configurazioni di analisi dati.
        Devi seguire RIGOROSAMENTE le seguenti istruzioni per la generazione delle configurazioni:
        
        """
        
        # Aggiungi le istruzioni dettagliate
        prompt += analysis_instructions + "\n\n"
        
        prompt += "Puoi utilizzare i seguenti tipi di step per costruire pipeline di analisi:\n\n"
        
        # Aggiungi descrizione degli step disponibili
        for step_type, info in self.available_steps.items():
            prompt += f"- {step_type}: {info['description']}\n"
            prompt += f"  Parametri richiesti: {', '.join(info['required_params'])}\n\n"
        
        prompt += """
        Genera una configurazione di analisi che includa:
        1. Nome e descrizione dell'analisi
        2. Input dataframes necessari
        3. Una o più pipeline con step appropriati
        4. Output dataframes desiderati
        
        La configurazione deve essere in formato JSON valido e rispettare la struttura del file analysis_config.json
        """
        return prompt

    def _validate_analysis_config(self, config: Dict) -> bool:
        """
        Valida la configurazione dell'analisi generata
        
        Args:
            config: Configurazione da validare
            
        Returns:
            bool: True se la configurazione è valida
        """
        try:
            # Verifica presenza campi obbligatori
            required_fields = ["name", "description", "input_dataframes", "pipelines"]
            if not all(field in config for field in required_fields):
                return False
                
            # Valida ogni pipeline e i suoi step
            for pipeline in config["pipelines"]:
                if not self._validate_pipeline(pipeline):
                    return False
                    
            return True
            
        except Exception as e:
            self.logger.error(f"Errore nella validazione della configurazione: {str(e)}")
            return False

    def _validate_pipeline(self, pipeline: Dict) -> bool:
        """Valida una singola pipeline e i suoi step"""
        try:
            # Verifica presenza campi obbligatori della pipeline
            if not all(field in pipeline for field in ["name", "steps"]):
                return False
                
            # Valida ogni step della pipeline
            for step in pipeline["steps"]:
                if not self._validate_step(step):
                    return False
                    
            return True
            
        except Exception as e:
            self.logger.error(f"Errore nella validazione della pipeline: {str(e)}")
            return False

    def _validate_step(self, step: Dict) -> bool:
        """Valida un singolo step della pipeline"""
        try:
            # Verifica tipo step
            if "type" not in step or step["type"] not in self.available_steps:
                self.logger.error(f"Tipo step non valido: {step.get('type')}")
                return False
                
            # Verifica parametri richiesti per il tipo di step
            required_params = self.available_steps[step["type"]]["required_params"]
            
            # Per gli step di tipo load_input, i parametri possono essere sia nel campo parameters 
            # che direttamente nello step (retrocompatibilità)
            if step["type"] == "load_input":
                # Cerca i parametri sia nel campo parameters che direttamente nello step
                if "parameters" in step:
                    params_dict = step["parameters"]
                else:
                    params_dict = step.get("input", {})
                    
                if not all(param in params_dict for param in required_params):
                    self.logger.error(f"Parametri mancanti per step load_input: {required_params}")
                    return False
            else:
                # Per gli altri tipi di step, i parametri devono essere nel campo parameters
                if "parameters" not in step:
                    self.logger.error(f"Campo parameters mancante per step {step.get('type')}")
                    return False
                    
                if not all(param in step["parameters"] for param in required_params):
                    self.logger.error(f"Parametri mancanti per step {step.get('type')}: {required_params}")
                    return False
                
            return True
            
        except Exception as e:
            self.logger.error(f"Errore nella validazione dello step: {str(e)}")
            return False
