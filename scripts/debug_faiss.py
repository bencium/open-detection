import faiss
import numpy as np

print("Creating index...")
d = 1024
index = faiss.IndexFlatIP(d)
data = np.random.rand(10, d).astype('float32')
faiss.normalize_L2(data)
print("Adding to index...")
index.add(data)
print("Done.")
print(index.ntotal)
