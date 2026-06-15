"""
Kullanıcı mesajını SOHBET veya ARAMA olarak sınıflandırır.
"""

import google.generativeai as genai

from config.settings import GEMINI_API_KEY, GEMINI_MODEL
from config.constants import DEVAM_SORGULARI
from src.assistant.prompts import SINIFLANDIRMA_PROMPT
from src.utils.logger import get_logger

logger = get_logger(__name__)

genai.configure(api_key=GEMINI_API_KEY)
_llm = genai.GenerativeModel(GEMINI_MODEL)


def mesaj_siniflandir(kullanici_mesaji: str, sohbet_gecmisi: list) -> str:
    """
    Döner: "SOHBET" veya "ARAMA"
    """
    gecmis_ozet = "\n".join(f"{m['role']}: {m['parts'][0]}" for m in sohbet_gecmisi[-4:])
    prompt = SINIFLANDIRMA_PROMPT.format(
        gecmis=gecmis_ozet or "Yok",
        mesaj=kullanici_mesaji,
    )
    yanit = _llm.generate_content(prompt).text.strip().upper()
    if "DESTEK" in yanit:
        return "DESTEK"
    return "SOHBET" if "SOHBET" in yanit else "ARAMA"


def devam_sorgusu_mu(mesaj: str) -> bool:
    """'Başka ne önerirsin' tarzı devam sorgusu tespiti."""
    mesaj_lower = mesaj.lower()
    return any(t in mesaj_lower for t in DEVAM_SORGULARI)


def kategori_tespit_et(kullanici_mesaji: str, sohbet_gecmisi: list) -> str | None:
    """
    Kullanıcı mesajından yemek kategorisini çıkarır.
    "Konakta döner yiyebileceğim yer" → "döner"
    """
    from src.assistant.prompts import KATEGORI_TESPIT_PROMPT
    gecmis_ozet = "\n".join(f"{m['role']}: {m['parts'][0]}" for m in sohbet_gecmisi[-2:])
    prompt = KATEGORI_TESPIT_PROMPT.format(
        gecmis=gecmis_ozet or "Yok",
        mesaj=kullanici_mesaji,
    )
    try:
        yanit = _llm.generate_content(prompt).text.strip().lower()
        return None if yanit == "yok" else yanit
    except Exception as e:
        logger.warning(f"Kategori tespit hatası: {e}")
        return None
