"""
Kullanıcı mesajından konum, şehir, özellik ve fiyat tespiti.
"""

import re
from config.constants import OZELLIK_TETIKLEYICILER, KONUM_KARA_LISTE
from src.utils.logger import get_logger

logger = get_logger(__name__)

_BILINEN_KONUMLAR: dict[str, str] = {}

# Türkiye'nin büyükşehirleri — şehir seviyesinde tespit için
BILINEN_SEHIRLER: dict[str, str] = {
    "izmir": "İzmir",
    "istanbul": "İstanbul",
    "ankara": "Ankara",
    "bursa": "Bursa",
    "antalya": "Antalya",
    "adana": "Adana",
    "konya": "Konya",
    "gaziantep": "Gaziantep",
    "mersin": "Mersin",
    "kayseri": "Kayseri",
    "eskişehir": "Eskişehir",
    "diyarbakır": "Diyarbakır",
    "samsun": "Samsun",
    "denizli": "Denizli",
    "şanlıurfa": "Şanlıurfa",
    "trabzon": "Trabzon",
    "manisa": "Manisa",
    "kocaeli": "Kocaeli",
    "izmit": "İzmit",
    "muğla": "Muğla",
    "balıkesir": "Balıkesir",
    "malatya": "Malatya",
    "erzurum": "Erzurum",
    "van": "Van",
    "batman": "Batman",
    "elazığ": "Elazığ",
    "gebze": "Gebze",
    "bodrum": "Bodrum",
    "marmaris": "Marmaris",
    "fethiye": "Fethiye",
    "alanya": "Alanya",
    "çanakkale": "Çanakkale",
    "edirne": "Edirne",
    "tekirdağ": "Tekirdağ",
}

# Hal ekleri — konum tespitinde kullanılır
_SONEK = r"(?:'?(?:da|de|ta|te|dan|den|tan|ten|ya|ye|a|e|ndaki|ndeki|daki|deki|taki|teki|nın|nin|nun|nün|ın|in|un|ün))?"


def konum_listesi_yukle(collection) -> None:
    global _BILINEN_KONUMLAR
    konumlar: dict[str, str] = {}
    offset, limit = 0, 500
    logger.info("Konum listesi oluşturuluyor...")
    while True:
        sonuc = collection.get(include=["metadatas"], limit=limit, offset=offset)
        tum_meta = sonuc.get("metadatas", [])
        if not tum_meta:
            break
        for meta in tum_meta:
            for alan in ["ilce", "semt"]:
                deger = meta.get(alan, "")
                if (deger and deger != "Bilinmiyor"
                        and len(deger) >= 3
                        and deger.lower() not in KONUM_KARA_LISTE):
                    konumlar[deger.lower()] = deger
        offset += limit
    _BILINEN_KONUMLAR = konumlar
    logger.info(f"Bilinen konum sayısı: {len(_BILINEN_KONUMLAR)}")


def sehir_tespit_et(mesaj: str) -> str | None:
    """Mesajda şehir adı arar. İlçe/semt tespitinden önce çalışır."""
    mesaj_lower = mesaj.lower()
    for sehir_lower, sehir_orijinal in sorted(BILINEN_SEHIRLER.items(), key=lambda x: len(x[0]), reverse=True):
        pattern = r"(?<![a-zçğıöşü])" + re.escape(sehir_lower) + _SONEK + r"(?![a-zçğıöşü])"
        if re.search(pattern, mesaj_lower):
            logger.info(f"Şehir tespit edildi: {sehir_orijinal}")
            return sehir_orijinal
    return None


def konum_tespit_et(mesaj: str) -> str | None:
    """İlçe/semt tespiti. Negatif bağlamları (hariç, dışında) göz ardı eder."""
    mesaj_lower = mesaj.lower()
    sirali = sorted(_BILINEN_KONUMLAR.items(), key=lambda x: len(x[0]), reverse=True)
    
    for konum_lower, konum_orijinal in sirali:
        pattern = r"(?<![a-zçğıöşü])" + re.escape(konum_lower) + _SONEK + r"(?![a-zçğıöşü])"
        match = re.search(pattern, mesaj_lower)
        
        if match:
            # Eşleşen kelimeden sonraki kısmı al
            sonraki_kisim = mesaj_lower[match.end():].strip()
            
            # Negatif kelime kontrolü
            negatifler = ("dışında", "hariç", "haric", "olmasın", "değil", "istemiyorum")
            if sonraki_kisim.startswith(negatifler):
                logger.info(f"🚫 Konum yakalandı ama NEGATİF bağlam sebebiyle reddedildi: {konum_orijinal}")
                return None
                
            logger.info(f"📍 İlçe/semt tespit edildi: {konum_orijinal}")
            return konum_orijinal
            
    return None


def ozellik_tespit_et(mesaj: str) -> str | None:
    mesaj_lower = mesaj.lower()
    for tetikleyici, metadata_alani in OZELLIK_TETIKLEYICILER.items():
        if tetikleyici in mesaj_lower:
            return metadata_alani
    return None


def fiyat_tespit_et(mesaj: str) -> dict | None:
    mesaj_lower = mesaj.lower()
    match = re.search(r"(\d+)\s*(?:₺|tl|lira)", mesaj_lower)
    if not match:
        return None
    deger = float(match.group(1))
    alt_list = ["üstünde", "üstü", "fazla", "üzeri", "yukarısı"]
    operator = "$gte" if any(k in mesaj_lower for k in alt_list) else "$lte"
    return {"deger": deger, "operator": operator}