from abc import ABC, abstractmethod
from typing import Dict, Optional

class AIProvider(ABC):
    """Interfaccia base per i provider AI"""

    def __init__(self, api_key: str, **kwargs):
        self.api_key = api_key
        self.additional_config = kwargs

    @abstractmethod
    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        """
        Genera una configurazione di analisi usando l'AI
        
        Args:
            prompt: Prompt per l'AI
            
        Returns:
            Optional[Dict]: Configurazione generata o None in caso di errore
        """
        pass

    @abstractmethod
    def validate_response(self, response: str) -> bool:
        """
        Valida la risposta dell'AI
        
        Args:
            response: Risposta da validare
            
        Returns:
            bool: True se la risposta è valida
        """
        pass
