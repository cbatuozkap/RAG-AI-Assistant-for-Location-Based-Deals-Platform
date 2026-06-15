""" prepare_data.py
Ham JSON verisini RAG'a hazır formata dönüştürür.
Çıktı: data/processed/rag_hazir_veri.json
"""

import json
import os
import re
import pandas as pd
from pathlib import Path

from config.settings import RAW_DATA_PATH, PROCESSED_DATA_PATH
from config.constants import OZELLIK_ETIKETLERI, FILTRE_ALANLARI
from src.utils.logger import get_logger

logger = get_logger(__name__)


# ── Dosya yükleme 

def safe_load(filename: str) -> pd.DataFrame:
    filepath = Path(RAW_DATA_PATH) / f"{filename}.json"
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data if isinstance(data, list) else [data])


def id_standartlastir(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["id", "place_id"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    return df

def turkce_title(metin: str) -> str:
    """Türkçe karakterleri bozmadan Title Case yapar (ı->I, i->İ karmaşasını önler)."""
    if not metin or not isinstance(metin, str):
        return "Bilinmiyor"
    kelimeler = metin.split()
    sonuc = []
    for k in kelimeler:
        if not k: continue
        ilk = k[0]
        kalan = k[1:]
        if ilk == 'i': ilk = 'İ'
        elif ilk == 'ı': ilk = 'I'
        else: ilk = ilk.upper()
        
        kalan = kalan.replace('İ', 'i').replace('I', 'ı').lower()
        sonuc.append(ilk + kalan)
    return " ".join(sonuc)


def adresi_parse_et(adres: str, uzun_adres: str = "") -> dict:
    sonuc = {"sehir": "Bilinmiyor", "ilce": "Bilinmiyor", "semt": "Bilinmiyor"}

    if not adres or not isinstance(adres, str): adres = ""
    if not uzun_adres or not isinstance(uzun_adres, str): uzun_adres = ""

    regex_pattern = r"(\d{5})\s+([^/]+)/([^,]+)"

    # ── FORMAT 1: long_address ──────────
    if uzun_adres:
        slash_match = re.search(regex_pattern, uzun_adres)
        if slash_match:
            sonuc["ilce"]  = turkce_title(slash_match.group(2).strip())
            sonuc["sehir"] = turkce_title(slash_match.group(3).replace(", Türkiye", "").strip())

    # ── FORMAT 2: short_address ────────
    if sonuc["ilce"] == "Bilinmiyor" and adres:
        slash_match = re.search(regex_pattern, adres)
        if slash_match:
            sonuc["ilce"]  = turkce_title(slash_match.group(2).strip())
            sonuc["sehir"] = turkce_title(slash_match.group(3).replace(", Türkiye", "").strip())

    # ── FORMAT 3: "Muratpaşa, Antalya, 07160" ────────────────
    if sonuc["ilce"] == "Bilinmiyor" and adres:
        parca_match = re.search(r"([^,]+),\s*([^,]+),\s*\d{5}", adres)
        if parca_match:
            sonuc["ilce"]  = turkce_title(parca_match.group(1).strip())
            sonuc["sehir"] = turkce_title(parca_match.group(2).strip())

    # ── FORMAT 4: Virgüllü konum listesi ─────────────────────
    if sonuc["ilce"] == "Bilinmiyor":
        for kaynak in [uzun_adres, adres]:
            if not kaynak: continue
            parcalar = [p.strip() for p in kaynak.split(",")]
            konum_adaylari = [
                p for p in parcalar
                if p
                and not re.search(r"\b(cd|sk|cad|sok|blv|no|apt|kat|mah|mahallesi|sit|d\.)\b", p, re.IGNORECASE)
                and not re.match(r"^\d", p)
            ]
            if len(konum_adaylari) >= 3:
                sonuc["ilce"]  = turkce_title(konum_adaylari[-2])
                sonuc["sehir"] = turkce_title(konum_adaylari[-1])
                break
            elif len(konum_adaylari) == 2:
                sonuc["semt"] = turkce_title(konum_adaylari[0])
                sonuc["ilce"] = turkce_title(konum_adaylari[1])
                break
            elif len(konum_adaylari) == 1:
                sonuc["ilce"] = turkce_title(konum_adaylari[0])
                break

    # SEMT:    
    for kaynak in [adres, uzun_adres]:
        if not kaynak: continue
        ilk = kaynak.split(",")[0].strip()
        if (
            ilk
            and not re.search(r"\b(cd|sk|cad|sok|blv|no|apt|kat)\b", ilk, re.IGNORECASE)
            and not re.match(r"^\d", ilk)
            and turkce_title(ilk) != sonuc["ilce"]
        ):
            sonuc["semt"] = turkce_title(ilk)
            break

    return sonuc


#  Adres parse 
def konum_metni_olustur(semt, ilce, sehir, adres_str) -> str:
    parcalar = [p for p in [semt, ilce, sehir] if p != "Bilinmiyor"]
    return ", ".join(parcalar) if parcalar else (adres_str or "Konum bilgisi yok.")


#  Özellik işleme 

def ozellik_metni_olustur(options_row: dict) -> str:
    if not options_row:
        return "Özellik bilgisi yok."
    aktif = [
        etiket
        for alan, etiket in OZELLIK_ETIKETLERI.items()
        if options_row.get(alan) is True
    ]
    return ", ".join(aktif) if aktif else "Özellik bilgisi yok."


def ozellik_metadata_olustur(options_row: dict) -> dict:
    """
    ChromaDB where filtresi için boolean metadata oluşturur.
    options_row boşsa hiçbir alan yazılmaz.
    """
    if not options_row:
        return {}
    return {
        alan: (options_row.get(alan) is True)
        for alan in FILTRE_ALANLARI
    }


# Kayıt oluşturucular 

def mekan_kaydi_olustur(
    mekan, adres_bilgi: dict, ozellik_metni: str,
    ozellik_metadata: dict, menu_listesi: str
) -> dict:
    mekan_id  = mekan["id"]
    mekan_adi = str(mekan["name"]).strip()
    konsept   = str(mekan["description"]).strip() if pd.notnull(mekan.get("description")) else ""
    adres_str = str(mekan.get("short_address", ""))

    sehir = adres_bilgi["sehir"]
    ilce  = adres_bilgi["ilce"]
    semt  = adres_bilgi["semt"]
    konum = konum_metni_olustur(semt, ilce, sehir, adres_str)

    page_content = (
        f"Mekan: {mekan_adi}. "
        f"Konsept: {konsept}. "
        f"Konum: {konum}. "
        f"Özellikler: {ozellik_metni}. "
        f"Menü: {menu_listesi}"
    )

    rating = mekan.get("rating")
    metadata = {
        "kayit_turu":  "mekan",
        "mekan_id":    mekan_id,
        "mekan_adi":   mekan_adi,
        "sehir":       sehir,
        "ilce":        ilce,
        "semt":        semt,
        "tam_adres":   adres_str,
        "mekan_puani": float(rating) if pd.notnull(rating) else 0.0,
    }
    metadata.update(ozellik_metadata)

    return {
        "id":           f"mekan_{mekan_id}",
        "page_content": page_content,
        "metadata":     metadata,
    }


def urun_kaydi_olustur(
    urun, mekan, adres_bilgi: dict,
    ozellik_metni: str, ozellik_metadata: dict
) -> dict:
    urun_id   = urun["id"]
    mekan_id  = mekan["id"]
    mekan_adi = str(mekan["name"]).strip()
    urun_adi  = str(urun["name"]).strip()
    adres_str = str(mekan.get("short_address", ""))

    aciklama = str(urun.get("description", "")).strip()
    if not aciklama or aciklama.lower() == urun_adi.lower() or aciklama == "nan":
        aciklama = ""

    fiyat = urun.get("price")
    fiyat_metni = f"{int(fiyat)}₺" if pd.notnull(fiyat) else "Fiyat bilgisi yok"

    sehir = adres_bilgi["sehir"]
    ilce  = adres_bilgi["ilce"]
    semt  = adres_bilgi["semt"]
    konum = konum_metni_olustur(semt, ilce, sehir, adres_str)

    page_content = (
        f"Ürün: {urun_adi}. "
        + (f"Açıklama: {aciklama}. " if aciklama else "")
        + f"Fiyat: {fiyat_metni}. "
        f"Mekan: {mekan_adi}. "
        f"Konum: {konum}. "
        f"Mekan Özellikleri: {ozellik_metni}."
    )

    rating = mekan.get("rating")
    metadata = {
        "kayit_turu":  "urun",
        "urun_id":     urun_id,
        "urun_adi":    urun_adi,
        "fiyat":       float(fiyat) if pd.notnull(fiyat) else 0.0,
        "mekan_id":    mekan_id,
        "mekan_adi":   mekan_adi,
        "sehir":       sehir,
        "ilce":        ilce,
        "semt":        semt,
        "tam_adres":   adres_str,
        "mekan_puani": float(rating) if pd.notnull(rating) else 0.0,
    }
    metadata.update(ozellik_metadata)

    return {
        "id":           f"urun_{urun_id}",
        "page_content": page_content,
        "metadata":     metadata,
    }


# Ana pipeline 

def pipeline_calistir() -> list:
    logger.info("Veriler yükleniyor...")
    df_places   = id_standartlastir(safe_load("places"))
    df_products = id_standartlastir(safe_load("products"))
    df_options  = id_standartlastir(safe_load("place_options"))
    df_address  = id_standartlastir(safe_load("place_addresses"))
    logger.info(f"{len(df_places)} mekan, {len(df_products)} ürün yüklendi.")

    # Sadece aktif ürünler ve gerçek veriler
    df_aktif = df_products[
        (df_products["active"] == True) &
        (df_products["price"] > 0) &
        (~df_products["name"].str.lower().str.contains("test", na=False))
    ].copy()
    logger.info(f"Aktif/geçerli ürün: {len(df_aktif)} / {len(df_products)}")

    adres_map   = df_address.set_index("place_id").to_dict("index")
    options_map = df_options.set_index("place_id").to_dict("index")
    urunler_map = df_aktif.groupby("place_id")

    eslesme = sum(1 for pid in df_places["id"] if pid in options_map)
    logger.info(f"Options eşleşen mekan: {eslesme} / {len(df_places)}")

    logger.info("RAG veri seti oluşturuluyor...")
    rag_verileri = []
    mekan_sayac = urun_sayac = 0

    for _, mekan in df_places.iterrows():
        mekan_id = mekan["id"]

        adres_dict  = adres_map.get(mekan_id, {})
        adres_str      = adres_dict.get("short_address", "")
        uzun_adres_str = adres_dict.get("long_address", "")
        adres_bilgi    = adresi_parse_et(adres_str, uzun_adres_str)

        options_row      = options_map.get(mekan_id, {})
        ozellik_metni    = ozellik_metni_olustur(options_row)
        ozellik_metadata = ozellik_metadata_olustur(options_row)

        mekan_urunleri = (
            urunler_map.get_group(mekan_id)
            if mekan_id in urunler_map.groups
            else pd.DataFrame()
        )

        menu_listesi = (
            ", ".join(mekan_urunleri["name"].astype(str).str.strip().tolist())
            if not mekan_urunleri.empty else "Menü bilgisi yok."
        )

        mekan = mekan.copy()
        mekan["short_address"] = adres_str

        rag_verileri.append(
            mekan_kaydi_olustur(mekan, adres_bilgi, ozellik_metni, ozellik_metadata, menu_listesi)
        )
        mekan_sayac += 1

        for _, urun in mekan_urunleri.iterrows():
            rag_verileri.append(
                urun_kaydi_olustur(urun, mekan, adres_bilgi, ozellik_metni, ozellik_metadata)
            )
            urun_sayac += 1

    # Kaydet
    PROCESSED_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PROCESSED_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(rag_verileri, f, ensure_ascii=False, indent=2)

    logger.info(f"Tamamlandı — Mekan: {mekan_sayac}, Ürün: {urun_sayac}, Toplam: {len(rag_verileri)}")
    return rag_verileri


if __name__ == "__main__":
    pipeline_calistir()


