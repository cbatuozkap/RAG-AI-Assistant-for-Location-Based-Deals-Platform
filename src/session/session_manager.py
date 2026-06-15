

import uuid
from datetime import datetime, timedelta

from config.settings import SESSION_TIMEOUT_DAKIKA, MAX_SOHBET_GECMISI
from src.utils.logger import get_logger

logger = get_logger(__name__)

_sessionlar: dict[str, dict] = {}


def session_olustur() -> dict:
    session_id = str(uuid.uuid4())
    session = {
        "session_id":            session_id,
        "sohbet_gecmisi":        [],
        "onerilmis_mekan_idler": set(),
        "son_konum":             None,
        "son_kategori":          None,
        "son_ozellik":           None,
        "son_sehir":             None,
        "olusturulma_zamani":    datetime.now(),
        "son_aktivite":          datetime.now(),
        "ticket_adimi":          0,  # 0: yok, 1: başlık bekleniyor, 2: içerik bekleniyor
        "ticket_baslik":         None,
        "ticket_icerik":         None
    }
    _sessionlar[session_id] = session
    logger.debug(f"Session oluşturuldu: {session_id[:8]}...")
    return session


def session_getir(session_id: str) -> dict | None:
    """Session ID ile session'ı getirir. Timeout olduysa None döner."""
    session = _sessionlar.get(session_id)
    if not session:
        return None
    bekleme = datetime.now() - session["son_aktivite"]
    if bekleme > timedelta(minutes=SESSION_TIMEOUT_DAKIKA):
        session_sil(session_id)
        logger.info(f"Session timeout: {session_id[:8]}...")
        return None
    return session


def session_guncelle(
    session: dict,
    kullanici_mesaji: str,
    asistan_yaniti: str,
    arama_meta: dict | None = None,
) -> None:
    session["sohbet_gecmisi"].append({"role": "user",  "parts": [kullanici_mesaji]})
    session["sohbet_gecmisi"].append({"role": "model", "parts": [asistan_yaniti]})

    # Sohbet geçmişi sınırı
    if len(session["sohbet_gecmisi"]) > MAX_SOHBET_GECMISI:
        session["sohbet_gecmisi"] = session["sohbet_gecmisi"][-MAX_SOHBET_GECMISI:]

    if arama_meta:
        for sonuc in arama_meta.get("sonuclar", []):
            mekan_id = sonuc.get("metadata", {}).get("mekan_id")
            if mekan_id:
                session["onerilmis_mekan_idler"].add(mekan_id)

        if arama_meta.get("konum"):
            session["son_konum"] = arama_meta["konum"]
        if arama_meta.get("ozellik_alani"):
            session["son_ozellik"] = arama_meta["ozellik_alani"]
        if "kategori" in arama_meta:
            session["son_kategori"] = arama_meta["kategori"]
        if arama_meta.get("sehir"):
            session["son_sehir"] = arama_meta["sehir"]

    session["son_aktivite"] = datetime.now()


def session_sifirla(session_id: str) -> bool:
    session = _sessionlar.get(session_id)
    if not session:
        return False
    session["sohbet_gecmisi"]        = []
    session["onerilmis_mekan_idler"] = set()
    session["son_konum"]             = None
    session["son_kategori"]          = None
    session["son_ozellik"]           = None
    session["son_sehir"]             = None
    session["son_aktivite"]          = datetime.now()
    session["ticket_adimi"]          = 0
    session["ticket_baslik"]         = None
    session["ticket_icerik"]         = None  
    logger.info(f"Session sıfırlandı: {session_id[:8]}...")
    return True


def session_sil(session_id: str) -> bool:
    if session_id in _sessionlar:
        del _sessionlar[session_id]
        return True
    return False


def suresi_dolmus_sessionlari_temizle() -> int:
    simdi     = datetime.now()
    silinecek = [
        sid for sid, s in _sessionlar.items()
        if simdi - s["son_aktivite"] > timedelta(minutes=SESSION_TIMEOUT_DAKIKA)
    ]
    for sid in silinecek:
        del _sessionlar[sid]
    if silinecek:
        logger.info(f"{len(silinecek)} timeout session temizlendi.")
    return len(silinecek)


def aktif_session_sayisi() -> int:
    return len(_sessionlar)
