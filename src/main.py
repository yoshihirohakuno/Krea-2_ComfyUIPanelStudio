import os
import json
import argparse
import random
import sys
from logger import setup_logger
from file_manager import FileManager
from theme_interpreter import ThemeInterpreter
from prompt_builder import PromptBuilder
from workflow_editor import WorkflowEditor
from comfy_client import ComfyClient
from image_evaluator import ImageEvaluator
from improvement_planner import ImprovementPlanner

def parse_args():
    parser = argparse.ArgumentParser(description="Beauty Art Agent CLI")
    parser.add_argument("--task", type=str, help="Path to task JSON file")
    parser.add_argument("--theme", type=str, help="Direct theme text to generate")
    parser.add_argument("--candidates", type=int, help="Number of candidate images per iteration")
    parser.add_argument("--max-iterations", type=int, help="Maximum number of refinement iterations")
    parser.add_argument("--target-score", type=int, help="Target aesthetic score to pass")
    parser.add_argument("--workflow", type=str, help="Path to workflow JSON file")
    parser.add_argument("--simulation", action="store_true", help="Force simulation mode (offline mock mode)")
    return parser.parse_args()

def main():
    args = parse_args()
    
    # 1. Initialize Logger
    logger = setup_logger()
    logger.info("Initializing Beauty Art Agent...")
    
    try:
        # 2. Initialize FileManager and Configs
        file_manager = FileManager()
    except Exception as e:
        print(f"Error loading configuration files: {e}", file=sys.stderr)
        sys.exit(1)
        
    # 3. Load Task Data
    task_data = {}
    if args.task:
        if not os.path.exists(args.task):
            logger.error(f"Task file not found: {args.task}")
            sys.exit(1)
        logger.info(f"Loading task from {args.task}")
        with open(args.task, "r", encoding="utf-8") as f:
            task_data = json.load(f)
    else:
        task_data = {
            "task_name": "cli_theme",
            "theme": args.theme or "静けさの中にある強さ",
            "desired_mood": ["静謐", "余白", "美しさ"],
            "avoid": ["文字", "ロゴ", "安っぽい表現"],
            "style_direction": "fine art, poetic, elegant",
            "width": 1024,
            "height": 1024,
            "num_candidates": 4,
            "max_iterations": 4,
            "target_score": 85
        }
        
    # Override task parameters with CLI flags if provided
    if args.theme:
        task_data["theme"] = args.theme
    if args.candidates:
        task_data["num_candidates"] = args.candidates
    if args.max_iterations:
        task_data["max_iterations"] = args.max_iterations
    if args.target_score:
        task_data["target_score"] = args.target_score
        
    task_name = task_data.get("task_name", "beauty_art")
    theme = task_data.get("theme", "")
    num_candidates = task_data.get("num_candidates", 4)
    max_iterations = task_data.get("max_iterations", 4)
    target_score = task_data.get("target_score", 85)
    width = task_data.get("width", 1024)
    height = task_data.get("height", 1024)
    lora = task_data.get("lora")
    
    # 4. Load Workflow JSON
    workflow_path = args.workflow or "workflows/krea2_turbo_api.json"
    if not os.path.exists(workflow_path):
        logger.warning(f"Workflow file '{workflow_path}' not found. Creating a placeholder API workflow.")
        # Create a simple placeholder workflow
        placeholder_wf = {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": 12345,
                    "steps": 20,
                    "cfg": 7,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0]
                }
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {
                    "ckpt_name": "krea2_base.safetensors"
                }
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {
                    "width": 1024,
                    "height": 1024,
                    "batch_size": 1
                }
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": "positive prompt",
                    "clip": ["4", 1]
                }
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": "negative prompt",
                    "clip": ["4", 1]
                }
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {
                    "samples": ["3", 0],
                    "vae": ["4", 2]
                }
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {
                    "filename_prefix": "ComfyUI",
                    "images": ["8", 0]
                }
            }
        }
        os.makedirs(os.path.dirname(workflow_path), exist_ok=True)
        with open(workflow_path, "w", encoding="utf-8") as f:
            json.dump(placeholder_wf, f, indent=2)
            
    with open(workflow_path, "r", encoding="utf-8") as f:
        workflow_json = json.load(f)
        
    # 5. Initialize Engine Components
    interpreter = ThemeInterpreter(file_manager)
    builder = PromptBuilder(file_manager)
    editor = WorkflowEditor(file_manager)
    client = ComfyClient(file_manager, simulation_mode=args.simulation)
    evaluator = ImageEvaluator(file_manager)
    planner = ImprovementPlanner(file_manager)
    
    # 6. Execute Theme Interpretation
    interpretation = interpreter.interpret(task_data)
    logger.info(f"Theme interpretation result: {json.dumps(interpretation, ensure_ascii=False)}")
    
    # Track overall best candidate
    best_candidate = {
        "score": -1,
        "path": None,
        "review": None
    }
    
    prompt_patch = None
    exit_loop = False
    
    # 7. Iterative Refinement Loop
    for iteration in range(max_iterations):
        logger.info(f"=== Starting Iteration {iteration + 1} / {max_iterations} ===")
        
        # 7.1 Build Prompts (applying prompt patches from previous iterations)
        pos_prompt, neg_prompt = builder.build_prompts(interpretation, task_data, prompt_patch)
        logger.info(f"Iter {iteration + 1} Positive Prompt: {pos_prompt}")
        logger.info(f"Iter {iteration + 1} Negative Prompt: {neg_prompt}")
        
        # Track best candidate in current iteration
        iteration_best = {
            "score": -1,
            "path": None,
            "review": None
        }
        
        # 7.2 Candidate Generation & Evaluation
        for candidate_idx in range(num_candidates):
            logger.info(f"Generating Candidate {candidate_idx + 1} / {num_candidates}...")
            
            # Choose a unique random seed for this candidate
            seed = random.randint(1, 1125899906842624)
            logger.info(f"Selected random seed: {seed}")
            
            # Edit workflow JSON
            edited_workflow = editor.edit_workflow(
                workflow_json,
                positive_prompt=pos_prompt,
                negative_prompt=neg_prompt,
                seed=seed,
                width=width,
                height=height,
                lora_data=lora
            )
            
            # Generate Image
            try:
                img_bytes = client.generate_image(edited_workflow)
            except Exception as e:
                logger.error(f"Image generation failed for candidate {candidate_idx + 1}: {e}")
                continue
                
            # Save Image (with temporary pending score)
            img_path = file_manager.save_image(img_bytes, task_name, iteration, candidate_idx, score="pending")
            logger.info(f"Saved candidate image to {img_path}")
            
            # Evaluate Image (using Ollama/Gemini Vision)
            try:
                review = evaluator.evaluate_image(
                    img_path,
                    task_data,
                    interpretation,
                    target_score=target_score,
                    simulation_mode=False
                )
            except Exception as e:
                logger.error(f"Evaluation failed for candidate {candidate_idx + 1}: {e}")
                continue
                
            score = review.get("total_score", 0)
            passed = review.get("passed", False)
            logger.info(f"Candidate {candidate_idx + 1} score: {score} | Passed constraints: {passed}")
            
            # Rename file to contain actual score
            scored_img_path = file_manager.rename_image_with_score(img_path, score)
            
            # Save Review logs
            file_manager.save_review(review, task_name, iteration, candidate_idx)
            
            # Classify image (selected vs rejected)
            file_manager.classify_image(scored_img_path, passed)
            
            # Track overall best candidate
            if score > best_candidate["score"]:
                best_candidate["score"] = score
                best_candidate["path"] = scored_img_path
                best_candidate["review"] = review
                
            # Track iteration best
            if score > iteration_best["score"]:
                iteration_best["score"] = score
                iteration_best["path"] = scored_img_path
                iteration_best["review"] = review
                
            if passed:
                logger.info(f"SUCCESS: Candidate {candidate_idx + 1} passed the aesthetic goals!")
                exit_loop = True
                
        # 7.3 Handle Loop exit or trigger next iteration patches
        if exit_loop:
            logger.info("Aesthetic goal reached. Exiting refinement loop.")
            break
            
        if iteration < max_iterations - 1:
            # If no candidate passed, plan improvements based on the best candidate of this iteration
            if iteration_best["score"] >= 0:
                logger.info(f"Planning improvements for iteration {iteration + 2} based on best candidate of iteration {iteration + 1} (Score: {iteration_best['score']})")
                prompt_patch = planner.plan_improvement(iteration_best["review"])
            else:
                logger.warning("No valid candidates produced in this iteration. Retrying next iteration with same prompts.")
                prompt_patch = None
        else:
            logger.warning("Reached maximum iterations without meeting the target passing criteria.")
            
    # 8. Save absolute best image candidate
    if best_candidate["path"] and os.path.exists(best_candidate["path"]):
        best_path = file_manager.save_best_image(best_candidate["path"], task_name, best_candidate["score"])
        logger.info(f"Copied the absolute best image to output/best folder: {best_path} (Score: {best_candidate['score']})")
        print(f"\nExecution finished! Best image saved at: {best_path} (Score: {best_candidate['score']}/100)")
    else:
        logger.error("No valid candidate generated or saved.")
        print("\nExecution finished with errors: No images were successfully generated.", file=sys.stderr)

if __name__ == "__main__":
    main()
