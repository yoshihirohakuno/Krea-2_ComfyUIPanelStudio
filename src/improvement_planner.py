import logging

logger = logging.getLogger("beauty_art_agent.improvement_planner")

class ImprovementPlanner:
    def __init__(self, file_manager):
        self.file_manager = file_manager
        self.aesthetic_rules = file_manager.aesthetic_rules

    def plan_improvement(self, review_dict):
        """Processes the review from the previous run and compiles a prompt patch.

        Combines the AI director's patch suggestions with rule-based triggers.
        """
        patch = review_dict.get("next_prompt_patch", {})
        if not isinstance(patch, dict):
            patch = {}
            
        # Keep copy of suggestions
        add_pos = list(patch.get("add_positive", []))
        add_neg = list(patch.get("add_negative", []))
        
        scores = review_dict.get("scores", {})
        pass_limits = self.file_manager.aesthetic_rules.get("pass", {}).get("required", {})
        
        # 1. Theme expression (theme_interpretation)
        min_theme = pass_limits.get("theme_interpretation", 15)
        if scores.get("theme_interpretation", 0) < min_theme:
            logger.info("Theme interpretation score is low. Injecting theme improvement triggers.")
            add_pos.extend(["clear visual metaphor", "expressive symbolic form", "meaningful artistic expression"])
            
        # 2. Beauty (aesthetic_beauty)
        min_beauty = pass_limits.get("aesthetic_beauty", 15)
        if scores.get("aesthetic_beauty", 0) < min_beauty:
            logger.info("Aesthetic beauty score is low. Injecting beauty triggers.")
            add_pos.extend(["elegant composition", "refined details", "gallery-quality artwork", "poetic atmosphere"])
            
        # 3. Composition (composition)
        min_comp = pass_limits.get("composition", 10)
        if scores.get("composition", 0) < min_comp:
            logger.info("Composition score is low. Injecting composition triggers.")
            add_pos.extend(["balanced composition", "refined negative space", "clear focal point", "visual hierarchy"])
            
        # 4. Color harmony (color_harmony)
        if scores.get("color_harmony", 0) < 8:
            logger.info("Color harmony score is low. Injecting color triggers.")
            add_pos.extend(["harmonious muted palette", "subtle color gradation", "restrained color design"])
            
        # 5. Lighting (lighting_atmosphere)
        if scores.get("lighting_atmosphere", 0) < 8:
            logger.info("Lighting & atmosphere score is low. Injecting lighting triggers.")
            add_pos.extend(["soft diffused light", "cinematic but subtle lighting", "delicate shadow", "atmospheric glow"])
            
        # 6. Originality (originality)
        if scores.get("originality", 0) < 8:
            logger.info("Originality score is low. Injecting originality triggers.")
            add_pos.extend(["avoid cliché symbolism", "unexpected visual metaphor", "abstract poetic interpretation"])
            
        # De-duplicate lists preserving case
        add_pos = self._deduplicate(add_pos)
        add_neg = self._deduplicate(add_neg)
        
        patch["add_positive"] = add_pos
        patch["add_negative"] = add_neg
        
        logger.info(f"Planned prompt patches: {patch}")
        return patch

    def _deduplicate(self, items):
        seen = set()
        res = []
        for item in items:
            cleaned = item.strip().lower()
            if cleaned not in seen and cleaned:
                seen.add(cleaned)
                res.append(item.strip())
        return res
