# aidetection-diy

Open-source scaffold for an AI-origin + plagiarism detector with CLI and FastAPI server. See `prd.md` for goals.

## Why Choose aidetection-diy?

Commercial "AI Detector" companies often sell fear and certainty ("98% AI!"), but they act like a "Black Box"—you never know *why* they flagged a document.

**We are different:**
1.  **Transparency ("Glass Box"):** We show you exactly *which parts* of the text look suspicious and *why*. You don't just get a score; you get evidence.
2.  **Privacy:** This runs entirely on **your computer**. You don't need to upload your private essays, thesis, or articles to a cloud server where they might be stolen or used to train future AI.
3.  **You Control the Sensitivity:** Commercial tools decide what "cheating" looks like. Here, you can set the sensitivity. Want to catch everything? Set it high. Want to avoid falsely accusing students? Set it low.
4.  **Free & Open:** No subscriptions, no hidden fees. The code is open for anyone to inspect.

## Usage for Non-Technical Users

While this is a technical tool, you can run it on your own computer with a few steps.

**Prerequisites:**
- You need to have [Python 3.10+](https://www.python.org/downloads/) installed.

**1. Setup (Do this once):**
Open your terminal (Command Prompt on Windows, Terminal on Mac/Linux) and paste these commands:
```bash
# Create a contained environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate

# Install the tool
pip install -e .[ml]
```

**2. Running a Check:**
To check a file (e.g., `samples/text.txt`), run:
```bash
# Make sure your environment is active (if you just opened a new terminal)
source .venv/bin/activate 

# Run the detector
python3 -m aidetect.cli detect samples/text.txt --config configs/default.yaml
```
You will see a report showing the AI probability and any flagged sections.

## Quickstart (Developers)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[ml]
python3 -m aidetect.cli detect samples/text.txt --config configs/default.yaml
uvicorn aidetect.server:app --reload
```

## Layout
- `src/aidetect/`: library code
- `configs/`: sample configs
- `tests/`: minimal smoke tests
- `scripts/`: helper scripts (index building, data prep)

## Status
Scaffold only; replace dummy models with real checkpoints and plug in your datasets before use.