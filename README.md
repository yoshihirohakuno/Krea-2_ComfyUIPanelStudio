# Beauty Art Agent

An automated art image generation, evaluation, and improvement system utilizing **Krea-2** (via **ComfyUI**) and **Ollama** (via REST API). 

The agent interprets abstract themes, creates artistic concepts, constructs positive/negative prompts, executes ComfyUI workflows, evaluates the generated images using a Local Vision Model, plans improvements, and automatically refines the prompt until the desired aesthetic threshold is met.

## Features
- **Theme Interpretation**: Converts abstract concepts (e.g., "静けさの中にある強さ") into concrete visual directives (symbols, composition, color palettes, lighting, textures).
- **Dynamic ComfyUI Editing**: Locates and updates workflow nodes dynamically (Prompts, Seeds, Latent dimensions, LoRAs) based on connection maps.
- **Aesthetic Scoring**: Evaluates candidate images using Ollama Vision (e.g. `llava`) on 8 sub-scales (Total 100 points).
- **Feedback & Re-generation Loop**: Applies rule-based and AI-suggested prompt patches to improve sub-scale scores in subsequent iterations.
- **Simulation Mode**: Can run in offline mock/simulation mode without running ComfyUI or Ollama instances for testing.

---

## Directory Structure
```
beauty-art-agent/
├── config/
│   ├── app_config.yaml         # Server endpoints & model settings
│   ├── aesthetic_rules.yaml    # Aesthetic metrics, targets, & required scores
│   ├── prompt_templates.yaml   # Base prompt blocks, styles, & LoRAs
│   └── workflow_nodes.yaml     # ComfyUI node detection rules
├── workflows/
│   └── krea2_base_api.json     # Base ComfyUI API workflow JSON
├── tasks/
│   └── sample_theme.json       # Sample task configuration
├── src/
│   ├── main.py                 # Loop coordinator & CLI entry point
│   ├── comfy_client.py         # ComfyUI WebSocket & HTTP client
│   ├── workflow_editor.py      # Edits seeds, prompts, & LoRA values in workflow
│   ├── theme_interpreter.py    # LLM theme-to-aesthetic interpreter
│   ├── prompt_builder.py       # Assembles final positive/negative prompts
│   ├── image_evaluator.py      # Base64 encodes images and requests vision ratings
│   ├── improvement_planner.py  # Computes prompt updates for low-scoring axes
│   ├── file_manager.py         # Manages directories, classification, & logs
│   └── logger.py               # Application logs
├── output/                     # Generated, selected, rejected, & best images
├── reviews/                    # Text and JSON logs of director critiques
└── requirements.txt            # Python dependencies
```

---

## Prerequisites

1. **ComfyUI**: Running locally (default: `http://127.0.0.1:8188`).
2. **Krea-2 model & LoRAs**: SafeTensors placed under your ComfyUI models folder.
3. **Ollama**: Running locally (default: `http://127.0.0.1:11434`) with the following models pulled:
   - Text interpretation model: `ollama pull llama3` (or any other config name)
   - Vision model: `ollama pull llava` (or `llama3.2-vision`)

*Note: If you have a Gemini API Key, you can enable Gemini in `config/app_config.yaml` by setting `use_gemini: true` and configuring `GEMINI_API_KEY` in `.env`.*

---

## Installation & Setup

1. Clone or copy the directory onto your host.
2. Initialize virtual environment and install dependencies:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate   # Windows PowerShell
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in credentials if using Gemini API:
   ```bash
   copy .env.example .env
   ```

---

## Usage

### 1. Running in Simulation (Mock) Mode
To test the pipeline flow without a running ComfyUI or Ollama server:
```bash
python src/main.py --task tasks/sample_theme.json --simulation
```

### 2. Running in Production Mode
Execute using a task configuration file:
```bash
python src/main.py --task tasks/sample_theme.json
```

Or run directly with CLI parameters:
```bash
python src/main.py --theme "静けさの中にある強さ" --candidates 4 --max-iterations 4 --target-score 85
```
