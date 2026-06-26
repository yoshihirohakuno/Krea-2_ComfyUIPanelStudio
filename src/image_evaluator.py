import os
import json
import base64
import logging
import requests
from dotenv import load_dotenv

logger = logging.getLogger("beauty_art_agent.image_evaluator")

class ImageEvaluator:
    def __init__(self, file_manager):
        self.file_manager = file_manager
        self.app_config = file_manager.app_config
        self.aesthetic_rules = file_manager.aesthetic_rules
        
        # Load environment variables
        load_dotenv()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")

    def evaluate_image(self, image_path, theme_data, interpretation, target_score=85, simulation_mode=False):
        """Evaluates image aesthetic and thematic accuracy.

        Returns review dict.
        """
        logger.info(f"Evaluating image: {image_path}")
        
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found for evaluation: {image_path}")
            
        # Base64 encode the image
        with open(image_path, "rb") as f:
            img_bytes = f.read()
        img_base64 = base64.b64encode(img_bytes).decode("utf-8")
        
        theme = theme_data.get("theme", "")
        concept_summary = json.dumps(interpretation, ensure_ascii=False, indent=2)
        
        prompt = f"""あなたは現代アート、写真、絵画、ビジュアルデザインに詳しいアートディレクターです。
この画像を「美しさをテーマにしたアート作品」として評価してください。

ユーザーのテーマ:
{theme}

AIが解釈したコンセプト:
{concept_summary}

評価目的:
- テーマを深くくみ取れているか
- 見た瞬間に美しさや余韻があるか
- 構図、色、光、空気感が優れているか
- 次回生成で改善できる点を見つける

評価項目:
1. theme_interpretation 20点
2. aesthetic_beauty 20点
3. composition 15点
4. color_harmony 10点
5. lighting_atmosphere 10点
6. originality 10点
7. emotional_depth 10点
8. technical_quality 5点

以下のJSON形式だけで回答してください。余分な説明やMarkdownコードブロック記号は一切含めないでください。

{{
  "total_score": 0,
  "scores": {{
    "theme_interpretation": 0,
    "aesthetic_beauty": 0,
    "composition": 0,
    "color_harmony": 0,
    "lighting_atmosphere": 0,
    "originality": 0,
    "emotional_depth": 0,
    "technical_quality": 0
  }},
  "critical_fail": false,
  "art_director_comment": "コメント文",
  "strong_points": ["良かった点1", "良かった点2"],
  "issues": ["改善が必要な点1", "改善が必要な点2"],
  "improvements": ["次回プロンプトへの具体的な改善指示1", "次回プロンプトへの具体的な改善指示2"],
  "next_prompt_patch": {{
    "add_positive": ["追加したいポジティブワード1", "追加したいポジティブワード2"],
    "add_negative": ["追加したいネガティブワード1"],
    "adjust_style": "スタイルの調整（例：fine art photography, minimal sketchなど）",
    "adjust_composition": "構図の調整",
    "adjust_palette": "色調の調整",
    "adjust_lighting": "光の調整"
  }}
}}
"""
        
        # Determine mode
        use_gemini = self.app_config["gemini"].get("use_gemini", False) and self.gemini_api_key
        
        if simulation_mode:
            logger.info("Simulation mode enabled. Generating mock evaluation.")
            review_dict = self._get_mock_evaluation(theme, target_score)
        else:
            if use_gemini:
                logger.info("Using Gemini Vision API for evaluation.")
                response_text = self._call_gemini_vision(prompt, img_base64)
            else:
                logger.info("Using Ollama Vision API for evaluation.")
                response_text = self._call_ollama_vision(prompt, img_base64)
                
            review_dict = self._parse_evaluation(response_text, theme, target_score)
            
        # Post-process and enforce evaluation rules locally to be 100% compliant with configurations
        review_dict = self._enforce_rules(review_dict, target_score)
        return review_dict

    def _call_ollama_vision(self, prompt, img_base64):
        base_url = self.app_config["ollama"]["base_url"]
        model = self.app_config["ollama"]["vision_model"]
        url = f"{base_url}/api/chat"
        
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                    "images": [img_base64]
                }
            ],
            "stream": False,
            "options": {
                "temperature": 0.2
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            res_json = response.json()
            return res_json.get("message", {}).get("content", "")
        except Exception as e:
            logger.error(f"Failed to communicate with Ollama Vision API: {e}")
            return ""

    def _call_gemini_vision(self, prompt, img_base64):
        model = self.app_config["gemini"]["model_name"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_api_key}"
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                          "inlineData": {
                            "mimeType": "image/png",
                            "data": img_base64
                          }
                        }
                    ]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            res_json = response.json()
            parts = res_json.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])
            return parts[0].get("text", "")
        except Exception as e:
            logger.error(f"Failed to communicate with Gemini Vision API: {e}")
            return ""

    def _parse_evaluation(self, text, theme, target_score):
        """Clean and parse JSON from the model's text response."""
        if not text:
            return self._get_mock_evaluation(theme, target_score)
            
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```json") or lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        try:
            return json.loads(text)
        except Exception as e:
            logger.warning(f"Failed to parse evaluation response: {e}. Raw response: {text}")
            return self._get_mock_evaluation(theme, target_score)

    def _enforce_rules(self, review, target_score):
        """Recalculates total score and checks required score limits from configuration."""
        scores = review.get("scores", {})
        
        # Fallback fields if missing
        required_keys = [
            "theme_interpretation", "aesthetic_beauty", "composition",
            "color_harmony", "lighting_atmosphere", "originality",
            "emotional_depth", "technical_quality"
        ]
        for key in required_keys:
            if key not in scores:
                scores[key] = 0
                
        # Enforce total_score is actual sum
        total_score = sum(scores.values())
        review["total_score"] = total_score
        
        # Load targets from config
        pass_config = self.aesthetic_rules.get("pass", {})
        config_target = pass_config.get("target_score", target_score)
        req_scores = pass_config.get("required", {})
        
        # Validate criteria
        passed = True
        
        # Guard against mock evaluations or geometric mock fallbacks:
        # If the comment contains mock-related terms, or if the score breakdown is exactly a static pattern, reject it.
        art_comm = review.get("art_director_comment", "").lower()
        if "mock critique" in art_comm or "visual components represent standard" in art_comm or "mock" in art_comm:
            review["critical_fail"] = True
            logger.warning("Detected mock critique comment. Enforcing critical fail.")

        if total_score < config_target:
            passed = False
            
        # Check sub-score constraints
        for metric, min_val in req_scores.items():
            if scores.get(metric, 0) < min_val:
                passed = False
                logger.info(f"Failed pass constraint for {metric}: got {scores.get(metric, 0)}, need {min_val}")
                
        if review.get("critical_fail", False):
            passed = False
            logger.info("Failed due to critical fail flag.")
            
        review["passed"] = passed
        review["scores"] = scores
        return review

    def _get_mock_evaluation(self, theme, target_score):
        """Generates random mock evaluations for simulation purposes."""
        import random
        # Randomly choose scores
        theme_int = random.randint(12, 19)
        aesthetic = random.randint(12, 19)
        composition = random.randint(9, 14)
        color = random.randint(6, 9)
        lighting = random.randint(6, 9)
        org = random.randint(6, 9)
        emotion = random.randint(6, 9)
        tech = random.randint(3, 5)
        
        scores = {
            "theme_interpretation": theme_int,
            "aesthetic_beauty": aesthetic,
            "composition": composition,
            "color_harmony": color,
            "lighting_atmosphere": lighting,
            "originality": org,
            "emotional_depth": emotion,
            "technical_quality": tech
        }
        
        total = sum(scores.values())
        passed = total >= target_score and theme_int >= 15 and aesthetic >= 15 and composition >= 10
        
        # Generate some hypothetical feedback
        improvements = []
        add_pos = []
        if theme_int < 16:
            improvements.append("The central motif should express the core concept more symbolically.")
            add_pos.extend(["symbolic forms", "poetic atmosphere"])
        if composition < 11:
            improvements.append("Refine the composition rule and leave more negative space.")
            add_pos.append("minimal composition with refined negative space")
        if aesthetic < 16:
            improvements.append("Enhance details to gallery-quality visual artwork.")
            add_pos.append("fine art gallery quality")
            
        return {
            "total_score": total,
            "passed": passed,
            "scores": scores,
            "critical_fail": False,
            "art_director_comment": f"A mock critique for the theme '{theme}'. The visual components represent standard aesthetic layouts, but require refinement to meet the target quality.",
            "strong_points": ["Muted palette feels elegant", "Lighting has soft transitions"],
            "issues": ["Composition is slightly cluttered", "Symbolism is somewhat cliché"],
            "improvements": improvements if improvements else ["Refine prompt clarity"],
            "next_prompt_patch": {
                "add_positive": add_pos,
                "add_negative": ["literal depiction", "cluttered composition"],
                "adjust_style": "fine art painting style",
                "adjust_composition": "refined minimalist composition with negative space",
                "adjust_palette": "harmonious muted palette",
                "adjust_lighting": "soft diffused light with delicate shadows"
            }
        }
