from __future__ import annotations
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from tenacity import retry, stop_after_attempt, wait_exponential

DEFAULT_MODEL = 'gemini-3.1-flash-lite'
LIVE_MODEL = os.getenv('GEMINI_LIVE_MODEL', 'gemini-live-2.5-flash-preview')

class GeminiClient:
    def __init__(self):
        self.api_key = os.getenv('GEMINI_API_KEY')
        self.model = os.getenv('GEMINI_MODEL', DEFAULT_MODEL)
        self.enabled = bool(self.api_key)

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=0.2, min=0.2, max=1))
    def generate(self, prompt: str) -> str:
        if not self.enabled:
            raise RuntimeError('gemini disabled: GEMINI_API_KEY missing')
        model = urllib.parse.quote(self.model, safe='')
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(self.api_key)}'
        payload = json.dumps({
            'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'temperature': 0.4, 'maxOutputTokens': 300},
        }).encode('utf-8')
        req = urllib.request.Request(url, data=payload, headers={'content-type': 'application/json'}, method='POST')
        with urllib.request.urlopen(req, timeout=float(os.getenv('GEMINI_TIMEOUT_SECONDS', '8'))) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        try:
            return data['candidates'][0]['content']['parts'][0].get('text', '')
        except (KeyError, IndexError, TypeError):
            return ''

gemini = GeminiClient()
