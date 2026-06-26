import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
import random
import logging
import shutil
import requests
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from file_manager import FileManager
from comfy_client import ComfyClient
from workflow_editor import WorkflowEditor

# Setup Logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("beauty_art_agent.web_server")

app = FastAPI(title="ComfyUI Web Interface API")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize systems
file_manager = FileManager()
client = ComfyClient(file_manager)
editor = WorkflowEditor(file_manager)

# Directory to hold web outputs
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_OUTPUT_DIR = os.path.join(PROJECT_ROOT, "web", "outputs")
os.makedirs(WEB_OUTPUT_DIR, exist_ok=True)

# ComfyUI Input Dir
COMFYUI_INPUT_DIR = "C:\\Users\\yoshi\\ComfyUI_portable\\ComfyUI\\input"

# Mount outputs directory as static to serve generated images
app.mount("/outputs", StaticFiles(directory=WEB_OUTPUT_DIR), name="outputs")

class GenerationRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    steps: int = 8
    cfg: float = 1.0
    width: int = 832
    height: int = 1216
    sampler_name: str = "euler"
    scheduler: str = "simple"
    seed: int = -1
    model: str = "krea2" # "krea2" or "dreamshaper"

class NextFrameRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    steps: int = 30
    cfg: float = 7.0
    width: int = 832
    height: int = 1216
    sampler_name: str = "dpmpp_2m"
    scheduler: str = "karras"
    seed: int = -1
    model: str = "dreamshaper"
    image_url: str # URL of the parent frame (e.g. /outputs/gen_xxxx.png)
    denoise: float = 0.45

class StoryRequest(BaseModel):
    prompt: str # Initial premise (e.g. "A girl finds a mysterious book in a library")
    negative_prompt: str = ""
    steps: int = 30
    cfg: float = 6.5
    width: int = 832
    height: int = 1216
    sampler_name: str = "dpmpp_2m"
    scheduler: str = "karras"
    seed: int = -1
    model: str = "dreamshaper"
    denoise: float = 0.55 # img2img denoise strength for panel transitions

@app.post("/api/generate")
async def generate(req: GenerationRequest):
    logger.info(f"Received generation request: {req}")
    
    # 1. Determine workflow and nodes
    if req.model == "krea2":
        workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_turbo_api.json")
    else:
        workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_base_api.json")
        
    if not os.path.exists(workflow_path):
        raise HTTPException(status_code=404, detail=f"Workflow file '{workflow_path}' not found.")
        
    with open(workflow_path, "r", encoding="utf-8") as f:
        workflow_json = json.load(f)
        
    # 2. Select/generate seed
    seed = req.seed
    if seed == -1:
        seed = random.randint(1, 1125899906842624)
        
    # 3. Edit workflow nodes manually
    edited_workflow = json.loads(json.dumps(workflow_json))  # deep copy
    
    try:
        if req.model == "krea2":
            edited_workflow["7"]["inputs"]["steps"] = req.steps
            edited_workflow["7"]["inputs"]["cfg"] = req.cfg
            edited_workflow["7"]["inputs"]["sampler_name"] = req.sampler_name
            edited_workflow["7"]["inputs"]["scheduler"] = req.scheduler
            edited_workflow["7"]["inputs"]["seed"] = seed
            edited_workflow["7"]["inputs"]["denoise"] = 1.0
            
            edited_workflow["5"]["inputs"]["text"] = req.prompt
            edited_workflow["6"]["inputs"]["text"] = req.negative_prompt
            
            edited_workflow["4"]["inputs"]["width"] = req.width
            edited_workflow["4"]["inputs"]["height"] = req.height
        else:
            edited_workflow["3"]["inputs"]["steps"] = req.steps
            edited_workflow["3"]["inputs"]["cfg"] = req.cfg
            edited_workflow["3"]["inputs"]["sampler_name"] = req.sampler_name
            edited_workflow["3"]["inputs"]["scheduler"] = req.scheduler
            edited_workflow["3"]["inputs"]["seed"] = seed
            edited_workflow["3"]["inputs"]["denoise"] = 1.0
            
            edited_workflow["6"]["inputs"]["text"] = req.prompt
            edited_workflow["7"]["inputs"]["text"] = req.negative_prompt
            
            edited_workflow["5"]["inputs"]["width"] = req.width
            edited_workflow["5"]["inputs"]["height"] = req.height
    except KeyError as e:
        logger.error(f"Error mapping inputs to workflow nodes: missing key {e}")
        raise HTTPException(status_code=500, detail=f"Failed to edit workflow template: missing node/input {e}")
        
    # 4. Generate image
    try:
        logger.info(f"Triggering ComfyUI generation (Model: {req.model}, Seed: {seed})...")
        img_bytes = client.generate_image(edited_workflow)
    except Exception as e:
        logger.error(f"ComfyUI generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Image generation failed: {str(e)}")
        
    # 5. Save image to web static outputs
    filename = f"gen_{uuid_hash()}_{seed}.png"
    filepath = os.path.join(WEB_OUTPUT_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(img_bytes)
        
    # Also register with file_manager to preserve historical output
    file_manager.save_image(img_bytes, f"web_{req.model}", 0, 0, score="user")
    
    logger.info(f"Saved generated image to {filepath}")
    return {
        "success": True,
        "image_url": f"/outputs/{filename}",
        "seed": seed
    }

@app.post("/api/generate_next")
async def generate_next(req: NextFrameRequest):
    logger.info(f"Received next frame request: {req}")
    
    # 1. Locate previous frame image file and copy to ComfyUI input folder
    image_filename = os.path.basename(req.image_url)
    src_img_path = os.path.join(WEB_OUTPUT_DIR, image_filename)
    
    if not os.path.exists(src_img_path):
        raise HTTPException(status_code=400, detail=f"Source image '{image_filename}' not found.")
        
    os.makedirs(COMFYUI_INPUT_DIR, exist_ok=True)
    input_filename = f"input_frame_{uuid_hash()}.png"
    dest_img_path = os.path.join(COMFYUI_INPUT_DIR, input_filename)
    shutil.copy2(src_img_path, dest_img_path)
    logger.info(f"Copied source image to ComfyUI input: {dest_img_path}")
    
    # 2. Select workflow file
    if req.model == "krea2":
        workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_turbo_api.json")
    else:
        workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_base_api.json")
        
    if not os.path.exists(workflow_path):
        raise HTTPException(status_code=404, detail=f"Workflow file '{workflow_path}' not found.")
        
    with open(workflow_path, "r", encoding="utf-8") as f:
        workflow_json = json.load(f)
        
    # 3. Modify workflow to use img2img instead of txt2img dynamically
    edited_workflow = json.loads(json.dumps(workflow_json))  # deep copy
    
    # Select seed
    seed = req.seed
    if seed == -1:
        seed = random.randint(1, 1125899906842624)
        
    try:
        # Append LoadImage node and VAEEncode node
        edited_workflow["10"] = {
            "class_type": "LoadImage",
            "inputs": {
                "image": input_filename
            }
        }
        
        if req.model == "krea2":
            edited_workflow["11"] = {
                "class_type": "VAEEncode",
                "inputs": {
                    "pixels": ["10", 0],
                    "vae": ["3", 0]
                }
            }
            edited_workflow["7"]["inputs"]["steps"] = req.steps
            edited_workflow["7"]["inputs"]["cfg"] = req.cfg
            edited_workflow["7"]["inputs"]["sampler_name"] = req.sampler_name
            edited_workflow["7"]["inputs"]["scheduler"] = req.scheduler
            edited_workflow["7"]["inputs"]["seed"] = seed
            edited_workflow["7"]["inputs"]["denoise"] = req.denoise
            edited_workflow["7"]["inputs"]["latent_image"] = ["11", 0]
            edited_workflow["5"]["inputs"]["text"] = req.prompt
            edited_workflow["6"]["inputs"]["text"] = req.negative_prompt
        else:
            edited_workflow["11"] = {
                "class_type": "VAEEncode",
                "inputs": {
                    "pixels": ["10", 0],
                    "vae": ["4", 2]
                }
            }
            edited_workflow["3"]["inputs"]["steps"] = req.steps
            edited_workflow["3"]["inputs"]["cfg"] = req.cfg
            edited_workflow["3"]["inputs"]["sampler_name"] = req.sampler_name
            edited_workflow["3"]["inputs"]["scheduler"] = req.scheduler
            edited_workflow["3"]["inputs"]["seed"] = seed
            edited_workflow["3"]["inputs"]["denoise"] = req.denoise
            edited_workflow["3"]["inputs"]["latent_image"] = ["11", 0]
            edited_workflow["6"]["inputs"]["text"] = req.prompt
            edited_workflow["7"]["inputs"]["text"] = req.negative_prompt
            
    except KeyError as e:
        logger.error(f"Error mapping inputs for img2img workflow: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to edit workflow template for img2img: {e}")
    finally:
        if os.path.exists(dest_img_path):
            try:
                os.remove(dest_img_path)
            except:
                pass
                
    # 5. Save next frame output
    filename = f"gen_next_{uuid_hash()}_{seed}.png"
    filepath = os.path.join(WEB_OUTPUT_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(img_bytes)
        
    file_manager.save_image(img_bytes, f"web_next_{req.model}", 0, 0, score="user")
    return {
        "success": True,
        "image_url": f"/outputs/{filename}",
        "seed": seed
    }

@app.post("/api/generate_story")
async def generate_story(req: StoryRequest):
    logger.info(f"Received 4-Panel Kishōtenketsu generation request: {req}")
    
    # 1. Ask Ollama (Llama 3) to generate 4-Panel prompts and captions
    story_json = call_ollama_for_story(req.prompt)
    if not story_json:
        logger.warning("Failed to generate story outline using Ollama. Falling back to default progression.")
        story_json = get_fallback_story(req.prompt)
        
    # 2. Setup initial seed
    seed = req.seed
    if seed == -1:
        seed = random.randint(1, 1125899906842624)
        
    panels = []
    previous_img_path = None
    
    # 3. Generate the 4 frames sequentially (Ki -> Shō -> Ten -> Ketsu)
    for index, panel_data in enumerate(story_json):
        panel_name = panel_data.get("panel_name", f"Panel {index+1}")
        caption = panel_data.get("caption_ja", "")
        visual_prompt = panel_data.get("visual_prompt", "")
        
        logger.info(f"--- Generating Panel {index+1}/4 ({panel_name}) ---")
        logger.info(f"Caption: {caption}")
        logger.info(f"Prompt: {visual_prompt}")
        
        # Load correct base workflow
        if req.model == "krea2":
            workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_turbo_api.json")
        else:
            workflow_path = os.path.join(PROJECT_ROOT, "workflows", "krea2_base_api.json")
            
        with open(workflow_path, "r", encoding="utf-8") as f:
            workflow_json = json.load(f)
            
        edited_workflow = json.loads(json.dumps(workflow_json))
        
        # We incrementally offset seed slightly per frame to keep variance, but related progression
        frame_seed = seed + (index * 13)
        temp_input_path = None
        
        try:
            # First panel is text-to-image (txt2img)
            if index == 0:
                if req.model == "krea2":
                    edited_workflow["7"]["inputs"]["steps"] = req.steps
                    edited_workflow["7"]["inputs"]["cfg"] = req.cfg
                    edited_workflow["7"]["inputs"]["sampler_name"] = req.sampler_name
                    edited_workflow["7"]["inputs"]["scheduler"] = req.scheduler
                    edited_workflow["7"]["inputs"]["seed"] = frame_seed
                    edited_workflow["7"]["inputs"]["denoise"] = 1.0
                    
                    edited_workflow["5"]["inputs"]["text"] = visual_prompt
                    edited_workflow["6"]["inputs"]["text"] = req.negative_prompt
                    edited_workflow["4"]["inputs"]["width"] = req.width
                    edited_workflow["4"]["inputs"]["height"] = req.height
                else:
                    edited_workflow["3"]["inputs"]["steps"] = req.steps
                    edited_workflow["3"]["inputs"]["cfg"] = req.cfg
                    edited_workflow["3"]["inputs"]["sampler_name"] = req.sampler_name
                    edited_workflow["3"]["inputs"]["scheduler"] = req.scheduler
                    edited_workflow["3"]["inputs"]["seed"] = frame_seed
                    edited_workflow["3"]["inputs"]["denoise"] = 1.0
                    
                    edited_workflow["6"]["inputs"]["text"] = visual_prompt
                    edited_workflow["7"]["inputs"]["text"] = req.negative_prompt
                    edited_workflow["5"]["inputs"]["width"] = req.width
                    edited_workflow["5"]["inputs"]["height"] = req.height
            else:
                # Panels 2, 3, and 4 are image-to-image (img2img) based on previous generated image
                input_filename = f"input_story_{uuid_hash()}.png"
                temp_input_path = os.path.join(COMFYUI_INPUT_DIR, input_filename)
                os.makedirs(COMFYUI_INPUT_DIR, exist_ok=True)
                shutil.copy2(previous_img_path, temp_input_path)
                
                # Append LoadImage node and VAEEncode node
                edited_workflow["10"] = {
                    "class_type": "LoadImage",
                    "inputs": {
                        "image": input_filename
                    }
                }
                
                if req.model == "krea2":
                    edited_workflow["11"] = {
                        "class_type": "VAEEncode",
                        "inputs": {
                            "pixels": ["10", 0],
                            "vae": ["3", 0]
                        }
                    }
                    edited_workflow["7"]["inputs"]["steps"] = req.steps
                    edited_workflow["7"]["inputs"]["cfg"] = req.cfg
                    edited_workflow["7"]["inputs"]["sampler_name"] = req.sampler_name
                    edited_workflow["7"]["inputs"]["scheduler"] = req.scheduler
                    edited_workflow["7"]["inputs"]["seed"] = frame_seed
                    edited_workflow["7"]["inputs"]["denoise"] = req.denoise
                    edited_workflow["7"]["inputs"]["latent_image"] = ["11", 0]
                    edited_workflow["5"]["inputs"]["text"] = visual_prompt
                    edited_workflow["6"]["inputs"]["text"] = req.negative_prompt
                else:
                    edited_workflow["11"] = {
                        "class_type": "VAEEncode",
                        "inputs": {
                            "pixels": ["10", 0],
                            "vae": ["4", 2]
                        }
                    }
                    edited_workflow["3"]["inputs"]["steps"] = req.steps
                    edited_workflow["3"]["inputs"]["cfg"] = req.cfg
                    edited_workflow["3"]["inputs"]["sampler_name"] = req.sampler_name
                    edited_workflow["3"]["inputs"]["scheduler"] = req.scheduler
                    edited_workflow["3"]["inputs"]["seed"] = frame_seed
                    edited_workflow["3"]["inputs"]["denoise"] = req.denoise
                    edited_workflow["3"]["inputs"]["latent_image"] = ["11", 0]
                    edited_workflow["6"]["inputs"]["text"] = visual_prompt
                    edited_workflow["7"]["inputs"]["text"] = req.negative_prompt
                    
            # Generate the panel image
            img_bytes = client.generate_image(edited_workflow)
            
            # Save the panel image
            filename = f"story_{uuid_hash()}_panel{index+1}.png"
            filepath = os.path.join(WEB_OUTPUT_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(img_bytes)
                
            previous_img_path = filepath
            
            panels.append({
                "panel_name": panel_name,
                "caption_ja": caption,
                "image_url": f"/outputs/{filename}"
            })
            
        except Exception as e:
            logger.error(f"Failed to generate story panel {index+1}: {e}")
            raise HTTPException(status_code=500, detail=f"Manga generation failed at panel {index+1}: {str(e)}")
        finally:
            # Cleanup temp input
            if temp_input_path and os.path.exists(temp_input_path):
                try:
                    os.remove(temp_input_path)
                except:
                    pass
                    
    return {
        "success": True,
        "panels": panels,
        "seed": seed
    }

def call_ollama_for_story(premise):
    base_url = file_manager.app_config["ollama"]["base_url"]
    model = file_manager.app_config["ollama"]["text_model"]
    url = f"{base_url}/api/generate"
    
    prompt = f"""User Premise for a 4-panel storyboard (Kishōtenketsu - 起承転結): "{premise}"

Please create a 4-panel manga outline based on the above premise.
Maintain character, setting, and style consistency across all 4 panels. Repeat character traits (e.g. gender, hair color/style, clothing details, age) in the visual prompt for each panel to preserve character consistency!

Provide the output ONLY as a raw, single JSON array (do not include markdown syntax, code blocks, or extra text) with the following structure:
[
  {{
    "panel_index": 1,
    "panel_name": "起",
    "caption_ja": "日本語の短いナレーション（例：ある日、少女は古い本を見つけた）",
    "visual_prompt": "A detailed English visual prompt for the first panel (txt2img). Be highly descriptive about the character and environment. (e.g. A young 20-year-old Japanese woman with short black hair wearing a yellow jacket, in a dusty ancient library holding a heavy leather-bound book)"
  }},
  {{
    "panel_index": 2,
    "panel_name": "承",
    "caption_ja": "日本語のナレーション（展開）",
    "visual_prompt": "A detailed English visual prompt describing the next action (img2img). Repeat the same character descriptions exactly. (e.g. The same 20-year-old Japanese woman with short black hair wearing a yellow jacket, opening the book inside the library, a bright glowing portal appearing from the pages)"
  }},
  {{
    "panel_index": 3,
    "panel_name": "転",
    "caption_ja": "日本語のナレーション（急展開、クライマックス）",
    "visual_prompt": "A detailed English visual prompt describing the twist/climax. Repeat character descriptions. (e.g. The same 20-year-old Japanese woman with short black hair wearing a yellow jacket, being pulled inside the glowing book portal, shocked expression)"
  }},
  {{
    "panel_index": 4,
    "panel_name": "結",
    "caption_ja": "日本語のナレーション（結末、オチ）",
    "visual_prompt": "A detailed English visual prompt describing the conclusion. Repeat character descriptions. (e.g. The same 20-year-old Japanese woman with short black hair wearing a yellow jacket, waking up in a magical colorful fantasy forest, looking around in awe)"
  }}
]
"""
    
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.5
        }
    }
    
    try:
        res = requests.post(url, json=payload, timeout=30)
        res.raise_for_status()
        text = res.json().get("response", "").strip()
        
        # Clean markdown code fences if present
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```json") or lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        return json.loads(text)
    except Exception as e:
        logger.error(f"Ollama story generation failed: {e}")
        return None

def get_fallback_story(premise):
    """Fallback story progression if Ollama fails to return valid JSON."""
    return [
        {
            "panel_index": 1,
            "panel_name": "起",
            "caption_ja": f"起：{premise} が始まる。",
            "visual_prompt": f"A beautiful photorealistic depiction of: {premise}, highly detailed"
        },
        {
            "panel_index": 2,
            "panel_name": "承",
            "caption_ja": "承：出来事が展開していく。",
            "visual_prompt": f"The same scene of {premise}, but looking closer, walking forward, next step of action"
        },
        {
            "panel_index": 3,
            "panel_name": "転",
            "caption_ja": "転：予想外の展開が起こる！",
            "visual_prompt": f"The same scene of {premise}, but with a magical flash of light, surprising twist"
        },
        {
            "panel_index": 4,
            "panel_name": "結",
            "caption_ja": "結：物語は結末を迎える。",
            "visual_prompt": f"The same scene of {premise}, looking at the final resolved peaceful setting"
        }
    ]

def uuid_hash():
    import uuid
    return uuid.uuid4().hex[:12]

# Mount frontend web directory to root "/"
app.mount("/", StaticFiles(directory=os.path.join(PROJECT_ROOT, "web"), html=True), name="web")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Web UI server at http://127.0.0.1:8000")
    uvicorn.run("web_server:app", host="127.0.0.1", port=8000, reload=True)
