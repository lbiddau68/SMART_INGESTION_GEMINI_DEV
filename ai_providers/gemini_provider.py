import json
import logging
import os
from typing import Dict, Optional, Any, List
from PIL import Image
import google.generativeai as genai
from .base_provider import AIProvider

class GeminiProvider(AIProvider):
    """Provider per Google Gemini"""

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash-latest"):
        """
        Inizializza il provider Gemini.
        
        Args:
            api_key: API key per Gemini
            model: Nome del modello da utilizzare (default: gemini-1.5-flash-latest)
        """
        """
        Inizializza il provider Gemini.
        
        Args:
            api_key: API key per Gemini
            model: Nome del modello da utilizzare (default: gemini-1.0-pro)
        """
        self.logger = logging.getLogger(__name__)
        genai.configure(api_key=api_key)
        
        # Carica la configurazione dei modelli
        models_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'gemini_models.json')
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

    def generate_analysis(self, prompt: str, system_prompt: Optional[str] = None) -> Optional[Dict]:
        """
        Genera un'analisi da un prompt testuale.
        Questo metodo è un wrapper per generate_multimodal_analysis.
        """
        # Il prompt testuale è semplicemente un caso speciale di prompt multimodale
        return self.generate_multimodal_analysis([prompt], system_prompt=system_prompt)

    def generate_multimodal_analysis(self, prompt_parts: List[Any], system_prompt: Optional[str] = None) -> Optional[Dict]:
        """
        Genera un'analisi da un prompt multimodale (testo e/o immagini).

        Args:
            prompt_parts: Una lista di parti del prompt (stringhe o oggetti PIL.Image).
            system_prompt: Il prompt di sistema da usare.

        Returns:
            Un dizionario con il risultato dell'analisi o None in caso di errore.
        """
        try:
            # Se non viene fornito un system_prompt specifico, usa quello di default.
            if system_prompt is None:
                system_prompt = self._build_prompt()

            # Aggiunge il system prompt e le istruzioni JSON all'inizio delle parti del prompt
            final_prompt_parts = [f"{system_prompt}\n\nAnalisi richiesta:"] + prompt_parts + ["\n\nIMPORTANTE: La tua risposta deve contenere ESCLUSIVAMENTE il codice JSON, senza alcuna formattazione aggiuntiva, commenti, o testo esplicativo come 'ecco il JSON richiesto'."]

            # Genera la risposta con parametri per gestire risposte lunghe
            generation_config = {
                "temperature": 0.1,
                "max_output_tokens": 8192,
                "candidate_count": 1
            }

            response = self.model.generate_content(
                final_prompt_parts,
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

                self.logger.info("✅ Risposta JSON analizzata con successo.")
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
        Sei un assistente AI esperto nella generazione di codice e analisi di dati. 
        Il tuo compito è analizzare le richieste e fornire risposte strutturate in formato JSON.
        Attieniti scrupolosamente alle istruzioni fornite nel prompt dell'utente.
        La tua risposta DEVE essere unicamente un oggetto JSON valido, senza commenti o testo aggiuntivo.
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
