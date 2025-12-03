from fastapi import FastAPI, UploadFile
from fastapi.responses import JSONResponse

from .config import load_config
from .detection import Detector
from .ingestion import chunk_text, normalize, read_text
from .plagiarism import detect_plagiarism
from .reporting import DetectionReport

config = load_config("configs/default.yaml")
detector = Detector(model_name=config.model.get("classifier", "roberta-base-openai-detector"), device=config.model.get("device", "cpu"))
app = FastAPI(title="aidetect", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/detect")
async def detect(file: UploadFile):
    text = (await file.read()).decode("utf-8", errors="ignore")
    text = normalize(text)
    chunks = chunk_text(text, max_tokens=config.model.get("max_tokens", 8000))
    scores = detector.score(chunks)
    report = DetectionReport(text=text, scores=scores, matches=[], threshold=config.thresholds.get("ai_recommend", 0.75))
    return JSONResponse(content=report.__dict__ | {"recommendation": report.recommendation})


@app.post("/plagiarism")
async def plagiarism(file: UploadFile):
    text = (await file.read()).decode("utf-8", errors="ignore")
    matches = detect_plagiarism(text, corpus={})
    return JSONResponse(content={"matches": [m.__dict__ for m in matches]})


@app.post("/combined")
async def combined(file: UploadFile):
    text = (await file.read()).decode("utf-8", errors="ignore")
    text = normalize(text)
    chunks = chunk_text(text, max_tokens=config.model.get("max_tokens", 8000))
    scores = detector.score(chunks)
    matches = detect_plagiarism(text, corpus={})
    report = DetectionReport(text=text, scores=scores, matches=matches, threshold=config.thresholds.get("ai_recommend", 0.75))
    return JSONResponse(content=report.__dict__ | {"recommendation": report.recommendation})
