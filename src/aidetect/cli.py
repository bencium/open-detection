import json
import pathlib
from typing import Optional

import click

from .config import load_config
from .detection import Detector
from .ingestion import chunk_text, normalize, read_text
from .plagiarism import PlagiarismDetector
from .reporting import DetectionReport


@click.group()
@click.option("--config", "config_path", default="configs/default.yaml", type=click.Path(exists=True))
@click.pass_context
def cli(ctx: click.Context, config_path: str):
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(config_path)


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--threshold", default=None, type=float, help="AI recommendation threshold (0-1)")
@click.pass_context
def detect(ctx: click.Context, path: str, threshold: Optional[float]):
    cfg = ctx.obj["config"]
    text = normalize(read_text(path))
    chunks = chunk_text(text, max_tokens=cfg.model.get("max_tokens", 8000))
    detector = Detector(cfg.model.get("classifier", "roberta-base-openai-detector"), cfg.model.get("device", "cpu"))
    scores = detector.score(chunks)
    report = DetectionReport(text=text, scores=scores, matches=[], threshold=threshold or cfg.thresholds.get("ai_recommend", 0.75))
    click.echo(report.to_json())


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--top-k", default=3, show_default=True, type=int)
@click.pass_context
def plagiarism(ctx: click.Context, path: str, top_k: int):
    cfg = ctx.obj["config"]
    text = read_text(path)
    
    index_dir = cfg.plagiarism.get("index_dir", "data/index")
    detector = PlagiarismDetector(
        index_dir=index_dir,
        embedding_model=cfg.model.get("embeddings", "BAAI/bge-large-en"),
        device=cfg.model.get("device", "cpu")
    )
    detector.load_resources()
    
    matches = detector.search(
        text, 
        top_k=top_k, 
        threshold=cfg.thresholds.get("plagiarism_semantic", 0.8)
    )
    click.echo(json.dumps({"matches": [m.__dict__ for m in matches]}, indent=2))


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--output-html", type=click.Path())
@click.option("--threshold", default=None, type=float)
@click.pass_context
def combined(ctx: click.Context, path: str, output_html: Optional[str], threshold: Optional[float]):
    cfg = ctx.obj["config"]
    text = normalize(read_text(path))
    
    # AI Detection
    chunks = chunk_text(text, max_tokens=cfg.model.get("max_tokens", 8000))
    ai_detector = Detector(cfg.model.get("classifier", "roberta-base-openai-detector"), cfg.model.get("device", "cpu"))
    scores = ai_detector.score(chunks)
    
    # Plagiarism Detection
    index_dir = cfg.plagiarism.get("index_dir", "data/index")
    plag_detector = PlagiarismDetector(
        index_dir=index_dir,
        embedding_model=cfg.model.get("embeddings", "BAAI/bge-large-en"),
        device=cfg.model.get("device", "cpu")
    )
    plag_detector.load_resources()
    matches = plag_detector.search(text, top_k=3, threshold=cfg.thresholds.get("plagiarism_semantic", 0.8))
    
    report = DetectionReport(text=text, scores=scores, matches=matches, threshold=threshold or cfg.thresholds.get("ai_recommend", 0.75))

    if output_html:
        pathlib.Path(output_html).write_text(report.to_html(), encoding="utf-8")
        click.echo(f"wrote {output_html}")
    else:
        click.echo(report.to_json())


if __name__ == "__main__":
    cli()