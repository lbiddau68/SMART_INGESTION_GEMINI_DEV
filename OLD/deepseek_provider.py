import json
import logging
from typing import Dict, Optional
from openai import OpenAI
from .base_provider import AIProvider

class DeepSeekProvider(AIProvider):
    """Provider per DeepSeek v3"""

    def __init__(self, api_key: str, model: str = "deepseek-chat", **kwargs):
        super().__init__(api_key, **kwargs)
        self.model = model
        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com"
        )
        self.logger = logging.getLogger(__name__)

    def generate_analysis(self, prompt: str) -> Optional[Dict]:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": """Sei un generatore di configurazioni per analisi dati. Genera SOLO JSON valido con questa struttura:

{
  "name": "nome analisi",
  "description": "descrizione analisi",
  "input_dataframes": [
    {
      "id": "input_1",
      "name": "nome input",
      "file": "nome_file.csv",
      "description": "descrizione input",
      "dataframe": "df_nome",
      "query": "",
      "schema": {
        "fields": [
          {
            "name": "nome_colonna",
            "type": "tipo_dato",
            "description": "descrizione colonna"
          }
        ]
      }
    }
  ],
  "pipelines": [
    {
      "name": "nome pipeline",
      "steps": [
        {
          "type": "tipo_step",
          "parameters": {
            "param1": "valore1",
            "param2": "valore2"
          }
        }
      ]
    }
  ],
  "output_dataframes": [
    {
      "id": "output_1",
      "name": "nome output",
      "description": "descrizione output",
      "dataframe": "df_output",
      "schema": {
        "fields": [
          {
            "name": "nome_colonna",
            "type": "tipo_dato",
            "description": "descrizione colonna"
          }
        ]
      }
    }
  ]
}

REGOLE:
1. Rispondi SOLO con JSON valido, senza markdown o testo aggiuntivo
2. Usa ESATTAMENTE i nomi di file forniti nel prompt
3. Non inventare nomi di colonne
4. Ogni step deve avere type e parameters
5. I tipi di step disponibili sono: load_input, transform, join, group_by, count
6. Segui ESATTAMENTE la struttura JSON mostrata"""
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.2,
                max_tokens=2000
            )
            
            content = response.choices[0].message.content
            self.logger.info(f"DeepSeek response: {content}")
            
            # Estrai il JSON dal blocco di codice markdown se presente
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # Rimuovi eventuali commenti o testo aggiuntivo
            lines = content.split('\n')
            json_lines = []
            in_json = False
            
            for line in lines:
                line = line.strip()
                if line.startswith('{'):
                    in_json = True
                if in_json:
                    json_lines.append(line)
                if line.endswith('}'):
                    in_json = False
            
            content = '\n'.join(json_lines)
            
            try:
                # Prima prova a parsare il JSON così com'è
                config = json.loads(content)
            except json.JSONDecodeError as e:
                self.logger.error(f"Error parsing JSON: {str(e)}")
                try:
                    # Se fallisce, prova a pulire ulteriormente il testo
                    import re
                    # Rimuovi commenti in stile JSON
                    content = re.sub(r'//.*?\n|/\*.*?\*/', '', content, flags=re.S)
                    # Rimuovi spazi extra e newline
                    content = re.sub(r'\s+', ' ', content).strip()
                    config = json.loads(content)
                except Exception as e2:
                    self.logger.error(f"Error parsing cleaned JSON: {str(e2)}")
                    return None
            
            if self.validate_response(config):
                return config
            return None
            
        except Exception as e:
            self.logger.error(f"Error making request to DeepSeek API: {str(e)}")
            return None

    def validate_response(self, content: str) -> bool:
        """Valida che la risposta sia un JSON valido con la struttura corretta"""
        try:
            config = json.loads(content)
            required_fields = ["name", "description", "input_dataframes", "pipelines", "output_dataframes"]
            return all(field in config for field in required_fields)
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON in response")
            return False
        except Exception as e:
            self.logger.error(f"Error validating response: {str(e)}")
            return False
