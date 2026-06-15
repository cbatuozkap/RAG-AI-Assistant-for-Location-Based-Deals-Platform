"""
ChromaDB semantik arama — hibrit strateji.
1. Metadata filtreli semantik arama (konum + özellik + fiyat)
2. Mekan adında anahtar kelime geçen direkt metadata araması
3. Fallback: filtreleri kademeli düşür
"""

import re
import chromadb
from chromadb.utils import embedding_functions

from config.settings import (
    GEMINI_API_KEY, GEMINI_MODEL,
    EMBEDDING_MODEL, EMBEDDING_DEVICE,
    CHROMA_DB_PATH, COLLECTION_NAME,
    ARAMA_SONUC_SAYISI, MAX_AYNI_MEKAN_SONUCU,
    MESAFE_ESIGI, PUAN_AGIRLIGI,
)
from src.search.filters import (
    konum_tespit_et, sehir_tespit_et,
    ozellik_tespit_et, fiyat_tespit_et,
    konum_listesi_yukle,
)
from src.assistant.prompts import SORGU_ANALIZ_PROMPT
from src.utils.logger import get_logger

import google.generativeai as genai

logger = get_logger(__name__)

genai.configure(api_key=GEMINI_API_KEY)
_llm = genai.GenerativeModel(GEMINI_MODEL)

_ef = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=EMBEDDING_MODEL,
    device=EMBEDDING_DEVICE,
)
_chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
collection = _chroma_client.get_collection(name=COLLECTION_NAME, embedding_function=_ef)

konum_listesi_yukle(collection)


#  LLM sorgu analizi 

def sorgu_analiz_et(kullanici_mesaji: str, sohbet_gecmisi: list) -> dict:
    gecmis_ozet = "\n".join(
        f"{m['role']}: {m['parts'][0]}" for m in sohbet_gecmisi[-4:]
    )
    prompt = SORGU_ANALIZ_PROMPT.format(
        gecmis=gecmis_ozet or "Yok",
        mesaj=kullanici_mesaji,
    )
    yanit = _llm.generate_content(prompt).text.strip()
    tip = "IKISI"
    kelimeler = kullanici_mesaji

    for satir in yanit.split("\n"):
        satir = satir.strip()
        if satir.startswith("TIP:"):
            tip_ham = satir.replace("TIP:", "").strip().upper()
            tip = "MEKAN" if "MEKAN" in tip_ham else ("URUN" if "URUN" in tip_ham else "IKISI")
        elif satir.startswith("KELIMELER:"):
            ham = satir.replace("KELIMELER:", "").strip()
            kelimeler = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", ham)).strip().lower()

    logger.info(f"Analiz → TIP:{tip} | KELIMELER:{kelimeler}")
    return {"anahtar_kelimeler": kelimeler, "sorgu_tipi": tip}


#  Skor hesaplama 

def nihai_skor_hesapla(mesafe: float, puan: float) -> float:
    if puan == 0.0:
        return mesafe * 0.7 + 0.3
    return mesafe * (1 - PUAN_AGIRLIGI) + (1 - puan / 5) * PUAN_AGIRLIGI


def cesitlendir(sonuclar: list, limit: int) -> list:
    """Aynı mekandan MAX_AYNI_MEKAN_SONUCU kadar sonuç bırakır."""
    sayac: dict[str, int] = {}
    filtreli = []
    for s in sonuclar:
        mid = s["metadata"].get("mekan_id", "?")
        sayac[mid] = sayac.get(mid, 0)
        if sayac[mid] < MAX_AYNI_MEKAN_SONUCU:
            filtreli.append(s)
            sayac[mid] += 1
        if len(filtreli) >= limit:
            break
    return filtreli


#  Sorgu yardımcıları 

def _ara(kayit_turu: str, where: dict, anahtar: str, limit: int) -> list:
    """Güvenli ChromaDB sorgusu."""
    try:
        genis = min(limit * 6, 60)
        sonuc = collection.query(
            query_texts=[anahtar],
            n_results=genis,
            where=where,
        )
        return [
            {"icerik": doc, "metadata": meta, "mesafe": dist}
            for doc, meta, dist in zip(
                sonuc["documents"][0],
                sonuc["metadatas"][0],
                sonuc["distances"][0],
            )
        ]
    except Exception as e:
        logger.warning(f"ChromaDB sorgu hatası: {e}")
        return []


def _where(kayit_turu, konum=None, sehir=None, ozellik=None, fiyat=None) -> dict:
    filtreler = [{"kayit_turu": {"$eq": kayit_turu}}]
    if sehir:
        filtreler.append({"sehir": {"$eq": sehir}})
    if konum:
        filtreler.append({
            "$or": [
                {"ilce": {"$eq": konum}},
                {"semt": {"$eq": konum}},
            ]
        })
    if ozellik:
        filtreler.append({ozellik: {"$eq": True}})
    if fiyat and kayit_turu == "urun":
        filtreler.append({"fiyat": {fiyat["operator"]: fiyat["deger"]}})
    return {"$and": filtreler} if len(filtreler) > 1 else filtreler[0]


# Mekan adında kelime araması 

def mekan_adinda_ara(anahtar: str, konum: str | None, sehir: str | None, limit: int) -> list:
    """
    Mekan adında anahtar kelimenin geçip geçmediğini metadata üzerinden kontrol eder.
    Embedding kalitesinden bağımsız çalışır — kokoreç, lahmacun, pideci gibi
    mekan adında geçen yemek türleri için kritik.
    """
    kelimeler = anahtar.lower().split()
    if not kelimeler:
        return []

    try:
        # Konum/sehir filtresiyle mekan kayıtlarını çek
        filtreler = [{"kayit_turu": {"$eq": "mekan"}}]
        if sehir:
            filtreler.append({"sehir": {"$eq": sehir}})
        if konum:
            filtreler.append({
                "$or": [
                    {"ilce": {"$eq": konum}},
                    {"semt": {"$eq": konum}},
                ]
            })
        where = {"$and": filtreler} if len(filtreler) > 1 else filtreler[0]

        # Daha geniş çek, sonra filtrele
        sonuc = collection.query(
            query_texts=[anahtar],
            n_results=min(limit * 10, 100),
            where=where,
        )

        eslesenler = []
        aranan_tam_metin = anahtar.lower()
        
        for doc, meta, dist in zip(
            sonuc["documents"][0],
            sonuc["metadatas"][0],
            sonuc["distances"][0],
        ):
            mekan_adi_lower = meta.get("mekan_adi", "").lower()
            icerik_lower = doc.lower()
            
            # 1. Mekan adında kelimelerin hepsi birden geçiyorsa (Çok güçlü eşleşme)
            # 2. Veya aranan tam metin direkt mekan adında veya içerikte geçiyorsa
            hepsi_mekanda_var_mi = all(k in mekan_adi_lower for k in kelimeler)
            
            if hepsi_mekanda_var_mi or (aranan_tam_metin in mekan_adi_lower) or (aranan_tam_metin in icerik_lower):
                eslesenler.append({"icerik": doc, "metadata": meta, "mesafe": dist * 0.8})  # bonus skor

        return eslesenler

    except Exception as e:
        logger.warning(f"Mekan adı araması hatası: {e}")
        return []


#  Ana arama fonksiyonu 

def chroma_ara(
    anahtar: str,
    sorgu_tipi: str,
    konum: str | None,
    sehir: str | None,
    ozellik: str | None,
    fiyat: dict | None,
    limit: int,
) -> tuple[list, bool, bool]:
    """
    Hibrit arama stratejisi:
    1. Semantik arama (tam filtre)
    2. Mekan adında direkt kelime eşleşmesi
    3. Fallback: filtreleri kademeli düşür

    Döner: (sonuclar, ozellik_basarisiz, konum_basarisiz)
    """

    def fallback(kayit_turu: str) -> tuple[list, bool, bool]:
        # Adım 1: Tam filtre
        s = _ara(kayit_turu, _where(kayit_turu, konum, sehir, ozellik, fiyat), anahtar, limit)
        if s:
            return s, False, False

        # Adım 2: Özellik/fiyat düşür
        if ozellik or fiyat:
            s = _ara(kayit_turu, _where(kayit_turu, konum, sehir), anahtar, limit)
            if s:
                return s, bool(ozellik), False

        # Adım 3: İlçe düşür, şehir kalsın
        if konum and sehir:
            s = _ara(kayit_turu, _where(kayit_turu, sehir=sehir), anahtar, limit)
            if s:
                return s, False, True

        # Adım 4: Şehir düşür, genel arama
        s = _ara(kayit_turu, _where(kayit_turu), anahtar, limit)
        return s, False, konum is not None

    tum: list = []
    o_basarisiz = False
    k_basarisiz = False

    # Hibrit: her zaman hem mekan hem ürün çek, sorgu tipine göre ağırlıklandır
    turler = []
    if sorgu_tipi == "MEKAN":
        turler = ["mekan"]
    elif sorgu_tipi == "URUN":
        turler = ["urun", "mekan"]  # ürün ararken mekan da çek
    else:  # IKISI
        turler = ["mekan", "urun"]

    for tur in turler:
        s, o_b, k_b = fallback(tur)
        if s:
            tum.extend(s)
            o_basarisiz = o_basarisiz or o_b
            k_basarisiz = k_basarisiz or k_b

    # Mekan adında direkt eşleşme — her zaman çalıştır
    mekan_adi_eslesme = mekan_adinda_ara(anahtar, konum, sehir, limit)
    if mekan_adi_eslesme:
        # Daha önce gelmemiş mekanları ekle
        mevcut_idler = {s["metadata"].get("mekan_id") for s in tum}
        yeni = [s for s in mekan_adi_eslesme if s["metadata"].get("mekan_id") not in mevcut_idler]
        tum.extend(yeni)
        if yeni:
            k_basarisiz = False  # Mekan adıyla bulduk, konum başarılı say

    return tum, o_basarisiz, k_basarisiz


# ── Public API ────────────────────────────────────────────────

def semantik_ara(
    kullanici_mesaji: str,
    sohbet_gecmisi: list | None = None,
    arama_limiti: int = ARAMA_SONUC_SAYISI,
    sabit_sehir: str | None = None,
) -> dict:
    if sohbet_gecmisi is None:
        sohbet_gecmisi = []

    # Konum ve şehir tespiti
    ilce_semt = konum_tespit_et(kullanici_mesaji)
    mesajdan_sehir = sehir_tespit_et(kullanici_mesaji)

    # Şehir önceliği: mesajdan tespit > session kilidi
    aktif_sehir = mesajdan_sehir or sabit_sehir

    ozellik = ozellik_tespit_et(kullanici_mesaji)
    fiyat   = fiyat_tespit_et(kullanici_mesaji)
    analiz  = sorgu_analiz_et(kullanici_mesaji, sohbet_gecmisi)

    logger.info(f"Konum:{ilce_semt} | Şehir:{aktif_sehir} | Özellik:{ozellik} | Fiyat:{fiyat} | SabitŞehir:{sabit_sehir}")

    ham, o_basarisiz, k_basarisiz = chroma_ara(
        anahtar=analiz["anahtar_kelimeler"],
        sorgu_tipi=analiz["sorgu_tipi"],
        konum=ilce_semt,
        sehir=aktif_sehir,
        ozellik=ozellik,
        fiyat=fiyat,
        limit=arama_limiti,
    )

    # Mesafe eşiği
    ham = [s for s in ham if s["mesafe"] <= MESAFE_ESIGI]

    # Skor hesapla ve sırala
    anahtar_lower = analiz["anahtar_kelimeler"].lower()
    for s in ham:
        baz_skor = nihai_skor_hesapla(s["mesafe"], s["metadata"].get("mekan_puani", 0.0))
        
        meta = s["metadata"]
        mekan_adi_lower = meta.get("mekan_adi", "").lower()
        urun_adi_lower = meta.get("urun_adi", "").lower()
        
        # Tam Eşleşme Bonusu: Aranan kelime direkt ürün adı veya mekan adında var mı?
        # Varsa, skorunu yarı yarıya düşürerek (düşük skor = daha iyi) en başa roketle!
        if anahtar_lower and (anahtar_lower in mekan_adi_lower or anahtar_lower in urun_adi_lower):
            baz_skor *= 0.4
            logger.info(f" TAM EŞLEŞME BONUSU: [{meta.get('kayit_turu')}] {meta.get('mekan_adi')} (Kelime: {anahtar_lower})")
            
        s["skor"] = baz_skor

    ham.sort(key=lambda x: x["skor"])

    # Çeşitlendirme
    sonuclar = cesitlendir(ham, arama_limiti)

    logger.info(f"Sonuç: {len(sonuclar)} | KonumBaşarısız:{k_basarisiz} | ÖzellikBaşarısız:{o_basarisiz}")
    for s in sonuclar:
        logger.info(
            f"  [{s['metadata'].get('kayit_turu')}] "
            f"{s['metadata'].get('mekan_adi','?')} | "
            f"{s['metadata'].get('ilce','?')} | "
            f"mesafe={s['mesafe']:.3f}"
        )

    return {
        "sonuclar":          sonuclar,
        "ozellik_alani":     ozellik,
        "ozellik_basarisiz": o_basarisiz,
        "konum_basarisiz":   k_basarisiz,
        "konum":             ilce_semt,
        "sehir":             mesajdan_sehir,  # sadece bu mesajda tespit edilen
    }