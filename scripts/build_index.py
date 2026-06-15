"""
ChromaDB index ilk kurulum.
Çalıştır: python scripts/build_index.py
"""

import json
import chromadb
from chromadb.utils import embedding_functions

from config.settings import (
    EMBEDDING_MODEL, EMBEDDING_DEVICE,
    CHROMA_DB_PATH, COLLECTION_NAME,
    PROCESSED_DATA_PATH, BATCH_BOYUTU,
)
from src.pipeline.prepare_data import pipeline_calistir
from src.utils.logger import get_logger

logger = get_logger(__name__)


def metadata_temizle(metadata: dict) -> dict:
    """ChromaDB sadece str, int, float, bool kabul eder."""
    temiz = {}
    for k, v in metadata.items():
        if isinstance(v, bool):
            temiz[k] = v
        elif isinstance(v, (str, int, float)):
            temiz[k] = v
    return temiz


def index_olustur(yeniden_isle: bool = False) -> None:
    # 1. Veri hazırla
    if yeniden_isle or not PROCESSED_DATA_PATH.exists():
        logger.info("Veri işleniyor...")
        pipeline_calistir()
    else:
        logger.info(f"Mevcut işlenmiş veri kullanılıyor: {PROCESSED_DATA_PATH}")

    # 2. Yükle
    with open(PROCESSED_DATA_PATH, "r", encoding="utf-8") as f:
        rag_verileri = json.load(f)
    logger.info(f"{len(rag_verileri)} kayıt yüklendi.")

    # 3. Embedding modeli
    logger.info(f"Embedding modeli yükleniyor: {EMBEDDING_MODEL}")
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL,
        device=EMBEDDING_DEVICE,
    )

    # 4. ChromaDB
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    try:
        client.delete_collection(name=COLLECTION_NAME)
        logger.info(f"Eski koleksiyon silindi: {COLLECTION_NAME}")
    except Exception:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )
    logger.info(f"Koleksiyon oluşturuldu: {COLLECTION_NAME}")

    # 5. Toplu yükle
    toplam   = len(rag_verileri)
    yuklenen = 0
    for i in range(0, toplam, BATCH_BOYUTU):
        batch     = rag_verileri[i:i + BATCH_BOYUTU]
        ids       = [k["id"] for k in batch]
        documents = [k["page_content"] for k in batch]
        metadatas = [metadata_temizle(k["metadata"]) for k in batch]
        collection.add(ids=ids, documents=documents, metadatas=metadatas)
        yuklenen += len(batch)
        logger.info(f"{yuklenen}/{toplam} yüklendi...")

    # 6. Doğrulama
    gercek = collection.count()
    if gercek == yuklenen:
        logger.info(f" Index hazır. Toplam kayıt: {gercek}")
    else:
        logger.warning(f" Sayı uyuşmuyor! Yüklenen={yuklenen}, DB={gercek}")

    # 7. Boolean filtre testi
    kopek = collection.get(where={"allows_dogs": {"$eq": True}}, limit=1, include=["metadatas"])
    vejt  = collection.get(where={"serves_vegetarian_food": {"$eq": True}}, limit=1, include=["metadatas"])
    logger.info(f"Köpek dostu: {' ' + kopek['metadatas'][0].get('mekan_adi','?') if kopek['ids'] else ' Kayıt yok'}")
    logger.info(f"Vejetaryen : {' ' + vejt['metadatas'][0].get('mekan_adi','?') if vejt['ids'] else ' Kayıt yok'}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--yeniden-isle", action="store_true", help="Ham veriyi yeniden işle")
    args = parser.parse_args()
    index_olustur(yeniden_isle=args.yeniden_isle)
