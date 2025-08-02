import json
import logging
import os
from typing import Dict, Optional, Any
import google.generativeai as genai
from .base_provider import AIProvider

class GeminiProvider(AIProvider):
    """Provider per Google Gemini"""

    def __init__(self, api_key: str, model: str = "gemini-1.0-pro"):
        """
        Inizializza il provider Gemini.
        
        Args:
            api_key: API key per Gemini
            model: Nome del modello da utilizzare (default: gemini-1.0-pro)
        """
        self.logger = logging.getLogger(__name__)
        genai.configure(api_key=api_key)
        
        # Carica la configurazione dei modelli
        models_config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'config', 'gemini_models.json')
        with open(models_config_path, 'r') as f:
            self.models_config = json.load(f)['models']
            
        # Verifica che il modello sia supportato
        if model not in self.models_config:
            raise ValueError(f"Modello {model} non supportato. Modelli disponibili: {list(self.models_config.keys())}")
            
        self.model_name = model
        self.model_config = self.models_config[model]
        
        # Configura il modello
        generation_config = {
            "temperature": 0.1,
            "top_p": 0.8,
            "top_k": 40,
            "max_output_tokens": min(8192, self.model_config['max_tokens']),
        }
        
        # Safety settings per Gemini 1.5
        safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE",
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE",
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE",
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE",
            },
        ]
        
        # Inizializza il modello
        self.model = genai.GenerativeModel(
            model_name=self.model_name,
            generation_config=generation_config,
            safety_settings=safety_settings
        )

    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        try:
            system_prompt = self._build_prompt()

            # Combina il system prompt con il prompt dell'utente
            full_prompt = f"{system_prompt}\n\nAnalisi richiesta: {prompt}\n\nRicorda: rispondi SOLO con il JSON, senza commenti o spiegazioni."
            
            # Genera la risposta con parametri per gestire risposte lunghe
            generation_config = {
                "temperature": 0.1,
                "max_output_tokens": 8192,  
                "candidate_count": 1
            }

            response = self.model.generate_content(
                full_prompt,
                generation_config=generation_config,
                safety_settings=self.model._safety_settings,
                stream=True
            )

            # Raccoglie tutti i chunk della risposta
            full_response = ""
            for chunk in response:
                if chunk.text:
                    full_response += chunk.text

            # Log della risposta raw
            self.logger.info(f"Risposta raw da Gemini: {full_response}")
            
            # Cerca di estrarre il JSON dalla risposta
            json_str = full_response
            if "```json" in json_str:
                json_str = json_str.split("```json")[1]
            if "```" in json_str:
                json_str = json_str.split("```")[0]
            
            # Pulisce eventuali caratteri di formattazione
            json_str = json_str.strip()
            
            try:
                # Prova a parsare il JSON
                config = json.loads(json_str)
                self.logger.info(f"Risposta pulita: {json.dumps(config, indent=2)}")
                
                # Analizza la struttura della configurazione
                self.logger.info("🔍 Analisi struttura configurazione:")
                
                # Input Dataframes
                self.logger.info("📊 Input Dataframes:")
                for df in config.get("input_dataframes", []):
                    self.logger.info(f"  - {df.get('name')}: {df.get('dataframe')}")
                    if "schema" in df:
                        self.logger.info(f"    Schema: {len(df['schema'].get('fields', []))} campi")
                
                # Pipeline
                self.logger.info("🔄 Pipeline:")
                for pipeline in config.get("pipelines", []):
                    self.logger.info(f"  Pipeline: {pipeline.get('name')}")
                    self.logger.info(f"  Input iniziale: {pipeline.get('input')}")
                    
                    for i, step in enumerate(pipeline.get("steps", []), 1):
                        self.logger.info(f"  Step {i}: {step.get('name')} ({step.get('type')})")
                        self.logger.info(f"    Input:")
                        for k, v in step.get("input", {}).items():
                            self.logger.info(f"      - {k}: {v}")
                        self.logger.info(f"    Output:")
                        for k, v in step.get("output", {}).items():
                            self.logger.info(f"      - {k}: {v}")
                
                # Output Dataframes
                self.logger.info("📈 Output Dataframes:")
                for df in config.get("output_dataframes", []):
                    self.logger.info(f"  - {df.get('name')}: {df.get('dataframe')}")
                    self.logger.info(f"    input_name: {df.get('input_name')}")
                
                self.logger.info("✅ Generazione configurazione completata")
                
                return config
                
            except json.JSONDecodeError as e:
                self.logger.error(f"Risposta non è un JSON valido: {str(e)}")
                self.logger.error("Risposta non valida")
                return None
                
        except Exception as e:
            self.logger.error(f"Errore durante la generazione: {str(e)}")
            return None

    def _build_prompt(self) -> str:
        """Costruisce il prompt di sistema per l'AI"""
        return """
        Genera una configurazione per un'analisi dati che calcola metriche aggregate per profilo e tipo di policy.

        ATTENZIONE: La pipeline DEVE INIZIARE con due step di tipo load_input, uno per ogni file di input.
        Questi step sono OBBLIGATORI e devono essere i PRIMI nella lista degli steps.

        Regole per gli step di load_input:
        1. I parametri devono includere SOLO:
           - input_name: nome del dataframe di input
           - input_file: nome del file CSV da caricare (mantenere il timestamp)
           - input_schema: schema con i campi del file
           - input_variable: nome della variabile dataframe (uguale a input_name)
           - output_dataframe: nome del dataframe di output (uguale a input_name)

        2. NON includere altri campi nei parametri degli step di load_input
        3. Gli step di load_input devono essere i PRIMI nella pipeline
        4. input_name, input_variable e output_dataframe devono avere lo stesso valore

        Input files disponibili:
        1. policy_profile_table_tot_20250113_112041.csv:
           - Colonne: profile_name, policy_id, schema_name, view_name, project_id, retention, retention_frequency, data_quality
           - Tipo dati: tutti string

        2. policy_results_tot_20250113_111325.csv:
           - Colonne: profile_name, schema_name, view_name, project_id, policy_id, policy_type, column_name, visibility, mask, anonym, row_level, table_pol, schema_pol
           - Tipo dati: tutti string

        La pipeline deve:
        1. INIZIARE con due step di load_input per caricare entrambi i file
        2. Fare join tra le tabelle su policy_id
        3. Calcolare metriche di successo/fallimento
        4. Aggregare per profilo e tipo

        Genera una configurazione JSON completa che segue queste specifiche.
        """

    def validate_response(self, response: str) -> bool:
        """
        Valida la risposta dell'AI
        
        Args:
            response: Risposta da validare
            
        Returns:
            bool: True se la risposta è valida
        """
        try:
            # Verifica che la risposta sia un JSON valido
            config = json.loads(response)
            
            # Verifica la presenza dei campi obbligatori
            required_fields = ["name", "description", "input_dataframes", "pipelines"]
            for field in required_fields:
                if field not in config:
                    self.logger.error(f"Campo obbligatorio mancante: {field}")
                    return False
                    
            # Verifica che input_dataframes sia una lista
            if not isinstance(config["input_dataframes"], list):
                self.logger.error("input_dataframes deve essere una lista")
                return False
                
            # Verifica che pipelines sia una lista
            if not isinstance(config["pipelines"], list):
                self.logger.error("pipelines deve essere una lista")
                return False
                
            return True
            
        except json.JSONDecodeError:
            self.logger.error("Risposta non è un JSON valido")
            return False
        except Exception as e:
            self.logger.error(f"Errore nella validazione: {str(e)}")
            return False
