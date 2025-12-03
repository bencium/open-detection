from sentence_transformers import SentenceTransformer
print("Loading model...")
model = SentenceTransformer("BAAI/bge-large-en")
print("Encoding...")
emb = model.encode(["Hello world"])
print("Done.")
print(emb.shape)
