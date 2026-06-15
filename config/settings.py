

import os
from pathlib import Path
from dotenv import load_dotenv

# Proje kök dizini
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ── API 
GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL    = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TICKET_API_KEY = os.getenv("TICKET_API_KEY", "")

# ── Embedding & ChromaDB 
EMBEDDING_MODEL  = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-mpnet-base-v2")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")   # "cuda" varsa .env'den ayarla
CHROMA_DB_PATH   = str(BASE_DIR / os.getenv("CHROMA_DB_PATH", "data/vectorstore"))
COLLECTION_NAME  = os.getenv("COLLECTION_NAME", "yemek_asistani_v1")

# ── Veri yolları 
RAW_DATA_PATH       = BASE_DIR / "data" / "raw" / "places"
PROCESSED_DATA_PATH = BASE_DIR / "data" / "processed" / "rag_hazir_veri.json"

# ── Arama parametreleri 
ARAMA_SONUC_SAYISI    = int(os.getenv("ARAMA_SONUC_SAYISI", "5"))
MAX_AYNI_MEKAN_SONUCU = int(os.getenv("MAX_AYNI_MEKAN_SONUCU", "2"))
MESAFE_ESIGI          = float(os.getenv("MESAFE_ESIGI", "0.8"))
PUAN_AGIRLIGI         = float(os.getenv("PUAN_AGIRLIGI", "0.3"))
BATCH_BOYUTU          = int(os.getenv("BATCH_BOYUTU", "500"))

# ── Session 
SESSION_TIMEOUT_DAKIKA = int(os.getenv("SESSION_TIMEOUT_DAKIKA", "30"))
MAX_SOHBET_GECMISI     = int(os.getenv("MAX_SOHBET_GECMISI", "20"))

# ── Coğrafi kısıt ────────────────────────────────────────────
DEFAULT_SEHIR = os.getenv("DEFAULT_SEHIR", "")

# ── Asistan 
ASISTAN_ADI = os.getenv("ASISTAN_ADI", "Bizce Yemek Asistanı")
