document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("gen-form");
    const stepsInput = document.getElementById("steps");
    const stepsVal = document.getElementById("steps-val");
    const cfgInput = document.getElementById("cfg");
    const cfgVal = document.getElementById("cfg-val");
    const denoiseInput = document.getElementById("denoise");
    const denoiseVal = document.getElementById("denoise-val");
    const seedInput = document.getElementById("seed");
    const randomizeSeedBtn = document.getElementById("randomize-seed");
    
    const advancedToggle = document.getElementById("advanced-toggle");
    const advancedPanel = document.getElementById("advanced-panel");
    const swapSizeBtn = document.getElementById("btn-swap-size");
    const widthSelect = document.getElementById("width");
    const heightSelect = document.getElementById("height");
    
    const imageBox = document.getElementById("image-box");
    const placeholderContent = document.getElementById("placeholder-content");
    const resultImg = document.getElementById("result-img");
    const loadingOverlay = document.getElementById("loading-overlay");
    const loadingText = document.getElementById("loading-text");
    const motionControls = document.getElementById("motion-controls");
    const btnNextFrame = document.getElementById("btn-next-frame");
    
    const storyboardWrapper = document.getElementById("storyboard-wrapper");
    const storyboardTimeline = document.getElementById("storyboard-timeline");
    const btnPlayLoop = document.getElementById("btn-play-loop");
    const btnStopLoop = document.getElementById("btn-stop-loop");
    const btnClearStoryboard = document.getElementById("btn-clear-storyboard");
    
    const infoBar = document.getElementById("info-bar");
    const infoSeed = document.getElementById("info-seed");
    const infoModel = document.getElementById("info-model");
    const infoRes = document.getElementById("info-res");
    
    const btnSubmit = document.getElementById("btn-submit");
    const btnText = btnSubmit.querySelector(".btn-text");
    const btnSpinner = btnSubmit.querySelector(".spinner");

    // Storyboard state
    let storyboardFrames = [];
    let activeFrameIndex = -1;
    let playbackInterval = null;
    let currentPlaybackIndex = 0;
    let currentMode = "single"; // "single" or "story"

    // Tab buttons & containers
    const tabSingle = document.getElementById("tab-single");
    const tabStory = document.getElementById("tab-story");
    const singleDisplay = document.getElementById("single-display-container");
    const mangaDisplay = document.getElementById("manga-display-container");
    const denoiseGroup = document.getElementById("denoise-group");
    const promptLabel = document.getElementById("prompt-label");
    const mangaLoadingBadge = document.getElementById("manga-loading-badge");

    // Default configs based on model selection
    const modelConfigs = {
        krea2: {
            steps: 8,
            cfg: 1.0,
            sampler: "euler",
            scheduler: "simple"
        },
        dreamshaper: {
            steps: 30,
            cfg: 6.5,
            sampler: "dpmpp_2m",
            scheduler: "karras"
        }
    };

    // Update form default values when model changes
    const modelSelect = document.getElementById("model");
    modelSelect.addEventListener("change", (e) => {
        const config = modelConfigs[e.target.value];
        if (config) {
            stepsInput.value = config.steps;
            stepsVal.textContent = config.steps;
            cfgInput.value = config.cfg;
            cfgVal.textContent = config.cfg.toFixed(1);
            
            document.getElementById("sampler_name").value = config.sampler;
            document.getElementById("scheduler").value = config.scheduler;
        }
    });

    // Slider text bindings
    stepsInput.addEventListener("input", (e) => {
        stepsVal.textContent = e.target.value;
    });

    cfgInput.addEventListener("input", (e) => {
        cfgVal.textContent = parseFloat(e.target.value).toFixed(1);
    });

    denoiseInput.addEventListener("input", (e) => {
        denoiseVal.textContent = parseFloat(e.target.value).toFixed(2);
    });

    // Accordion Toggle logic
    advancedToggle.addEventListener("click", () => {
        advancedToggle.classList.toggle("active");
        advancedPanel.classList.toggle("open");
    });

    // Swap size width & height select boxes
    swapSizeBtn.addEventListener("click", () => {
        const tempWidth = widthSelect.value;
        widthSelect.value = heightSelect.value;
        heightSelect.value = tempWidth;
    });

    // Randomize seed handler
    randomizeSeedBtn.addEventListener("click", () => {
        seedInput.value = -1;
    });

    // Clear Storyboard helper
    function clearStoryboard() {
        stopLoopPlayback();
        storyboardFrames = [];
        activeFrameIndex = -1;
        storyboardTimeline.innerHTML = "";
        storyboardWrapper.classList.add("hidden");
        motionControls.classList.add("hidden");
    }

    btnClearStoryboard.addEventListener("click", clearStoryboard);

    // Render Timeline Frames (コマ割り表示の更新)
    function renderTimeline() {
        storyboardTimeline.innerHTML = "";
        storyboardFrames.forEach((frameUrl, index) => {
            const frameDiv = document.createElement("div");
            frameDiv.className = `storyboard-frame ${index === activeFrameIndex ? 'active' : ''}`;
            frameDiv.innerHTML = `
                <div class="frame-number">#${index + 1}</div>
                <img src="${frameUrl}" alt="Frame ${index + 1}">
            `;
            
            // Allow clicking timeline panel to preview and set as active
            frameDiv.addEventListener("click", () => {
                stopLoopPlayback();
                setActiveFrame(index);
            });
            
            storyboardTimeline.appendChild(frameDiv);
        });
        
        if (storyboardFrames.length > 0) {
            storyboardWrapper.classList.remove("hidden");
            motionControls.classList.remove("hidden");
        } else {
            storyboardWrapper.classList.add("hidden");
            motionControls.classList.add("hidden");
        }
    }

    // Set Active Frame for display
    function setActiveFrame(index) {
        if (index < 0 || index >= storyboardFrames.length) return;
        activeFrameIndex = index;
        
        // Show in main container
        resultImg.src = storyboardFrames[index];
        resultImg.classList.remove("hidden");
        placeholderContent.classList.add("hidden");
        
        // Highlight in timeline
        const frames = storyboardTimeline.querySelectorAll(".storyboard-frame");
        frames.forEach((f, idx) => {
            if (idx === index) {
                f.classList.add("active");
                // Scroll timeline to active element if off-screen
                f.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
            } else {
                f.classList.remove("active");
            }
        });
    }

    // Loop Playback timer logic (コマ送りのアニメーションループ再生)
    function startLoopPlayback() {
        if (storyboardFrames.length < 2) return;
        stopLoopPlayback();
        
        currentPlaybackIndex = activeFrameIndex;
        btnPlayLoop.classList.add("hidden");
        btnStopLoop.classList.remove("hidden");
        
        playbackInterval = setInterval(() => {
            currentPlaybackIndex = (currentPlaybackIndex + 1) % storyboardFrames.length;
            setActiveFrame(currentPlaybackIndex);
        }, 600); // 0.6 seconds per frame
    }

    function stopLoopPlayback() {
        if (playbackInterval) {
            clearInterval(playbackInterval);
            playbackInterval = null;
        }
        btnPlayLoop.classList.remove("hidden");
        btnStopLoop.classList.add("hidden");
    }

    btnPlayLoop.addEventListener("click", startLoopPlayback);
    btnStopLoop.addEventListener("click", stopLoopPlayback);

    // Tab switching handlers
    tabSingle.addEventListener("click", () => {
        tabSingle.classList.add("active");
        tabStory.classList.remove("active");
        singleDisplay.classList.remove("hidden");
        mangaDisplay.classList.add("hidden");
        denoiseGroup.classList.remove("hidden");
        promptLabel.textContent = "Positive Prompt (Base / \"Ki\" panel)";
        btnText.textContent = "Generate Base Image";
        currentMode = "single";
    });

    tabStory.addEventListener("click", () => {
        tabSingle.classList.remove("active");
        tabStory.classList.add("active");
        singleDisplay.classList.add("hidden");
        mangaDisplay.classList.remove("hidden");
        denoiseGroup.classList.remove("hidden");
        promptLabel.textContent = "Story Premise (Introduction / \"Ki\" panel)";
        btnText.textContent = "Generate 4-Panel Manga";
        currentMode = "story";
    });

    // Form submission
    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        
        if (currentMode === "single") {
            clearStoryboard();
            
            // Lock controls
            btnSubmit.disabled = true;
            btnText.textContent = "Generating...";
            btnSpinner.classList.remove("hidden");
            loadingText.textContent = "Executing base image workflow in ComfyUI...";
            loadingOverlay.classList.remove("hidden");
            
            // Hide existing layout items
            resultImg.classList.add("hidden");
            placeholderContent.classList.add("hidden");
            if (infoBar) infoBar.classList.add("hidden");

            // Parse fields
            const formData = new FormData(form);
            const payload = {
                prompt: formData.get("prompt"),
                negative_prompt: formData.get("negative_prompt"),
                steps: parseInt(formData.get("steps")),
                cfg: parseFloat(formData.get("cfg")),
                width: parseInt(formData.get("width")),
                height: parseInt(formData.get("height")),
                sampler_name: formData.get("sampler_name"),
                scheduler: formData.get("scheduler"),
                seed: parseInt(formData.get("seed")),
                model: formData.get("model")
            };

            try {
                const response = await fetch("/api/generate", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(errorData.detail || "Server returned error during generation.");
                }

                const result = await response.json();
                
                if (result.success) {
                    storyboardFrames.push(result.image_url);
                    activeFrameIndex = 0;
                    renderTimeline();
                    setActiveFrame(0);

                    if (infoSeed) infoSeed.textContent = result.seed;
                    if (infoModel) infoModel.textContent = payload.model === "krea2" ? "Krea-2 Turbo" : "DreamShaper 8";
                    if (infoRes) infoRes.textContent = `${payload.width}x${payload.height}`;
                    if (infoBar) infoBar.classList.remove("hidden");
                    
                    if (payload.seed === -1) {
                        seedInput.value = result.seed;
                    }
                } else {
                    alert("Base image generation failed.");
                    placeholderContent.classList.remove("hidden");
                    loadingOverlay.classList.add("hidden");
                }
            } catch (error) {
                console.error(error);
                alert(`Error: ${error.message}`);
                placeholderContent.classList.remove("hidden");
                loadingOverlay.classList.add("hidden");
            } finally {
                btnSubmit.disabled = false;
                btnText.textContent = "Generate Base Image";
                btnSpinner.classList.add("hidden");
                loadingOverlay.classList.add("hidden");
            }
        } else {
            // 4-Panel Manga Mode
            btnSubmit.disabled = true;
            btnText.textContent = "Generating Story...";
            btnSpinner.classList.remove("hidden");
            if (mangaLoadingBadge) mangaLoadingBadge.classList.remove("hidden");
            if (infoBar) infoBar.classList.add("hidden");

            // Reset panel previews
            const panels = ["ki", "sho", "ten", "ketsu"];
            panels.forEach(p => {
                const el = document.getElementById(`panel-${p}`);
                const placeholder = el.querySelector(".panel-placeholder");
                const img = el.querySelector("img");
                const caption = el.querySelector(".panel-caption");
                
                if (placeholder) {
                    placeholder.classList.remove("hidden");
                    placeholder.textContent = "Waiting for queue...";
                }
                if (img) img.classList.add("hidden");
                if (caption) caption.textContent = "準備中...";
            });

            const formData = new FormData(form);
            const payload = {
                prompt: formData.get("prompt"),
                negative_prompt: formData.get("negative_prompt"),
                steps: parseInt(formData.get("steps")),
                cfg: parseFloat(formData.get("cfg")),
                width: parseInt(formData.get("width")),
                height: parseInt(formData.get("height")),
                sampler_name: formData.get("sampler_name"),
                scheduler: formData.get("scheduler"),
                seed: parseInt(formData.get("seed")),
                model: formData.get("model"),
                denoise: parseFloat(denoiseInput.value)
            };

            // Custom placeholder status updates during generation
            let currentPanelGen = 0;
            const statusUpdateInterval = setInterval(() => {
                // We don't have real-time websockets, but we can simulate/estimate progress of sequential panels
                const currentPanelId = panels[currentPanelGen];
                if (currentPanelId) {
                    const placeholder = document.querySelector(`#panel-${currentPanelId} .panel-placeholder`);
                    if (placeholder && !placeholder.classList.contains("hidden")) {
                        placeholder.textContent = "Generating in ComfyUI...";
                    }
                }
            }, 3000);

            try {
                const response = await fetch("/api/generate_story", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                clearInterval(statusUpdateInterval);

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(errorData.detail || "Server returned error during story generation.");
                }

                const result = await response.json();
                
                if (result.success && result.panels && result.panels.length === 4) {
                    result.panels.forEach((panelData, idx) => {
                        const panelId = panels[idx];
                        const el = document.getElementById(`panel-${panelId}`);
                        const placeholder = el.querySelector(".panel-placeholder");
                        const img = el.querySelector("img");
                        const caption = el.querySelector(".panel-caption");
                        
                        if (placeholder) placeholder.classList.add("hidden");
                        if (img) {
                            img.src = panelData.image_url;
                            img.classList.remove("hidden");
                        }
                        if (caption) caption.textContent = panelData.caption_ja || "Narrative missing";
                    });

                    if (infoSeed) infoSeed.textContent = result.seed;
                    if (infoModel) infoModel.textContent = payload.model === "krea2" ? "Krea-2 Turbo" : "DreamShaper 8";
                    if (infoRes) infoRes.textContent = `${payload.width}x${payload.height}`;
                    if (infoBar) infoBar.classList.remove("hidden");

                    if (payload.seed === -1) {
                        seedInput.value = result.seed;
                    }
                } else {
                    alert("Failed to generate complete 4-panel manga storyboard.");
                }
            } catch (error) {
                console.error(error);
                alert(`Story Generation Error: ${error.message}`);
                panels.forEach(p => {
                    const el = document.getElementById(`panel-${p}`);
                    const placeholder = el.querySelector(".panel-placeholder");
                    if (placeholder) placeholder.textContent = "Generation failed";
                });
            } finally {
                clearInterval(statusUpdateInterval);
                btnSubmit.disabled = false;
                btnText.textContent = "Generate 4-Panel Manga";
                btnSpinner.classList.add("hidden");
                if (mangaLoadingBadge) mangaLoadingBadge.classList.add("hidden");
            }
        }
    });

    // Animate Next Frame Trigger (次のフレームを生成 / img2imgによる1秒後コマ追加)
    btnNextFrame.addEventListener("click", async () => {
        if (storyboardFrames.length === 0) return;
        stopLoopPlayback();

        // Lock interface for next frame generation
        btnSubmit.disabled = true;
        btnNextFrame.disabled = true;
        loadingText.textContent = `Generating frame #${storyboardFrames.length + 1} (1s later) from frame #${activeFrameIndex + 1}...`;
        loadingOverlay.classList.remove("hidden");
        
        // Grab values from form configuration
        const formData = new FormData(form);
        
        // Always increment seed slightly for frame progression if seed is fixed, or random next
        let nextSeed = parseInt(seedInput.value);
        if (nextSeed !== -1) {
            nextSeed = nextSeed + storyboardFrames.length + 13;
        }

        const payload = {
            prompt: formData.get("prompt"),
            negative_prompt: formData.get("negative_prompt"),
            steps: parseInt(formData.get("steps")),
            cfg: parseFloat(formData.get("cfg")),
            width: parseInt(formData.get("width")),
            height: parseInt(formData.get("height")),
            sampler_name: formData.get("sampler_name"),
            scheduler: formData.get("scheduler"),
            seed: nextSeed,
            model: formData.get("model"),
            image_url: storyboardFrames[activeFrameIndex], // base next frame on currently active frame!
            denoise: parseFloat(denoiseInput.value)
        };

        try {
            const response = await fetch("/api/generate_next", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || "Server returned error during frame animation.");
            }

            const result = await response.json();
            
            if (result.success) {
                // Append new frame to storyboard
                storyboardFrames.push(result.image_url);
                activeFrameIndex = storyboardFrames.length - 1;
                renderTimeline();
                setActiveFrame(activeFrameIndex);

                // Update info bar seed for verification
                infoSeed.textContent = result.seed;
            } else {
                alert("Next frame generation failed.");
            }
        } catch (error) {
            console.error(error);
            alert(`Animation Error: ${error.message}`);
        } finally {
            btnSubmit.disabled = false;
            btnNextFrame.disabled = false;
            loadingOverlay.classList.add("hidden");
        }
    });
});
