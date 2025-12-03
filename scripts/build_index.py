import argparse
import logging
import pickle
from pathlib import Path
from typing import List, Dict

import numpy as np

try:
    import faiss
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("Please install dependencies: pip install -e .[ml]")
    exit(1)

# Import chunking utility
# Note: We need to make sure scripts can import src. 
# In the dev environment with pip install -e ., this works.
from aidetect.ingestion import chunk_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def build_index(corpus_dir: str, output_dir: str, model_name: str = "BAAI/bge-large-en", device: str = "cpu"):
    corpus_path = Path(corpus_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    logger.info(f"Loading model: {model_name} on {device}...")
    model = SentenceTransformer(model_name, device=device)

    documents: List[str] = []
    doc_map: Dict[int, str] = {}
    
    logger.info(f"Scanning {corpus_path} for .txt and .md files...")
    files = list(corpus_path.glob("**/*.txt")) + list(corpus_path.glob("**/*.md"))
    
    if not files:
        logger.warning("No text files found in corpus directory.")
        return

    chunk_id_counter = 0
    
    # Config for plagiarism index chunks (smaller than AI detection chunks)
    INDEX_CHUNK_SIZE = 100  # words ~ 130 tokens
    INDEX_OVERLAP = 20      # words
    
    for file_path in files:
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
            if not text:
                continue
                
            # Chunk the document
            chunks = chunk_text(text, max_tokens=INDEX_CHUNK_SIZE, overlap=INDEX_OVERLAP)
            
            for chunk in chunks:
                documents.append(chunk)
                # Store the full source + chunk text + filename could be better, 
                # but for now just storing the text snippet for display
                doc_map[chunk_id_counter] = f"[{file_path.name}] {chunk}"
                chunk_id_counter += 1
                
        except Exception as e:
            logger.error(f"Error reading {file_path}: {e}")

    if not documents:
        logger.warning("No valid documents to index.")
        return

    logger.info(f"Encoding {len(documents)} chunks from {len(files)} files...")
    embeddings = model.encode(documents, show_progress_bar=True)
    
    embeddings = np.array(embeddings).astype("float32")
    faiss.normalize_L2(embeddings)

    dimension = embeddings.shape[1]
    logger.info(f"Building FAISS index (dim={dimension})...")
    
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    index_file = output_path / "index.faiss"
    map_file = output_path / "doc_map.pkl"

    logger.info(f"Saving index to {index_file}...")
    faiss.write_index(index, str(index_file))
    
    logger.info(f"Saving document map to {map_file}...")
    with open(map_file, "wb") as f:
        pickle.dump(doc_map, f)
        
    logger.info("Index build complete.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build FAISS index from text corpus.")
    parser.add_argument("--corpus", required=True, help="Directory containing .txt/.md files")
    parser.add_argument("--output", required=True, help="Directory to save index")
    parser.add_argument("--model", default="BAAI/bge-large-en", help="HuggingFace embedding model")
    parser.add_argument("--device", default="cpu", help="Device (cpu/cuda)")
    
    args = parser.parse_args()
    build_index(args.corpus, args.output, args.model, args.device)