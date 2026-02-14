import subprocess
import json
import os
from django.conf import settings
import requests # Keep for OpenAI if needed, or remove if unused

class LLMClient:
    def __init__(self, provider="ollama"):
        self.provider = provider
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "phi3" 
        
        self.ollama_url = "http://localhost:11434/api"
        # Explicit path to curl to avoid alias issues
        self.curl_path = r"C:\Windows\System32\curl.exe"

        if provider == "openai":
            self.model = "gpt-4o-mini"
            if not self.api_key:
                print("Warning: OPENAI_API_KEY not found.")

    def _run_curl(self, endpoint, payload):
        """Helper to run curl via subprocess"""
        try:
            cmd = [
                self.curl_path,
                "-s", "-X", "POST",
                f"{self.ollama_url}/{endpoint}",
                "-H", "Content-Type: application/json",
                "-d", json.dumps(payload)
            ]
            # Capture output
            result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', timeout=300)
            if result.returncode != 0:
                print(f"Curl Error: {result.stderr}")
                raise Exception(f"Curl failed with code {result.returncode}")
            return json.loads(result.stdout)
        except Exception as e:
            print(f"Subprocess Error: {e}")
            raise

    def generate_response(self, system_prompt, user_prompt, temperature=0.0):
        try:
            if self.provider == "ollama":
                payload = {
                    "model": self.model,
                    "messages": [
                        {'role': 'system', 'content': system_prompt},
                        {'role': 'user', 'content': user_prompt}
                    ],
                    "stream": False,
                    "options": {"temperature": temperature}
                }
                response = self._run_curl("chat", payload)
                return response['message']['content']
            
            elif self.provider == "openai":
                # Fallback to requests for OpenAI (external)
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": temperature
                }
                response = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=60)
                response.raise_for_status()
                return response.json()['choices'][0]['message']['content']
                
        except Exception as e:
            print(f"LLM Generation Error: {e}")
            return f"Error communicating with AI: {e}"

    def get_embedding(self, text):
        try:
            if self.provider == "ollama":
                payload = {
                    "model": self.model,
                    "prompt": text
                }
                response = self._run_curl("embeddings", payload)
                return response['embedding']
            
            elif self.provider == "openai":
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "input": text,
                    "model": "text-embedding-3-small"
                }
                response = requests.post("https://api.openai.com/v1/embeddings", headers=headers, json=payload, timeout=30)
                response.raise_for_status()
                return response.json()['data'][0]['embedding']
                
        except Exception as e:
            print(f"Embedding Error: {e}")
            return []
