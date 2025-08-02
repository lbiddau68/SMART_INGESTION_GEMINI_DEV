import json
import logging
from typing import Dict, Optional
import anthropic
from .base_provider import AIProvider

class AnthropicProvider(AIProvider):
    """Provider per Anthropic (Claude)"""

    def __init__(self, api_key: str, model: str = "claude-2", **kwargs):
        super().__init__(api_key, **kwargs)
        self.model = model
        self.client = anthropic.Client(api_key)
        self.logger = logging.getLogger(__name__)

    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{
                    "role": "user",
                    "content": f"{prompt}\nGenerate analysis configuration"
                }]
            )
            
            content = response.content[0].text
            if self.validate_response(content):
                return json.loads(content)
            return None
            
        except Exception as e:
            self.logger.error(f"Error generating analysis with Anthropic: {str(e)}")
            return None

    def validate_response(self, response: str) -> bool:
        try:
            # Verifica che la risposta sia JSON valido
            config = json.loads(response)
            
            # Verifica presenza campi obbligatori
            required_fields = ["name", "description", "input_dataframes", "pipelines"]
            return all(field in config for field in required_fields)
            
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON response from Anthropic")
            return False
        except Exception as e:
            self.logger.error(f"Error validating Anthropic response: {str(e)}")
            return False
