import json
import logging
from typing import Dict, Optional
import google.generativeai as genai
from .base_provider import AIProvider

class GoogleAIProvider(AIProvider):
    """Provider per Google AI (Gemini)"""

    def __init__(self, api_key: str, model: str = "gemini-pro", **kwargs):
        super().__init__(api_key, **kwargs)
        self.model = model
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model)
        self.logger = logging.getLogger(__name__)

    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        try:
            response = self.model.generate_content(
                f"{prompt}\nGenerate analysis configuration"
            )
            
            content = response.text
            if self.validate_response(content):
                return json.loads(content)
            return None
            
        except Exception as e:
            self.logger.error(f"Error generating analysis with Google AI: {str(e)}")
            return None

    def validate_response(self, response: str) -> bool:
        try:
            # Verifica che la risposta sia JSON valido
            config = json.loads(response)
            
            # Verifica presenza campi obbligatori
            required_fields = ["name", "description", "input_dataframes", "pipelines"]
            return all(field in config for field in required_fields)
            
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON response from Google AI")
            return False
        except Exception as e:
            self.logger.error(f"Error validating Google AI response: {str(e)}")
            return False
