import logging

logger = logging.getLogger("beauty_art_agent.prompt_builder")

class PromptBuilder:
    def __init__(self, file_manager):
        self.file_manager = file_manager
        self.templates = file_manager.prompt_templates

    def build_prompts(self, interpretation, task_data, prompt_patch=None):
        """Builds positive and negative prompts based on interpretation and optional patch."""
        # Load bases from templates or task overrides
        base_pos = task_data.get("base_positive", self.templates.get("base_positive", "")).strip()
        base_neg = task_data.get("base_negative", self.templates.get("base_negative", "")).strip()
        
        # 1. Art Type
        style_dir = task_data.get("style_direction", "fine art, poetic, elegant")
        art_type = "A poetic fine art image"
        if "photo" in style_dir.lower():
            art_type = "A fine art photograph"
        elif "painterly" in style_dir.lower() or "painting" in style_dir.lower():
            art_type = "A beautiful painterly art piece"
            
        # 2. Core Concept
        core_concept = interpretation.get("core_concept", "")
        
        # 3. Main visual metaphor (symbols)
        symbols = ", ".join(interpretation.get("visual_symbols", []))
        
        # 4. Composition
        composition = interpretation.get("composition", "")
        
        # 5. Color palette
        color_palette = interpretation.get("color_palette", "")
        
        # 6. Lighting
        lighting = interpretation.get("lighting", "")
        
        # 7. Texture
        texture = interpretation.get("texture", "")
        
        # 8. Mood (emotional keywords)
        mood = ", ".join(interpretation.get("emotional_keywords", []))
        
        # 9. LoRA triggers
        lora_trigger = ""
        lora_config = task_data.get("lora")
        if lora_config and isinstance(lora_config, dict):
            lora_name = lora_config.get("name")
            krea_loras = self.templates.get("krea2_loras", {})
            matched_lora = krea_loras.get(lora_name) or krea_loras.get(lora_name.replace("krea2_", ""))
            if matched_lora:
                lora_trigger = matched_lora.get("trigger", "")
            else:
                lora_trigger = lora_config.get("trigger", "")

        # Incorporate prompt patch if it exists (from feedback loop)
        if prompt_patch:
            if prompt_patch.get("adjust_composition"):
                composition = prompt_patch["adjust_composition"]
            if prompt_patch.get("adjust_palette"):
                color_palette = prompt_patch["adjust_palette"]
            if prompt_patch.get("adjust_lighting"):
                lighting = prompt_patch["adjust_lighting"]
            if prompt_patch.get("adjust_style"):
                # Append or override style direction
                style_adjust = prompt_patch["adjust_style"]
                art_type = f"{art_type} in {style_adjust} style"
            
            # Additional positive items
            add_pos = prompt_patch.get("add_positive", [])
            if add_pos:
                if isinstance(add_pos, list):
                    base_pos = base_pos + ", " + ", ".join(add_pos)
                elif isinstance(add_pos, str):
                    base_pos = base_pos + ", " + add_pos

        # Assemble positive parts
        if task_data.get("use_direct_prompt", False) or "krea2" in task_data.get("task_name", "").lower():
            # For Krea2 or direct prompt tasks, avoid verbose LLM interpretation wrapping
            pos_parts = [base_pos]
            if lora_trigger:
                pos_parts.append(lora_trigger)
            pos_prompt = ". ".join([p.strip() for p in pos_parts if p.strip()])
        else:
            pos_parts = [
                f"{art_type} expressing {core_concept}",
                symbols,
                composition,
                color_palette,
                lighting,
                texture,
                mood,
                base_pos
            ]
            if lora_trigger:
                pos_parts.append(lora_trigger)
            pos_prompt = ", ".join([p.strip() for p in pos_parts if p.strip()])
        pos_prompt = " ".join(pos_prompt.split())
        pos_prompt = pos_prompt.replace(", ,", ",").replace(",,", ",")
        while ",," in pos_prompt:
            pos_prompt = pos_prompt.replace(",,", ",")
        
        # Build negative prompt
        neg_parts = [base_neg]
        
        # Task avoid list
        task_avoid = task_data.get("avoid", [])
        if task_avoid:
            neg_parts.extend(task_avoid)
            
        # Interpreter avoid list
        interpreter_avoid = interpretation.get("avoid_visuals", [])
        if interpreter_avoid:
            neg_parts.extend(interpreter_avoid)
            
        # Patch negative list
        if prompt_patch:
            add_neg = prompt_patch.get("add_negative", [])
            if add_neg:
                if isinstance(add_neg, list):
                    neg_parts.extend(add_neg)
                elif isinstance(add_neg, str):
                    neg_parts.append(add_neg)
                    
        # Clean and join negative
        neg_prompt = ", ".join([n.strip() for n in neg_parts if n.strip()])
        neg_prompt = " ".join(neg_prompt.split())
        neg_prompt = neg_prompt.replace(", ,", ",").replace(",,", ",")
        while ",," in neg_prompt:
            neg_prompt = neg_prompt.replace(",,", ",")

        logger.info("Generated positive and negative prompts.")
        logger.debug(f"Positive Prompt: {pos_prompt}")
        logger.debug(f"Negative Prompt: {neg_prompt}")
        
        return pos_prompt, neg_prompt
