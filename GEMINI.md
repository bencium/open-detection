# aidetection-diy

## Project Overview
`aidetection-diy` is an open-source scaffold for an AI-origin and plagiarism detection toolkit. It aims to provide a transparent, privacy-focused alternative to black-box detection services. The system is designed to verify the originality of text submissions and flag AI-generated content using local models.

### Key Features (Goals)
- **AI-Origin Detection:** Estimates the likelihood of text being AI-generated using models like RoBERTa.
- **Plagiarism Detection:** Identifies potential plagiarism using shingling/winnowing and semantic search.
- **Privacy First:** Designed to run locally or self-hosted without sending data to external third-party APIs.
- **Interfaces:** Command-line interface (CLI) and REST API (FastAPI).

## Technical Architecture
- **Language:** Python (>=3.10)
- **Core Libraries:**
    - `torch`, `transformers`: For AI detection models.
    - `sentence-transformers`, `faiss-cpu`: For semantic search and embeddings.
    - `fastapi`, `uvicorn`: For the REST API.
    - `click`: For the CLI.
    - `scikit-learn`, `numpy`: For numerical operations.
- **Configuration:** YAML-based configuration (`configs/default.yaml`).

## Directory Structure
- `src/aidetect/`: Main library source code.
    - `cli.py`: CLI entry point.
    - `server.py`: FastAPI server entry point.
    - `detection.py`: Core AI detection logic.
    - `plagiarism.py`: Plagiarism detection logic.
    - `ingestion.py`: Text normalization and chunking.
    - `reporting.py`: Report generation (JSON/HTML).
- `configs/`: Configuration files (e.g., `default.yaml`).
- `samples/`: Sample text files for testing.
- `tests/`: Unit and smoke tests.
- `scripts/`: Helper scripts (currently empty scaffold).

## Setup and Installation

1.  **Create a Virtual Environment:**
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

2.  **Install Dependencies:**
    ```bash
    source .venv/bin/activate
    pip install -e .[ml]
    ```

## Usage

### CLI
The CLI provides commands for detection, plagiarism checking, and combined analysis.

*   **AI Detection:**
    ```bash
    source .venv/bin/activate && python3 -m aidetect.cli detect samples/text.txt --config configs/default.yaml
    ```

*   **Plagiarism Check:**
    ```bash
    source .venv/bin/activate && python3 -m aidetect.cli plagiarism samples/text.txt
    ```

*   **Combined Report:**
    ```bash
    source .venv/bin/activate && python3 -m aidetect.cli combined samples/text.txt --output-html report.html
    ```

### Server
Start the FastAPI server:
```bash
source .venv/bin/activate
uvicorn aidetect.server:app --reload
```
*   API will be available at `http://127.0.0.1:8000`.
*   Docs available at `http://127.0.0.1:8000/docs`.

## Development Status
**Current Status:** Scaffold / Prototype.
*   The project contains the structural layout and dependency definitions.
*   Real model checkpoints and datasets need to be configured.
*   `scripts/` directory is currently empty.
