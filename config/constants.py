"""
Sabitler: etiketler, tetikleyiciler, filtre alanları.
Yeni özellik eklenince sadece burası güncellenir.
"""

# ── place_options - Türkçe etiket (page_content için) ────────
OZELLIK_ETIKETLERI: dict[str, str] = {
    "allows_dogs":                "köpek dostu",
    "curbside_pickup":            "araç yanı teslim",
    "delivery":                   "paket servis",
    "dine_in":                    "restoranda yemek",
    "good_for_children":          "çocuklara uygun",
    "good_for_groups":            "grup için uygun",
    "good_for_watching_sports":   "spor izlemeye uygun",
    "live_music":                 "canlı müzik",
    "takeout":                    "gel al",
    "menu_for_children":          "çocuk menüsü",
    "serves_vegetarian_food":     "vejetaryen seçenek",
    "outdoor_seating":            "dış mekan oturma",
    "serves_wine":                "şarap servisi",
    "reservable":                 "rezervasyon",
    "serves_lunch":               "öğle yemeği",
    "restroom":                   "tuvalet",
    "serves_dinner":              "akşam yemeği",
    "serves_desserts":            "tatlı servis",
    "serves_coffee":              "kahve servisi",
    "serves_cocktails":           "kokteyl servisi",
    "serves_brunch":              "brunch",
    "serves_breakfast":           "kahvaltı servisi",
    "serves_beer":                "bira servisi",
    "suitable_for_disabled_citizens": "engelli erişimi",
    "suitable_for_under18":       "18 yaş altına uygun",
}

#  ChromaDB where filtresi için boolean alanlar 
FILTRE_ALANLARI: list[str] = [
    "allows_dogs", "delivery", "dine_in", "good_for_children",
    "good_for_groups", "live_music", "takeout", "serves_vegetarian_food",
    "outdoor_seating", "reservable", "serves_lunch", "serves_dinner",
    "serves_desserts", "serves_coffee", "serves_breakfast", "serves_brunch",
    "suitable_for_disabled_citizens",
]

#  Kullanıcı mesajı  ChromaDB metadata alanı 
OZELLIK_TETIKLEYICILER: dict[str, str] = {
    "vejetaryen":     "serves_vegetarian_food",
    "vejeteryan":     "serves_vegetarian_food",
    "vegan":          "serves_vegetarian_food",
    "köpek":          "allows_dogs",
    "evcil hayvan":   "allows_dogs",
    "çocuk":          "good_for_children",
    "aile":           "good_for_children",
    "dış mekan":      "outdoor_seating",
    "bahçe":          "outdoor_seating",
    "teras":          "outdoor_seating",
    "açık hava":      "outdoor_seating",
    "paket":          "delivery",
    "eve teslim":     "delivery",
    "gel al":         "takeout",
    "rezervasyon":    "reservable",
    "kahvaltı":       "serves_breakfast",
    "brunch":         "serves_brunch",
    "canlı müzik":    "live_music",
    "engelli":        "suitable_for_disabled_citizens",
    "grup":           "good_for_groups",
    "kalabalık":      "good_for_groups",
}

#  LLM'e göndereceğimiz uzun ad 
OZELLIK_ADI_MAP: dict[str, str] = {
    "allows_dogs":                "köpek dostu",
    "serves_vegetarian_food":     "vejetaryen seçenek sunan",
    "outdoor_seating":            "dış mekan oturma alanı olan",
    "good_for_children":          "çocuklara uygun",
    "serves_breakfast":           "kahvaltı sunan",
    "serves_brunch":              "brunch sunan",
    "live_music":                 "canlı müzik olan",
    "good_for_groups":            "grup için uygun",
    "suitable_for_disabled_citizens": "engelli erişimi olan",
    "delivery":                   "paket servis yapan",
    "reservable":                 "rezervasyon kabul eden",
}

OZELLIK_ETIKET_MAP: dict[str, str] = {
    "allows_dogs":                "köpek dostu",
    "good_for_children":          "çocuklara uygun",
    "outdoor_seating":            "dış mekan",
    "serves_vegetarian_food":     "vejetaryen seçenek",
    "serves_breakfast":           "kahvaltı",
    "serves_brunch":              "brunch",
    "delivery":                   "paket servis",
    "live_music":                 "canlı müzik",
    "reservable":                 "rezervasyon",
    "good_for_groups":            "grup için uygun",
    "suitable_for_disabled_citizens": "engelli erişimi",
}

#  Devam sorgusu tetikleyicileri 
DEVAM_SORGULARI: list[str] = [
    "başka ne önerirsin", "başka seçenek", "başka bir yer", "başka yer",
    "farklı bir yer", "farklı yer", "başka ne var", "başka önerin",
    "başkası", "farklısı", "alternatif", "diğer seçenek",
    "başka mekan", "farklı mekan", "ne var başka",
    "daha ucuz", "biraz ucuz", "daha uygun", "daha ekonomik",
    "ucuz bir şey", "uygun fiyat", "daha az", "bütçeme uygun",
]

KONUM_KARA_LISTE: set[str] = {
    "a", "b", "an", "en", "de", "da", "ve", "ya", "ki",
}

#  Hal ekleri (konum tespiti için) 
HAL_EKLERI: list[str] = [
    "'ta", "'te", "'da", "'de", "'nda", "'nde", "'ya", "'ye",
    "'dan", "'den", "'tan", "'ten", "'ın", "'in", "'un", "'ün",
    "'a", "'e", "'ı", "'i", "'u", "'ü",
    "ta", "te", "da", "de", "nda", "nde", "nta", "nte",
    "ya", "ye", "na", "ne", "dan", "den", "tan", "ten",
    "ın", "in", "un", "ün", "a", "e", "ı", "i", "u", "ü",
]
