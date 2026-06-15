"""
app.py
Bizce Yemek Asistanı - Streamlit Arayüzü
"""
import streamlit as st

# Proje modülleri
from src.assistant.responder import asistan_yanit_ver
from src.session.session_manager import session_olustur, session_getir, session_sifirla
from config.settings import ASISTAN_ADI

#  Sayfa Yapılandırması 
st.set_page_config(
    page_title=ASISTAN_ADI, 
    page_icon="logo.png",  
    layout="centered"
)


col1, col2 = st.columns([1, 5])

with col1:
    st.image("logo.png", width=90) 

with col2:
    st.title(ASISTAN_ADI)

st.markdown("""
    ###  İzmir'in Lezzet Haritası Parmaklarınızın Ucunda!
    En iyi mekanları keşfedin, güncel menüleri inceleyin veya herhangi bir sorunda anında **destek talebi** oluşturun. 
    
    *Asistanın hızını ve zekasını test etmek için hemen aşağıya bir soru bırakın!* 👇
""")
st.divider()

# ── Session State (Durum) Yönetimi ────────────────────────────────
if "session_id" not in st.session_state:
    yeni_session = session_olustur()
    st.session_state.session_id = yeni_session["session_id"]

# Arka plandan aktif session sözlüğünü çekiyoruz
aktif_session = session_getir(st.session_state.session_id)

# Eğer timeout olduysa yeni session başlat
if aktif_session is None:
    yeni_session = session_olustur()
    st.session_state.session_id = yeni_session["session_id"]
    aktif_session = yeni_session

#  Sidebar
with st.sidebar:
    st.header("⚙️ Kontroller")
    if st.button("🧹 Sohbeti Temizle"):
        session_sifirla(st.session_state.session_id)
        st.rerun()
        
    st.divider()
    st.subheader("📊 Canlı Durum")
    st.write(f"📍 **Konum:** {aktif_session.get('son_konum') or 'Tespit edilmedi'}")
    st.write(f"🌆 **Şehir:** {aktif_session.get('son_sehir') or 'İzmir'}")
    st.write(f"🍔 **Kategori:** {aktif_session.get('son_kategori') or '-'}")
    
    # Ticket aşamasındaysa kullanıcıya bilgi ver
    ticket_adim = aktif_session.get("ticket_adimi", 0)
    if ticket_adim > 0:
        st.info(f"🎫 Destek Talebi Oluşturuluyor (Adım {ticket_adim})")

# ── Sohbet Akışı ──────────────────────────────────────────────────
# Geçmiş mesajları ekrana bas
for mesaj in aktif_session.get("sohbet_gecmisi", []):
    role = "user" if mesaj["role"] == "user" else "assistant"
    with st.chat_message(role):
        st.markdown(mesaj["parts"][0])

# Yeni kullanıcı girişi
kullanici_mesaji = st.chat_input("Nerede ne yiyelim?")

if kullanici_mesaji:
    # Kullanıcı mesajını ekrana bas
    with st.chat_message("user"):
        st.markdown(kullanici_mesaji)
        
    # Asistan yanıtını üret
    with st.chat_message("assistant"):
        with st.spinner("İşleniyor..."):
            try:
                # Ana asistan mantığını çağır
                yanit = asistan_yanit_ver(kullanici_mesaji, aktif_session)
                st.markdown(yanit)
            except Exception as e:
                st.error(f"Bir hata oluştu: {str(e)}")
    
    st.rerun()