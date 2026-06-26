import os
import json
import logging
import requests
from dotenv import load_dotenv

logger = logging.getLogger("beauty_art_agent.theme_interpreter")

class ThemeInterpreter:
    def __init__(self, file_manager):
        self.file_manager = file_manager
        self.app_config = file_manager.app_config
        
        # Load environment variables
        load_dotenv()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")

    def interpret(self, theme_data):
        """Interprets the theme using Ollama or Gemini and returns structured representation."""
        theme = theme_data.get("theme", "")
        desired_mood = theme_data.get("desired_mood", [])
        avoid = theme_data.get("avoid", [])
        style_direction = theme_data.get("style_direction", "")
        
        logger.info(f"Interpreting theme: '{theme}'")
        
        prompt = f"""User Theme: "{theme}"
Desired Moods: {json.dumps(desired_mood, ensure_ascii=False)}
Avoid Elements: {json.dumps(avoid, ensure_ascii=False)}
Style Direction: "{style_direction}"

Please interpret the above theme and convert it into a detailed aesthetic direction in English.
Provide the output ONLY as a raw, single JSON object (do not include markdown syntax, code block formatting, or extra text) with the following structure:
{{
  "core_concept": "A concise english description of the core aesthetic concept",
  "emotional_keywords": ["keyword1", "keyword2", ...],
  "visual_symbols": ["symbol1", "symbol2", ...],
  "composition": "Description of the composition (e.g. minimal, centered composition)",
  "color_palette": "Description of the color scheme and tones",
  "lighting": "Description of the lighting and atmosphere",
  "texture": "Description of the textures, details and medium representation",
  "avoid_visuals": ["literal representation of...", "text", "logos", ...]
}}
"""
        
        use_gemini = self.app_config["gemini"].get("use_gemini", False) and self.gemini_api_key
        
        if use_gemini:
            logger.info("Using Gemini API for theme interpretation.")
            response_text = self._call_gemini(prompt)
        else:
            logger.info("Using Ollama Local API for theme interpretation.")
            response_text = self._call_ollama(prompt)
            
        return self._parse_response(response_text, theme)

    def _call_ollama(self, prompt):
        base_url = self.app_config["ollama"]["base_url"]
        model = self.app_config["ollama"]["text_model"]
        url = f"{base_url}/api/generate"
        
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.3
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            return response.json().get("response", "")
        except Exception as e:
            logger.error(f"Failed to communicate with Ollama API: {e}")
            return ""

    def _call_gemini(self, prompt):
        model = self.app_config["gemini"]["model_name"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_api_key}"
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.3
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            res_json = response.json()
            # Extract content from response
            parts = res_json.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])
            return parts[0].get("text", "")
        except Exception as e:
            logger.error(f"Failed to communicate with Gemini API: {e}")
            return ""

    def _parse_response(self, text, original_theme):
        """Clean and parse response text into JSON dict."""
        if not text:
            return self._get_fallback_interpretation(original_theme)
            
        text = text.strip()
        # Remove Markdown code fence block wrappers if present
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```json") or lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        try:
            data = json.loads(text)
            logger.info("Successfully parsed theme interpretation JSON.")
            return data
        except Exception as e:
            logger.warning(f"Failed to parse JSON response. Text: '{text}'. Error: {e}")
            # Try a simple text search or return fallback
            return self._get_fallback_interpretation(original_theme)

    def _get_fallback_interpretation(self, original_theme):
        logger.warning("Using fallback theme interpretation.")
        return {
            "core_concept": f"A poetic abstract visual artwork representing {original_theme}",
            "emotional_keywords": ["quiet", "contemplative", "inner strength", "dignity"],
            "visual_symbols": ["abstract form", "luminous element", "soft mist", "empty space"],
            "composition": "minimal centered composition with refined negative space",
            "color_palette": "muted blue-gray, warm ivory, soft shadows",
            "lighting": "soft diffused light with subtle contrast",
            "texture": "delicate, painterly, atmospheric",
            "avoid_visuals": ["literal illustrations", "cliché symbolism", "text", "logos"]
        }
