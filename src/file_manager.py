import os
import shutil
import yaml
import json

class FileManager:
    def __init__(self, config_dir="config"):
        self.config_dir = config_dir
        self.app_config = self._load_yaml(os.path.join(config_dir, "app_config.yaml"))
        self.aesthetic_rules = self._load_yaml(os.path.join(config_dir, "aesthetic_rules.yaml"))
        self.prompt_templates = self._load_yaml(os.path.join(config_dir, "prompt_templates.yaml"))
        self.workflow_nodes = self._load_yaml(os.path.join(config_dir, "workflow_nodes.yaml"))
        
        self.ensure_dirs()
        
    def _load_yaml(self, path):
        if not os.path.exists(path):
            raise FileNotFoundError(f"Configuration file not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def ensure_dirs(self):
        # Create output directories
        os.makedirs(self.app_config["output"]["generated"], exist_ok=True)
        os.makedirs(self.app_config["output"]["selected"], exist_ok=True)
        os.makedirs(self.app_config["output"]["rejected"], exist_ok=True)
        os.makedirs(self.app_config["output"]["best"], exist_ok=True)
        
        # Create reviews directories
        os.makedirs(self.app_config["reviews"]["json"], exist_ok=True)
        os.makedirs(self.app_config["reviews"]["markdown"], exist_ok=True)
        
        # Create other standard directories
        os.makedirs("workflows", exist_ok=True)
        os.makedirs("tasks", exist_ok=True)
        os.makedirs(os.path.dirname(self.app_config["logs"]["file"]), exist_ok=True)

    def save_image(self, image_data, task_name, iteration, candidate_idx, score=None):
        """Saves generated image file and returns path."""
        score_str = str(score) if score is not None else "pending"
        filename = f"{task_name}_iter{iteration:02d}_candidate{candidate_idx:02d}_{score_str}.png"
        filepath = os.path.join(self.app_config["output"]["generated"], filename)
        with open(filepath, "wb") as f:
            f.write(image_data)
        return filepath

    def rename_image_with_score(self, old_path, score):
        """Renames an image path to include the score after evaluation."""
        if not os.path.exists(old_path):
            return old_path
        dir_name = os.path.dirname(old_path)
        base_name = os.path.basename(old_path)
        
        # Find where to replace or append the score
        if "_pending.png" in base_name:
            new_base = base_name.replace("_pending.png", f"_{score}.png")
        else:
            # Strip extension and append score
            name_part, ext = os.path.splitext(base_name)
            # if already has a score, replace it
            parts = name_part.split("_")
            if len(parts) > 3 and parts[-1].isdigit():
                parts[-1] = str(score)
                new_base = "_".join(parts) + ext
            else:
                new_base = f"{name_part}_{score}{ext}"
                
        new_path = os.path.join(dir_name, new_base)
        # Rename on disk
        if old_path != new_path:
            shutil.move(old_path, new_path)
        return new_path

    def classify_image(self, image_path, passed):
        """Copies image to selected or rejected folder."""
        if not os.path.exists(image_path):
            return None
        dest_dir = self.app_config["output"]["selected"] if passed else self.app_config["output"]["rejected"]
        dest_path = os.path.join(dest_dir, os.path.basename(image_path))
        shutil.copy2(image_path, dest_path)
        return dest_path

    def save_best_image(self, image_path, task_name, score):
        """Copies best image to the output/best folder."""
        if not os.path.exists(image_path):
            return None
        filename = f"{task_name}_best_{score}.png"
        dest_path = os.path.join(self.app_config["output"]["best"], filename)
        shutil.copy2(image_path, dest_path)
        return dest_path

    def save_review(self, review_dict, task_name, iteration, candidate_idx):
        """Saves evaluation review in JSON and Markdown formats."""
        base_name = f"{task_name}_iter{iteration:02d}_candidate{candidate_idx:02d}"
        
        # Save JSON
        json_path = os.path.join(self.app_config["reviews"]["json"], f"{base_name}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(review_dict, f, ensure_ascii=False, indent=2)
            
        # Save Markdown
        md_path = os.path.join(self.app_config["reviews"]["markdown"], f"{base_name}.md")
        scores = review_dict.get("scores", {})
        
        strong_points = review_dict.get("strong_points", [])
        strong_str = "\n".join(f"- {p}" for p in strong_points) if strong_points else "None"
        
        issues = review_dict.get("issues", [])
        issues_str = "\n".join(f"- {i}" for i in issues) if issues else "None"
        
        improvements = review_dict.get("improvements", [])
        improvements_str = "\n".join(f"- {imp}" for imp in improvements) if improvements else "None"
        
        md_content = f"""# Review for {base_name}
        
## Score Summary
- **Total Score:** {review_dict.get('total_score', 0)} / 100
- **Passed:** {review_dict.get('passed', False)}
- **Critical Fail:** {review_dict.get('critical_fail', False)}

### Category Breakdown
- **Theme Interpretation:** {scores.get('theme_interpretation', 0)} / 20 (Min Req: 15)
- **Aesthetic Beauty:** {scores.get('aesthetic_beauty', 0)} / 20 (Min Req: 15)
- **Composition:** {scores.get('composition', 0)} / 15 (Min Req: 10)
- **Color Harmony:** {scores.get('color_harmony', 0)} / 10
- **Lighting & Atmosphere:** {scores.get('lighting_atmosphere', 0)} / 10
- **Originality:** {scores.get('originality', 0)} / 10
- **Emotional Depth:** {scores.get('emotional_depth', 0)} / 10
- **Technical Quality:** {scores.get('technical_quality', 0)} / 5

## Art Director's Comment
{review_dict.get('art_director_comment', 'No comments.')}

### Strong Points
{strong_str}

### Issues
{issues_str}

### Improvements Proposed
{improvements_str}

### Next Prompt Patches
```json
{json.dumps(review_dict.get('next_prompt_patch', {}), indent=2, ensure_ascii=False)}
```
"""
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)
            
        return json_path, md_path
