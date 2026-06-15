# RAG-AI-Assistant-for-Location-Based-Deals-Platform

Yakalamaç uygulaması için RAG tabanlı yemek asistanı.

## Kurulum

```bash
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
cp .env.example .env  # .env dosyasını düzenle
```

## Kullanım

```bash
# İlk kurulum - ChromaDB index oluştur
python scripts/build_index.py

# Asistanı başlat
python src/assistant/responder.py
```
