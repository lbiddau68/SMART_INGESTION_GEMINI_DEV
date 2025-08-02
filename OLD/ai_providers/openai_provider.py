import json
import logging
from typing import Dict, Optional
import openai
from .base_provider import AIProvider

class OpenAIProvider(AIProvider):
    """Provider per OpenAI (GPT-3.5, GPT-4)"""

    def __init__(self, api_key: str, model: str = "gpt-4", **kwargs):
        super().__init__(api_key, **kwargs)
        self.model = model
        openai.api_key = api_key
        self.logger = logging.getLogger(__name__)

    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        try:
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": "Generate analysis configuration"}
                ],
                temperature=0.2
            )
            
            content = response.choices[0].message.content
            if self.validate_response(content):
                return json.loads(content)
            return None
            
        except Exception as e:
            self.logger.error(f"Error generating analysis with OpenAI: {str(e)}")
            return None

    def validate_response(self, response: str) -> bool:
        try:
            # Verifica che la risposta sia JSON valido
            config = json.loads(response)
            
            # Verifica presenza campi obbligatori
            required_fields = ["name", "description", "input_dataframes", "pipelines"]
            return all(field in config for field in required_fields)
            
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON response from OpenAI")
            return False
        except Exception as e:
            self.logger.error(f"Error validating OpenAI response: {str(e)}")
            return False
