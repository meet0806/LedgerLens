"""Local vector retrieval. No hosted services, downloads, or remote embedding calls."""
import json
import os
from functools import lru_cache
from threading import Lock

import chromadb
from sklearn.feature_extraction.text import TfidfVectorizer

from matching import DATA

MODEL = "sentence-transformers/distiluse-base-multilingual-cased-v2"
POLICIES = json.loads((DATA / "policies.json").read_text(encoding="utf-8"))
_lock = Lock()


@lru_cache(maxsize=1)
def index():
    documents = [p["title"] + ". " + p["text"] for p in POLICIES]
    if os.getenv("AP_EMBEDDINGS", "semantic") == "semantic":
        os.environ["USE_TF"] = "0"
        os.environ["HF_HUB_OFFLINE"] = "1"
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(MODEL, local_files_only=True, device="cpu")
        def encode(strings):
            return model.encode(strings, normalize_embeddings=True).tolist()
    else:
        model = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit(documents)
        def encode(strings):
            return model.transform(strings).toarray().tolist()
    client = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False))
    collection = client.get_or_create_collection(
        name="ap_policies", metadata={"hnsw:space": "cosine"}, embedding_function=None
    )
    collection.upsert(ids=[p["id"] for p in POLICIES], documents=documents,
                      embeddings=encode(documents), metadatas=POLICIES)
    return collection, encode


def retrieve(flags):
    if not flags:
        return []
    with _lock:
        collection, encode = index()
        hits = collection.query(query_embeddings=encode(flags), n_results=1)
    evidence = {}
    for items, distances in zip(hits["metadatas"], hits["distances"]):
        if not items or distances[0] >= 0.999:
            raise ValueError("No relevant policy found. Review manually.")
        policy = items[0]
        evidence[policy["id"]] = policy
    return list(evidence.values())
