""" responder.py
asistanın ana mantığı.
"""

import google.generativeai as genai

from config.settings import GEMINI_API_KEY, GEMINI_MODEL, ASISTAN_ADI, ARAMA_SONUC_SAYISI
from config.constants import OZELLIK_ADI_MAP, OZELLIK_ETIKET_MAP
from src.assistant.prompts import BAGLAM_YANIT_PROMPT, SOHBET_YANIT_PROMPT
from src.assistant.classifier import mesaj_siniflandir, devam_sorgusu_mu, kategori_tespit_et
from src.search.semantic_search import semantik_ara
from src.search.filters import konum_tespit_et, sehir_tespit_et
from src.session.session_manager import (
    session_olustur, session_guncelle,
    session_sifirla, session_sil, aktif_session_sayisi,
)
from src.utils.logger import get_logger
from src.tools.ticket import destek_bileti_olustur

logger = get_logger(__name__)
genai.configure(api_key=GEMINI_API_KEY)
_llm = genai.GenerativeModel(GEMINI_MODEL)


# Yardımcılar 

def mekan_ozelliklerini_formatla(meta: dict) -> str:
    aktif = [etiket for alan, etiket in OZELLIK_ETIKET_MAP.items() if meta.get(alan) is True]
    return ", ".join(aktif) if aktif else "belirtilmemiş"


def devam_sorgusunu_zenginlestir(kullanici_mesaji: str, session: dict) -> str:
    konum    = session.get("son_konum")
    kategori = session.get("son_kategori")
    if konum and kategori:
        return f"{konum} {kategori}"
    elif konum:
        return f"{konum} yemek"
    elif kategori:
        return kategori
    return kullanici_mesaji


# Yanıt üretme 

def sohbet_yaniti_uret(kullanici_mesaji: str, sohbet_gecmisi: list) -> str:
    chat = _llm.start_chat(history=sohbet_gecmisi)
    return chat.send_message(
        SOHBET_YANIT_PROMPT.format(asistan_adi=ASISTAN_ADI, mesaj=kullanici_mesaji)
    ).text

def ticket_akisini_yonet(kullanici_mesaji: str, session: dict) -> str:
    adim = session.get("ticket_adimi", 0)
    mesaj_lower = kullanici_mesaji.lower()
    
    # 1. HER ADIMDA GEÇERLİ İPTAL KONTROLÜ
    iptal_kelimeleri = ["iptal", "vazgeç", "vazgectim", "kapat", "boşver", "bosver", "hayır", "hayir"]
    if any(kelime in mesaj_lower for kelime in iptal_kelimeleri):
        # İşlemi sıfırla ve asistanı normal sohbete döndür
        session["ticket_adimi"] = 0
        session["ticket_baslik"] = None
        session["ticket_icerik"] = None
        yanit = "Destek talebi oluşturma işlemi iptal edildi. Yemek aramaya veya sohbete kaldığımız yerden devam edebiliriz. Ne yemek istersin?"
        session_guncelle(session, kullanici_mesaji, yanit)
        return yanit

    # 2. ADIM: BAŞLIK ALINDI, İÇERİK BEKLENİYOR
    if adim == 1:
        session["ticket_baslik"] = kullanici_mesaji
        session["ticket_adimi"] = 2
        yanit = "Başlık alındı. Lütfen şimdi sorununuzun detaylarını (içeriği) yazın."
        session_guncelle(session, kullanici_mesaji, yanit)
        return yanit
        
    # 3. ADIM: İÇERİK ALINDI, ONAY BEKLENİYOR
    elif adim == 2:
        session["ticket_icerik"] = kullanici_mesaji
        session["ticket_adimi"] = 3
        baslik = session["ticket_baslik"]
        
        yanit = (
            f"Destek talebinizi şu şekilde oluşturdum:\n"
            f"📌 Başlık: {baslik}\n"
            f"📝 İçerik: {kullanici_mesaji}\n\n"
            f"Bu talebi teknik ekibe iletmemi onaylıyor musunuz? (Evet / Hayır / İptal)"
        )
        session_guncelle(session, kullanici_mesaji, yanit)
        return yanit
        
    # 4. ADIM: ONAY GELDİ, API'YE GÖNDERİLİYOR
    elif adim == 3:
        onay_kelimeleri = ["evet", "onay", "gönder", "yolla", "tabii", "olur", "ilet"]
        
        if any(kelime in mesaj_lower for kelime in onay_kelimeleri):
            baslik = session.get("ticket_baslik", "Başlıksız")
            icerik = session.get("ticket_icerik", "İçeriksiz")
            
            # API'yi tetikliyoruz
            sonuc = destek_bileti_olustur(baslik, icerik)
            
            if sonuc.get("basarili"):
                prompt = f"Sen '{ASISTAN_ADI}' asistanısın. Kullanıcının '{baslik}' konulu destek talebi başarıyla iletildi. Rahatlatıcı ve kısa bir bilgi ver, ardından yemek aramaya veya sohbete geri dönebileceğimizi hatırlat."
            else:
                prompt = f"Sen '{ASISTAN_ADI}' asistanısın. Destek talebi iletilirken hata oluştu. Özür dileyip normal sohbete dön."
                
            final_yanit = _llm.generate_content(prompt).text
            
            # İşlem bitince state'leri sıfırlıyoruz
            session["ticket_adimi"] = 0
            session["ticket_baslik"] = None
            session["ticket_icerik"] = None
            
            session_guncelle(session, kullanici_mesaji, final_yanit)
            return final_yanit
        else:
            # Kullanıcı "evet" veya "hayır/iptal" demediyse:
            yanit = "Tam anlayamadım. Talebi iletmek için 'Evet', işlemi sonlandırmak için 'İptal' yazabilirsiniz."
            session_guncelle(session, kullanici_mesaji, yanit)
            return yanit

def baglamli_yanit_uret(
    kullanici_mesaji: str,
    arama_sonucu: dict,
    sohbet_gecmisi: list,
    haric_mekan_idler: set | None = None,
) -> str:
    sonuclar          = arama_sonucu.get("sonuclar", [])
    ozellik_alani     = arama_sonucu.get("ozellik_alani")
    ozellik_basarisiz = arama_sonucu.get("ozellik_basarisiz", False)
    konum_basarisiz   = arama_sonucu.get("konum_basarisiz", False)
    aranan_konum      = arama_sonucu.get("konum")

    if ozellik_basarisiz and not sonuclar:
        ozellik_adi = OZELLIK_ADI_MAP.get(ozellik_alani, ozellik_alani)
        return (
            f"Üzgünüm, veritabanımızda şu an {ozellik_adi} mekan bilgisi bulunmuyor. "
            f"Farklı bir kriter deneyelim mi?"
        )

    if haric_mekan_idler:
        sonuclar = [s for s in sonuclar if s["metadata"].get("mekan_id") not in haric_mekan_idler]

    if not sonuclar:
        return "Üzgünüm, bu kriterlere uygun başka bir yer bulamadım. Farklı bir şey deneyelim mi?"

    ozellik_istendi = ozellik_alani is not None
    baglam_parcalari = []

    for i, s in enumerate(sonuclar[:10]):
        meta       = s["metadata"]
        icerik     = s.get("icerik", "")
        tur        = meta.get("kayit_turu", "")
        ozellikler = mekan_ozelliklerini_formatla(meta) if ozellik_istendi else None

        if tur == "mekan":
            parca = (
                f"[Mekan {i+1}]\n"
                f"Ad: {meta.get('mekan_adi','?')}\n"
                f"Menü içeriği: {icerik}\n"
                f"Konum: {meta.get('semt','')}, {meta.get('ilce','')}\n"
                f"Adres: {meta.get('tam_adres','?')}\n"
                f"Puan: {meta.get('mekan_puani',0)}"
                + (f"\nÖzellikler: {ozellikler}" if ozellikler else "")
            )
        else:
            parca = (
                f"[Ürün {i+1}]\n"
                f"Ürün: {meta.get('urun_adi','?')}\n"
                f"Fiyat: {int(meta.get('fiyat',0))}₺\n"
                f"Mekan: {meta.get('mekan_adi','?')}\n"
                f"Menü içeriği: {icerik}\n"
                f"Konum: {meta.get('semt','')}, {meta.get('ilce','')}\n"
                f"Adres: {meta.get('tam_adres','?')}\n"
                f"Puan: {meta.get('mekan_puani',0)}"
                + (f"\nMekan Özellikleri: {ozellikler}" if ozellikler else "")
            )
        baglam_parcalari.append(parca)

    baglam = "\n\n".join(baglam_parcalari)

    if konum_basarisiz and aranan_konum:
        bulunan = f"{sonuclar[0]['metadata'].get('ilce','')}, {sonuclar[0]['metadata'].get('sehir','')}"
        baglam += (
            f"\n\n[SİSTEM NOTU: '{aranan_konum}' bölgesinde uygun sonuç bulunamadı. "
            f"Alternatif olarak '{bulunan}' bölgesinden sonuçlar getirildi. "
            f"Kullanıcıya bunu açıkça belirt.]"
        )

    gecmis_ozet = "\n".join(f"{m['role']}: {m['parts'][0]}" for m in sohbet_gecmisi[-4:])
    prompt = BAGLAM_YANIT_PROMPT.format(
        asistan_adi=ASISTAN_ADI,
        gecmis=gecmis_ozet or "Yok",
        mesaj=kullanici_mesaji,
        baglam=baglam,
    )
    return _llm.generate_content(prompt).text


#  Ana fonksiyon 

def asistan_yanit_ver(kullanici_mesaji: str, session: dict) -> str:

    if session.get("ticket_adimi", 0) > 0:
        return ticket_akisini_yonet(kullanici_mesaji, session)

    sohbet_gecmisi = session.get("sohbet_gecmisi", [])
    karar = mesaj_siniflandir(kullanici_mesaji, sohbet_gecmisi)

    if karar == "DESTEK":
        session["ticket_adimi"] = 1
        yanit = "Tabii, size yardımcı olabilmemiz için lütfen önce destek talebinizin başlığını (kısaca konusunu) yazın."
        session_guncelle(session, kullanici_mesaji, yanit)
        return yanit
    
    if karar == "SOHBET":
        yanit = sohbet_yaniti_uret(kullanici_mesaji, sohbet_gecmisi)
        session_guncelle(session, kullanici_mesaji, yanit)
        return yanit

    is_devam = devam_sorgusu_mu(kullanici_mesaji)

    # Devam sorgusunda yeni konum/şehir varsa güncelle
    if is_devam:
        yeni_konum = konum_tespit_et(kullanici_mesaji)
        yeni_sehir = sehir_tespit_et(kullanici_mesaji)
        if yeni_konum:
            session["son_konum"] = yeni_konum
        if yeni_sehir:
            session["son_sehir"] = yeni_sehir

    arama_sorgusu = devam_sorgusunu_zenginlestir(kullanici_mesaji, session) if is_devam else kullanici_mesaji
    haric_idler   = session.get("onerilmis_mekan_idler", set()) if is_devam else set()
    dinamik_limit = ARAMA_SONUC_SAYISI + len(haric_idler) * 3 if is_devam else ARAMA_SONUC_SAYISI

    arama_sonucu = semantik_ara(
        kullanici_mesaji=arama_sorgusu,
        sohbet_gecmisi=sohbet_gecmisi,
        arama_limiti=dinamik_limit,
        sabit_sehir=session.get("son_sehir"),
    )

    yanit = baglamli_yanit_uret(
        kullanici_mesaji=kullanici_mesaji,
        arama_sonucu=arama_sonucu,
        sohbet_gecmisi=sohbet_gecmisi,
        haric_mekan_idler=haric_idler if is_devam else None,
    )

    kategori = kategori_tespit_et(kullanici_mesaji, sohbet_gecmisi)

    # Yanıtta geçen mekanları hafızaya al
    yanit_kucuk = yanit.lower()
    gosterilen_sonuclar = []
    gorülen_idler = []

    for s in arama_sonucu.get("sonuclar", []):
        mid       = s["metadata"].get("mekan_id")
        mekan_adi = s["metadata"].get("mekan_adi", "")
        if mid and mid not in gorülen_idler and mekan_adi.lower() in yanit_kucuk:
            gorülen_idler.append(mid)
            gosterilen_sonuclar.append(s)

    if not gosterilen_sonuclar and arama_sonucu.get("sonuclar") and not arama_sonucu.get("ozellik_basarisiz"):
        ilk = arama_sonucu["sonuclar"][0]
        gorülen_idler.append(ilk["metadata"].get("mekan_id"))
        gosterilen_sonuclar.append(ilk)

    # Şehir kilidi: sadece kullanıcı konum belirttiyse ve başarılıysa kilitle
    konum_basarisiz  = arama_sonucu.get("konum_basarisiz", False)
    kullanici_konumu = arama_sonucu.get("konum")
    mesajdan_sehir   = arama_sonucu.get("sehir")

    if mesajdan_sehir:
        # Kullanıcı açıkça şehir belirttiyse
        sehir_bilgisi = mesajdan_sehir
    elif kullanici_konumu and not konum_basarisiz and gosterilen_sonuclar:
        # İlçe belirtti ve başarılı → şehri kilitle
        sehir_bilgisi = gosterilen_sonuclar[0]["metadata"].get("sehir")
    else:
        # Konum belirtmedi veya başarısız → eski şehri koru
        sehir_bilgisi = session.get("son_sehir")

    session_guncelle(
        session=session,
        kullanici_mesaji=kullanici_mesaji,
        asistan_yaniti=yanit,
        arama_meta={
            "sonuclar":      gosterilen_sonuclar,
            "konum":         kullanici_konumu,
            "ozellik_alani": arama_sonucu.get("ozellik_alani"),
            "kategori":      kategori,
            "sehir":         sehir_bilgisi,
        },
    )

    return yanit


#  Terminal döngüsü 

def sohbeti_baslat() -> None:
    print("=" * 55)
    print(f"🍽️  {ASISTAN_ADI}'na Hoş Geldiniz!")
    print("=" * 55)
    print("💬 Mekan, yemek veya menü hakkında soru sorabilirsiniz.")
    print("🧹 Sohbeti sıfırlamak için: 'temizle'")
    print("📊 Debug için: 'durum'")
    print("👋 Çıkmak için: 'çıkış'")
    print("-" * 55)

    session = session_olustur()
    print(f"🔑 Session: {session['session_id'][:8]}...")

    while True:
        try:
            kullanici_mesaji = input("\nSiz: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Görüşürüz!")
            session_sil(session["session_id"])
            break

        if not kullanici_mesaji:
            continue

        if kullanici_mesaji.lower() in ["çıkış", "cikis", "exit", "bitir", "quit"]:
            print("👋 Görüşürüz!")
            session_sil(session["session_id"])
            break

        if kullanici_mesaji.lower() in ["temizle", "sıfırla", "resetle"]:
            session_sifirla(session["session_id"])
            print("🧹 Sohbet geçmişi ve hafıza temizlendi.")
            continue

        if kullanici_mesaji.lower() == "durum":
            print(f"   Session     : {session['session_id'][:8]}...")
            print(f"   Mesaj sayısı: {len(session['sohbet_gecmisi'])}")
            print(f"   Son konum   : {session.get('son_konum') or 'Yok'}")
            print(f"   Son şehir   : {session.get('son_sehir') or 'Yok'}")
            print(f"   Son kategori: {session.get('son_kategori') or 'Yok'}")
            print(f"   Önerilen    : {len(session.get('onerilmis_mekan_idler', set()))} mekan")
            print(f"   Aktif session: {aktif_session_sayisi()}")
            continue

        try:
            yanit = asistan_yanit_ver(kullanici_mesaji, session)
            print(f"\n🤖 Asistan: {yanit}")
        except Exception as e:
            logger.error(f"Yanıt hatası: {e}")
            print(f"\n⚠️  Hata oluştu: {e}")
            print("Lütfen tekrar deneyin.")


if __name__ == "__main__":
    sohbeti_baslat()