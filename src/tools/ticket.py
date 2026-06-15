"""
ticket.py
Destek talebi oluşturmak için harici API entegrasyonu.
"""
import requests
from config.settings import TICKET_API_KEY
from src.utils.logger import get_logger

logger = get_logger(__name__)

def destek_bileti_olustur(baslik: str, icerik: str) -> dict:
    url = "https://apiv2.yaka.la/api/support/tickets"
    params = {"accessKey": TICKET_API_KEY}
    headers = {
        "Content-Type": "application/ld+json",
        "accept": "application/ld+json"
    }
    payload = {
        "subject": baslik,
        "content": icerik,
        "application": "yakala"
    }

    try:
        response = requests.post(url, params=params, json=payload, headers=headers)
        return {
            "basarili": response.status_code in [200, 201], 
            "kod": response.status_code, 
            "mesaj": response.text
        }
    except Exception as e:
        logger.error(f"Ticket API Bağlantı Hatası: {e}")
        return {"basarili": False, "hata": str(e)}