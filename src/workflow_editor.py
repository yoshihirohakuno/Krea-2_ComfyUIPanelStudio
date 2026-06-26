import json
import logging

logger = logging.getLogger("beauty_art_agent.workflow_editor")

class WorkflowEditor:
    def __init__(self, file_manager):
        self.file_manager = file_manager
        self.node_config = file_manager.workflow_nodes

    def edit_workflow(self, workflow_json, positive_prompt, negative_prompt, seed, width=1024, height=1024, lora_data=None):
        """Edits a workflow JSON in place with given parameters."""
        edited = json.loads(json.dumps(workflow_json))  # deep copy
        
        # 1. Find Sampler Node
        sampler_id = self._find_node_id(edited, "sampler")
        if sampler_id:
            seed_key = self.node_config["sampler"].get("seed_key", "seed")
            if seed_key in edited[sampler_id]["inputs"]:
                edited[sampler_id]["inputs"][seed_key] = seed
                logger.info(f"Updated sampler seed to {seed} in node {sampler_id}.")
        else:
            logger.warning("Sampler node not found in workflow.")
            
        # 2. Find CLIP Text Encode (Positive / Negative)
        pos_id = self._find_node_id(edited, "positive_prompt", sampler_id=sampler_id, sampler_input_key="positive")
        neg_id = self._find_node_id(edited, "negative_prompt", sampler_id=sampler_id, sampler_input_key="negative")
        
        if pos_id:
            input_key = self.node_config["positive_prompt"].get("input_key", "text")
            edited[pos_id]["inputs"][input_key] = positive_prompt
            logger.info(f"Updated positive prompt in node {pos_id}.")
        else:
            logger.warning("Positive prompt node not found.")
            
        if neg_id:
            input_key = self.node_config["negative_prompt"].get("input_key", "text")
            edited[neg_id]["inputs"][input_key] = negative_prompt
            logger.info(f"Updated negative prompt in node {neg_id}.")
        else:
            logger.warning("Negative prompt node not found.")
            
        # 3. Find Empty Latent Image (width, height)
        latent_id = self._find_node_id(edited, "empty_latent")
        if latent_id:
            w_key = self.node_config["empty_latent"].get("width_key", "width")
            h_key = self.node_config["empty_latent"].get("height_key", "height")
            if w_key in edited[latent_id]["inputs"]:
                edited[latent_id]["inputs"][w_key] = width
            if h_key in edited[latent_id]["inputs"]:
                edited[latent_id]["inputs"][h_key] = height
            logger.info(f"Updated empty latent size to {width}x{height} in node {latent_id}.")
        else:
            logger.warning("Empty latent image node not found.")
            
        # 4. Handle LoRA loader if requested
        if lora_data and isinstance(lora_data, dict) and lora_data.get("name"):
            lora_id = self._find_node_id(edited, "lora_loader")
            if lora_id:
                name_key = self.node_config["lora_loader"].get("lora_name_key", "lora_name")
                m_key = self.node_config["lora_loader"].get("strength_model_key", "strength_model")
                c_key = self.node_config["lora_loader"].get("strength_clip_key", "strength_clip")
                
                lora_name = lora_data.get("name")
                templates = self.file_manager.prompt_templates
                matched_lora = templates.get("krea2_loras", {}).get(lora_name)
                lora_filename = matched_lora.get("file") if matched_lora else lora_name
                
                edited[lora_id]["inputs"][name_key] = lora_filename
                edited[lora_id]["inputs"][m_key] = lora_data.get("strength", 0.8)
                edited[lora_id]["inputs"][c_key] = lora_data.get("strength", 0.8)
                logger.info(f"Updated LoRA loader node {lora_id} with file {lora_filename} and strength {lora_data.get('strength')}.")
            else:
                logger.warning("LoRA loader node requested but not found in workflow. Skipping LoRA injection.")
                
        return edited

    def _find_node_id(self, edited, node_type, sampler_id=None, sampler_input_key=None):
        config_node = self.node_config.get(node_type, {})
        
        # 1. Check if node_id is explicitly set
        if config_node.get("node_id") is not None:
            node_id = str(config_node["node_id"])
            if node_id in edited:
                return node_id
                
        # 2. Check title in _meta
        title = config_node.get("title")
        if title:
            for n_id, node in edited.items():
                if node.get("_meta", {}).get("title") == title:
                    return n_id
                    
        # 3. If trace via sampler is requested for CLIPTextEncode
        if sampler_id and sampler_input_key and sampler_id in edited:
            sampler_node = edited[sampler_id]
            input_val = sampler_node.get("inputs", {}).get(sampler_input_key)
            if isinstance(input_val, list) and len(input_val) == 2:
                connected_id = str(input_val[0])
                traced_id = self._trace_clip_encode(edited, connected_id)
                if traced_id:
                    return traced_id
                    
        # 4. Search by class_type
        class_type = config_node.get("class_type")
        if class_type:
            matching_ids = []
            for n_id, node in edited.items():
                if node.get("class_type") == class_type:
                    matching_ids.append(n_id)
                    
            if matching_ids:
                if len(matching_ids) == 1:
                    return matching_ids[0]
                else:
                    if class_type == "CLIPTextEncode":
                        if node_type == "positive_prompt":
                            return matching_ids[0]
                        elif node_type == "negative_prompt":
                            return matching_ids[1] if len(matching_ids) > 1 else matching_ids[0]
                    return matching_ids[0]
                    
        return None

    def _trace_clip_encode(self, edited, node_id):
        if node_id not in edited:
            return None
        node = edited[node_id]
        if node.get("class_type") == "CLIPTextEncode":
            return node_id
        inputs = node.get("inputs", {})
        for key, value in inputs.items():
            if isinstance(value, list) and len(value) == 2:
                target_id = str(value[0])
                res = self._trace_clip_encode(edited, target_id)
                if res:
                    return res
        return None
