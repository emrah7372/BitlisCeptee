"""
Static seed data definitions for BitlisCepte.

Gerçek Bitlis verileri: mahalleler, kamu binaları, üniversite, hastane,
otogar, ilçeler arası hatlar (Bitlis - Tatvan - Ahlat - Adilcevaz - Güroymak -
Mutki - Hizan), Nemrut, Van Gölü kıyı hatları.

Geography: Bitlis, Turkey (38.40°N, 42.11°E) — plaka kodu 13.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

USERS = [
    {
        "email": "admin@bitliscepte.com",
        "full_name": "Sistem Yöneticisi",
        "role": "admin",
        "password": "Admin123!",
    },
    {
        "email": "user@bitliscepte.com",
        "full_name": "Ahmet Yılmaz",
        "role": "user",
        "password": "User123!",
    },
]

# ---------------------------------------------------------------------------
# Stops — gerçek Bitlis noktaları
# ---------------------------------------------------------------------------

STOPS = [
    # ── Mahalleler (Bitlis merkez) ─────────────────────────────────────────
    # Koordinatlar OpenStreetMap (Nominatim) ile doğrulandı — Nisan 2026.
    {"code": "BTC-NUH", "name": "Nuhiye Mahallesi",       "latitude": 38.4002, "longitude": 42.1075, "is_terminal": False, "is_active": True},
    {"code": "BTC-SRY", "name": "Saray Mahallesi",        "latitude": 38.3923, "longitude": 42.1022, "is_terminal": False, "is_active": True},
    {"code": "BTC-TAS", "name": "Taş Mahallesi",          "latitude": 38.4037, "longitude": 42.1061, "is_terminal": False, "is_active": True},
    {"code": "BTC-GKM", "name": "Gökmeydan Mahallesi",    "latitude": 38.4080, "longitude": 42.1082, "is_terminal": False, "is_active": True},
    {"code": "BTC-BMN", "name": "Beş Minare Mahallesi",   "latitude": 38.4452, "longitude": 42.1418, "is_terminal": False, "is_active": True},
    {"code": "BTC-HRS", "name": "Hersan Mahallesi",       "latitude": 38.3951, "longitude": 42.1069, "is_terminal": False, "is_active": True},
    {"code": "BTC-ALM", "name": "Alemdar Mahallesi",      "latitude": 38.3987, "longitude": 42.1056, "is_terminal": False, "is_active": True},
    {"code": "BTC-8AG", "name": "8 Ağustos Mahallesi",    "latitude": 38.3974, "longitude": 42.1156, "is_terminal": False, "is_active": True},
    {"code": "BTC-ZYD", "name": "Zeydan Mahallesi",       "latitude": 38.4011, "longitude": 42.1049, "is_terminal": False, "is_active": True},
    {"code": "BTC-INU", "name": "İnönü Mahallesi",        "latitude": 38.4017, "longitude": 42.1110, "is_terminal": False, "is_active": True},
    {"code": "BTC-ATA", "name": "Atatürk Mahallesi",      "latitude": 38.4076, "longitude": 42.1089, "is_terminal": False, "is_active": True},
    {"code": "BTC-DDB", "name": "Dideban Mahallesi",      "latitude": 38.3986, "longitude": 42.1105, "is_terminal": False, "is_active": True},
    {"code": "BTC-TKI", "name": "TOKİ Konutları",         "latitude": 38.4738, "longitude": 42.1655, "is_terminal": True,  "is_active": True},

    # ── Sağlık ─────────────────────────────────────────────────────────────
    {"code": "BTC-DVH", "name": "Bitlis Devlet Hastanesi","latitude": 38.4418, "longitude": 42.1403, "is_terminal": True,  "is_active": True},
    {"code": "BTC-EAH", "name": "Eren Üni. Eğitim Araştırma Hastanesi", "latitude": 38.4790, "longitude": 42.1591, "is_terminal": False, "is_active": True},
    {"code": "BTC-ADS", "name": "Ağız ve Diş Sağlığı Merkezi", "latitude": 38.4431, "longitude": 42.1407, "is_terminal": False, "is_active": True},

    # ── Eğitim ─────────────────────────────────────────────────────────────
    {"code": "BTC-BEU", "name": "Bitlis Eren Üniversitesi (Rahva)", "latitude": 38.4814, "longitude": 42.1582, "is_terminal": True,  "is_active": True},
    {"code": "BTC-ADL", "name": "Anadolu Lisesi",         "latitude": 38.4135, "longitude": 42.1189, "is_terminal": False, "is_active": True},
    {"code": "BTC-FEN", "name": "Fen Lisesi",             "latitude": 38.4443, "longitude": 42.1409, "is_terminal": False, "is_active": True},
    {"code": "BTC-MTL", "name": "Mesleki ve Teknik Anadolu Lisesi", "latitude": 38.4073, "longitude": 42.1076, "is_terminal": False, "is_active": True},

    # ── Resmi kurumlar ─────────────────────────────────────────────────────
    {"code": "BTC-VAL", "name": "Bitlis Valiliği",        "latitude": 38.4283, "longitude": 42.1302, "is_terminal": False, "is_active": True},
    {"code": "BTC-BLD", "name": "Bitlis Belediyesi",      "latitude": 38.4262, "longitude": 42.1291, "is_terminal": False, "is_active": True},
    {"code": "BTC-ADY", "name": "Bitlis Adliyesi",        "latitude": 38.4055, "longitude": 42.1059, "is_terminal": False, "is_active": True},
    {"code": "BTC-EMY", "name": "İl Emniyet Müdürlüğü",   "latitude": 38.4730, "longitude": 42.1578, "is_terminal": False, "is_active": True},
    {"code": "BTC-PTT", "name": "PTT Merkez",             "latitude": 38.4013, "longitude": 42.1090, "is_terminal": False, "is_active": True},

    # ── Ticaret / Meydan ───────────────────────────────────────────────────
    # Cumhuriyet Meydanı OSM'de ayrı kayıtlı değil — Adliye/Belediye arası
    # Hüsrev Paşa Mahallesi civarında yer alıyor.
    {"code": "BTC-CMM", "name": "Cumhuriyet Meydanı",     "latitude": 38.4275, "longitude": 42.1295, "is_terminal": False, "is_active": True},
    {"code": "BTC-CRS", "name": "Kapalı Çarşı",           "latitude": 38.4025, "longitude": 42.1085, "is_terminal": False, "is_active": True},
    {"code": "BTC-GZC", "name": "Gazi Caddesi",           "latitude": 38.4040, "longitude": 42.1082, "is_terminal": False, "is_active": True},
    {"code": "BTC-AVM", "name": "Nur AVM",                "latitude": 38.4185, "longitude": 42.1205, "is_terminal": False, "is_active": True},

    # ── Ulaşım ─────────────────────────────────────────────────────────────
    {"code": "BTC-OTG", "name": "Bitlis Şehirlerarası Otogarı", "latitude": 38.3980, "longitude": 42.1048, "is_terminal": True,  "is_active": True},
    {"code": "BTC-MNB", "name": "Rahva Minibüs Durağı",   "latitude": 38.4700, "longitude": 42.1540, "is_terminal": True,  "is_active": True},

    # ── Turistik / Kültür / Park ───────────────────────────────────────────
    {"code": "BTC-KLE", "name": "Bitlis Kalesi",          "latitude": 38.4017, "longitude": 42.1077, "is_terminal": False, "is_active": True},
    {"code": "BTC-ULU", "name": "Ulu Cami",               "latitude": 38.4010, "longitude": 42.1091, "is_terminal": False, "is_active": True},
    {"code": "BTC-SRF", "name": "Şerefiye Külliyesi",     "latitude": 38.3995, "longitude": 42.1072, "is_terminal": False, "is_active": True},
    {"code": "BTC-IHL", "name": "İhlasiye Medresesi",     "latitude": 38.4065, "longitude": 42.1066, "is_terminal": False, "is_active": True},
    {"code": "BTC-KLT", "name": "Bitlis Kültür Merkezi",  "latitude": 38.4290, "longitude": 42.1312, "is_terminal": False, "is_active": True},
    {"code": "BTC-MLP", "name": "15 Temmuz Millet Parkı", "latitude": 38.4268, "longitude": 42.1275, "is_terminal": False, "is_active": True},
    {"code": "BTC-PPK", "name": "Papşin Köprüsü",         "latitude": 38.4110, "longitude": 42.1150, "is_terminal": False, "is_active": True},

    # ── İlçe merkezleri (ilçeler arası hatlar için) ────────────────────────
    {"code": "BTC-TTV", "name": "Tatvan Otogar",          "latitude": 38.4885, "longitude": 42.1885, "is_terminal": True,  "is_active": True},
    {"code": "BTC-TTV-ISK", "name": "Tatvan İskele (Van Gölü)", "latitude": 38.5136, "longitude": 42.2973, "is_terminal": False, "is_active": True},
    {"code": "BTC-AHL", "name": "Ahlat Merkez",           "latitude": 38.7547, "longitude": 42.4833, "is_terminal": True,  "is_active": True},
    {"code": "BTC-AHL-SMM", "name": "Ahlat Selçuklu Mezarlığı", "latitude": 38.7421, "longitude": 42.4580, "is_terminal": False, "is_active": True},
    {"code": "BTC-ADC", "name": "Adilcevaz Merkez",       "latitude": 38.8043, "longitude": 42.7346, "is_terminal": True,  "is_active": True},
    {"code": "BTC-GRY", "name": "Güroymak Merkez",        "latitude": 38.5742, "longitude": 42.0253, "is_terminal": True,  "is_active": True},
    {"code": "BTC-MTK", "name": "Mutki Merkez",           "latitude": 38.4090, "longitude": 41.9219, "is_terminal": True,  "is_active": True},
    {"code": "BTC-HZN", "name": "Hizan Merkez",           "latitude": 38.2250, "longitude": 42.4263, "is_terminal": True,  "is_active": True},
    {"code": "BTC-NMR", "name": "Nemrut Krater Gölü",     "latitude": 38.6478, "longitude": 42.2325, "is_terminal": True,  "is_active": True},
]

# ---------------------------------------------------------------------------
# Lines — Bitlis şehir içi + ilçeler arası
# ---------------------------------------------------------------------------

LINES = [
    # ── Şehir içi hatlar ────────────────────────────────────────────────────
    {
        "code": "H1",
        "name": "Hastane — TOKİ",
        "origin_label": "Bitlis Devlet Hastanesi",
        "destination_label": "TOKİ Konutları",
        "line_type_code": "city",
        "color_hex": "#1E88E5",  # Van Gölü mavisi
        "is_active": True,
        "stops": [
            ("BTC-DVH",    0,   0),
            ("BTC-AVM",  400,  90),
            ("BTC-FEN",  700, 160),
            ("BTC-ADS",  950, 220),
            ("BTC-ADY", 1200, 280),
            ("BTC-CMM", 1450, 340),
            ("BTC-GZC", 1700, 400),
            ("BTC-INU", 2000, 470),
            ("BTC-GKM", 2400, 560),
            ("BTC-TKI", 3100, 720),
        ],
    },
    {
        "code": "H2",
        "name": "Üniversite — Otogar (Rahva Ekspres)",
        "origin_label": "Bitlis Eren Üniversitesi",
        "destination_label": "Bitlis Şehirlerarası Otogarı",
        "line_type_code": "city",
        "color_hex": "#F4511E",  # Nemrut turuncusu
        "is_active": True,
        "stops": [
            ("BTC-BEU",    0,   0),
            ("BTC-EAH",  700, 120),
            ("BTC-MNB", 1200, 220),
            ("BTC-8AG", 2100, 380),
            ("BTC-ALM", 2600, 470),
            ("BTC-HRS", 3100, 560),
            ("BTC-CMM", 3700, 680),
            ("BTC-OTG", 4500, 820),
        ],
    },
    {
        "code": "H3",
        "name": "Gökmeydan — Beş Minare",
        "origin_label": "Gökmeydan Mahallesi",
        "destination_label": "Beş Minare Mahallesi",
        "line_type_code": "city",
        "color_hex": "#43A047",  # Dağ yeşili
        "is_active": True,
        "stops": [
            ("BTC-GKM",    0,   0),
            ("BTC-INU",  300,  60),
            ("BTC-ATA",  600, 120),
            ("BTC-CMM",  900, 180),
            ("BTC-ULU", 1100, 220),
            ("BTC-SRF", 1250, 250),
            ("BTC-BMN", 1700, 340),
        ],
    },
    {
        "code": "H4",
        "name": "Zeydan — Cumhuriyet Meydanı",
        "origin_label": "Zeydan Mahallesi",
        "destination_label": "Cumhuriyet Meydanı",
        "line_type_code": "city",
        "color_hex": "#8E24AA",  # Mor (kültürel)
        "is_active": True,
        "stops": [
            ("BTC-ZYD",    0,   0),
            ("BTC-BMN",  500, 100),
            ("BTC-SRY",  800, 160),
            ("BTC-TAS", 1100, 220),
            ("BTC-CRS", 1400, 280),
            ("BTC-CMM", 1600, 320),
        ],
    },
    {
        "code": "H5",
        "name": "Hersan — Otogar",
        "origin_label": "Hersan Mahallesi",
        "destination_label": "Bitlis Şehirlerarası Otogarı",
        "line_type_code": "city",
        "color_hex": "#C9A66B",  # Bitlis taşı bej
        "is_active": True,
        "stops": [
            ("BTC-HRS",    0,   0),
            ("BTC-ALM",  400,  80),
            ("BTC-DDB",  800, 160),
            ("BTC-8AG", 1200, 240),
            ("BTC-AVM", 1800, 360),
            ("BTC-OTG", 2600, 520),
        ],
    },
    {
        "code": "H6",
        "name": "Dideban — Kültür Merkezi",
        "origin_label": "Dideban Mahallesi",
        "destination_label": "Bitlis Kültür Merkezi",
        "line_type_code": "city",
        "color_hex": "#00897B",  # Teal
        "is_active": True,
        "stops": [
            ("BTC-DDB",    0,   0),
            ("BTC-ALM",  400,  80),
            ("BTC-HRS",  800, 160),
            ("BTC-PTT", 1400, 280),
            ("BTC-CMM", 1600, 320),
            ("BTC-KLT", 1900, 380),
        ],
    },

    # ── İlçeler arası hatlar ───────────────────────────────────────────────
    {
        "code": "I1",
        "name": "Bitlis — Tatvan",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Tatvan Otogar",
        "line_type_code": "inter_district",
        "color_hex": "#0277BD",  # Derin göl mavisi
        "is_active": True,
        "stops": [
            ("BTC-OTG",       0,    0),
            ("BTC-GRY",   20000, 1200),  # via Güroymak yolu değil ama referans
            ("BTC-TTV",   25000, 1800),
            ("BTC-TTV-ISK", 26000, 1900),
        ],
    },
    {
        "code": "I2",
        "name": "Bitlis — Güroymak",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Güroymak Merkez",
        "line_type_code": "inter_district",
        "color_hex": "#2E7D32",
        "is_active": True,
        "stops": [
            ("BTC-OTG",      0,    0),
            ("BTC-GRY",  20000, 1500),
        ],
    },
    {
        "code": "I3",
        "name": "Bitlis — Ahlat",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Ahlat Merkez",
        "line_type_code": "inter_district",
        "color_hex": "#EF6C00",
        "is_active": True,
        "stops": [
            ("BTC-OTG",         0,    0),
            ("BTC-TTV",     25000, 1800),
            ("BTC-AHL",     65000, 4500),
            ("BTC-AHL-SMM", 66000, 4600),
        ],
    },
    {
        "code": "I4",
        "name": "Bitlis — Adilcevaz",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Adilcevaz Merkez",
        "line_type_code": "inter_district",
        "color_hex": "#6A1B9A",
        "is_active": True,
        "stops": [
            ("BTC-OTG",     0,    0),
            ("BTC-TTV", 25000, 1800),
            ("BTC-AHL", 65000, 4500),
            ("BTC-ADC", 95000, 6300),
        ],
    },
    {
        "code": "I5",
        "name": "Bitlis — Mutki",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Mutki Merkez",
        "line_type_code": "inter_district",
        "color_hex": "#5D4037",
        "is_active": True,
        "stops": [
            ("BTC-OTG",     0,    0),
            ("BTC-MTK", 45000, 3600),
        ],
    },
    {
        "code": "I6",
        "name": "Bitlis — Hizan",
        "origin_label": "Bitlis Otogarı",
        "destination_label": "Hizan Merkez",
        "line_type_code": "inter_district",
        "color_hex": "#C62828",
        "is_active": True,
        "stops": [
            ("BTC-OTG",     0,    0),
            ("BTC-HZN", 70000, 5400),
        ],
    },
    {
        "code": "I7",
        "name": "Tatvan — Nemrut Krater Gölü (Sezonluk)",
        "origin_label": "Tatvan Otogar",
        "destination_label": "Nemrut Krater Gölü",
        "line_type_code": "inter_district",
        "color_hex": "#D84315",
        "is_active": True,
        "stops": [
            ("BTC-TTV",     0,    0),
            ("BTC-NMR", 20000, 2700),
        ],
    },
]

# ---------------------------------------------------------------------------
# Schedule patterns — her hat için tarife
# ---------------------------------------------------------------------------

# Yoğun şehir içi hat (H1, H2): 15-20 dk aralık
_CITY_FREQUENT: list[tuple[str, str, list[str]]] = [
    ("weekday", "forward", [
        "06:30","06:50","07:10","07:30","07:50","08:10","08:30","08:50",
        "09:15","09:45","10:15","10:45","11:15","11:45","12:15","12:45",
        "13:15","13:45","14:15","14:45","15:15","15:45","16:15","16:45",
        "17:15","17:45","18:15","18:45","19:15","19:45","20:15","21:00","22:00",
    ]),
    ("weekday", "backward", [
        "07:00","07:20","07:40","08:00","08:20","08:40","09:00","09:20",
        "09:45","10:15","10:45","11:15","11:45","12:15","12:45","13:15",
        "13:45","14:15","14:45","15:15","15:45","16:15","16:45","17:15",
        "17:45","18:15","18:45","19:15","19:45","20:15","20:45","21:30","22:30",
    ]),
    ("saturday", "forward", [
        "07:30","08:00","08:30","09:00","09:30","10:00","10:30","11:00",
        "11:30","12:00","12:30","13:00","13:30","14:00","14:30","15:00",
        "15:30","16:00","16:30","17:00","17:30","18:00","18:30","19:00",
        "19:30","20:30","21:30",
    ]),
    ("saturday", "backward", [
        "08:00","08:30","09:00","09:30","10:00","10:30","11:00","11:30",
        "12:00","12:30","13:00","13:30","14:00","14:30","15:00","15:30",
        "16:00","16:30","17:00","17:30","18:00","18:30","19:00","19:30",
        "20:00","21:00","22:00",
    ]),
    ("sunday", "forward", [
        "08:00","09:00","10:00","11:00","12:00","13:00","14:00","15:00",
        "16:00","17:00","18:00","19:00","20:00","21:00",
    ]),
    ("sunday", "backward", [
        "08:30","09:30","10:30","11:30","12:30","13:30","14:30","15:30",
        "16:30","17:30","18:30","19:30","20:30","21:30",
    ]),
]

# Orta yoğunluk şehir içi (H3, H4, H5, H6): 30 dk
_CITY_STANDARD: list[tuple[str, str, list[str]]] = [
    ("weekday", "forward", [
        "07:00","07:30","08:00","08:30","09:00","09:30","10:00","10:30",
        "11:00","11:30","12:00","12:30","13:00","13:30","14:00","14:30",
        "15:00","15:30","16:00","16:30","17:00","17:30","18:00","18:30",
        "19:00","19:30","20:00","21:00",
    ]),
    ("weekday", "backward", [
        "07:30","08:00","08:30","09:00","09:30","10:00","10:30","11:00",
        "11:30","12:00","12:30","13:00","13:30","14:00","14:30","15:00",
        "15:30","16:00","16:30","17:00","17:30","18:00","18:30","19:00",
        "19:30","20:00","20:30","21:30",
    ]),
    ("saturday", "forward", [
        "08:00","09:00","10:00","11:00","12:00","13:00","14:00","15:00",
        "16:00","17:00","18:00","19:00","20:00",
    ]),
    ("saturday", "backward", [
        "08:30","09:30","10:30","11:30","12:30","13:30","14:30","15:30",
        "16:30","17:30","18:30","19:30","20:30",
    ]),
    ("sunday", "forward", [
        "09:00","11:00","13:00","15:00","17:00","19:00",
    ]),
    ("sunday", "backward", [
        "09:30","11:30","13:30","15:30","17:30","19:30",
    ]),
]

# Tatvan yüksek sıklıklı hat (her 15 dk)
_TATVAN_TIMES: list[tuple[str, str, list[str]]] = [
    ("weekday", "forward", [
        "06:30","06:45","07:00","07:15","07:30","07:45","08:00","08:15",
        "08:30","08:45","09:00","09:15","09:30","09:45","10:00","10:15",
        "10:30","10:45","11:00","11:15","11:30","11:45","12:00","12:15",
        "12:30","12:45","13:00","13:15","13:30","13:45","14:00","14:15",
        "14:30","14:45","15:00","15:15","15:30","15:45","16:00","16:15",
        "16:30","16:45","17:00","17:15","17:30","17:45","18:00","18:15",
        "18:30","18:45","19:00","19:15","19:30","19:45","20:00","20:30",
        "21:00","21:30",
    ]),
    ("weekday", "backward", [
        "06:30","06:45","07:00","07:15","07:30","07:45","08:00","08:15",
        "08:30","08:45","09:00","09:15","09:30","09:45","10:00","10:15",
        "10:30","10:45","11:00","11:15","11:30","11:45","12:00","12:15",
        "12:30","12:45","13:00","13:15","13:30","13:45","14:00","14:15",
        "14:30","14:45","15:00","15:15","15:30","15:45","16:00","16:15",
        "16:30","16:45","17:00","17:15","17:30","17:45","18:00","18:15",
        "18:30","18:45","19:00","19:15","19:30","19:45","20:00","20:30",
        "21:00","21:30",
    ]),
    ("saturday", "forward", [
        "07:00","07:30","08:00","08:30","09:00","09:30","10:00","10:30",
        "11:00","11:30","12:00","12:30","13:00","13:30","14:00","14:30",
        "15:00","15:30","16:00","16:30","17:00","17:30","18:00","18:30",
        "19:00","19:30","20:00","21:00",
    ]),
    ("saturday", "backward", [
        "07:00","07:30","08:00","08:30","09:00","09:30","10:00","10:30",
        "11:00","11:30","12:00","12:30","13:00","13:30","14:00","14:30",
        "15:00","15:30","16:00","16:30","17:00","17:30","18:00","18:30",
        "19:00","19:30","20:00","21:00",
    ]),
    ("sunday", "forward", [
        "08:00","09:00","10:00","11:00","12:00","13:00","14:00","15:00",
        "16:00","17:00","18:00","19:00","20:00",
    ]),
    ("sunday", "backward", [
        "08:00","09:00","10:00","11:00","12:00","13:00","14:00","15:00",
        "16:00","17:00","18:00","19:00","20:00",
    ]),
]

# İlçeler arası seyrek (I3, I4, I5, I6)
_INTER_SPARSE: list[tuple[str, str, list[str]]] = [
    ("weekday", "forward",  ["07:30","09:00","11:00","13:00","15:00","17:00","19:00"]),
    ("weekday", "backward", ["08:00","10:00","12:00","14:00","16:00","18:00","20:00"]),
    ("saturday","forward",  ["08:00","11:00","14:00","17:00"]),
    ("saturday","backward", ["09:30","12:30","15:30","18:30"]),
    ("sunday",  "forward",  ["10:00","14:00","17:00"]),
    ("sunday",  "backward", ["11:30","15:30","19:00"]),
]

# Nemrut sezonu (sadece hafta sonu, Haziran-Eylül)
_NEMRUT_TIMES: list[tuple[str, str, list[str]]] = [
    ("saturday","forward",  ["09:00","11:00"]),
    ("saturday","backward", ["15:00","17:00"]),
    ("sunday",  "forward",  ["09:00","11:00"]),
    ("sunday",  "backward", ["15:00","17:00"]),
]

SCHEDULE_PATTERNS: dict[str, list[tuple[str, str, list[str]]]] = {
    "H1": _CITY_FREQUENT,
    "H2": _CITY_FREQUENT,
    "H3": _CITY_STANDARD,
    "H4": _CITY_STANDARD,
    "H5": _CITY_STANDARD,
    "H6": _CITY_STANDARD,
    "I1": _TATVAN_TIMES,
    "I2": _CITY_STANDARD,
    "I3": _INTER_SPARSE,
    "I4": _INTER_SPARSE,
    "I5": _INTER_SPARSE,
    "I6": _INTER_SPARSE,
    "I7": _NEMRUT_TIMES,
}

SCHEDULE_NAME_MAP = {
    ("weekday",  "forward"):  "Hafta içi gidiş",
    ("weekday",  "backward"): "Hafta içi dönüş",
    ("saturday", "forward"):  "Cumartesi gidiş",
    ("saturday", "backward"): "Cumartesi dönüş",
    ("sunday",   "forward"):  "Pazar gidiş",
    ("sunday",   "backward"): "Pazar dönüş",
}

# ---------------------------------------------------------------------------
# Vehicles
# ---------------------------------------------------------------------------

VEHICLES = [
    {"plate": "13 BC 001", "model": "Mercedes Sprinter",   "capacity": 20, "tracker_id": "TRK-001", "is_active": True, "assignment_line_code": "H1"},
    {"plate": "13 BC 002", "model": "Ford Transit",        "capacity": 16, "tracker_id": "TRK-002", "is_active": True, "assignment_line_code": "H2"},
    {"plate": "13 BC 003", "model": "Isuzu Turkuaz",       "capacity": 27, "tracker_id": "TRK-003", "is_active": True, "assignment_line_code": "H3"},
    {"plate": "13 BC 004", "model": "Mercedes Vito",       "capacity": 14, "tracker_id": "TRK-004", "is_active": True, "assignment_line_code": "H4"},
    {"plate": "13 BC 005", "model": "Ford Transit",        "capacity": 16, "tracker_id": "TRK-005", "is_active": True, "assignment_line_code": "H5"},
    {"plate": "13 BC 006", "model": "Toyota Hiace",        "capacity": 14, "tracker_id": "TRK-006", "is_active": True, "assignment_line_code": "H6"},
    {"plate": "13 TV 010", "model": "Otokar Territo",      "capacity": 31, "tracker_id": "TRK-010", "is_active": True, "assignment_line_code": "I1"},
    {"plate": "13 TV 011", "model": "Mercedes Sprinter",   "capacity": 19, "tracker_id": "TRK-011", "is_active": True, "assignment_line_code": "I2"},
    {"plate": "13 AH 020", "model": "Mercedes Travego",    "capacity": 45, "tracker_id": "TRK-020", "is_active": True, "assignment_line_code": "I3"},
    {"plate": "13 AD 030", "model": "Isuzu Novo Ultra",    "capacity": 31, "tracker_id": "TRK-030", "is_active": True, "assignment_line_code": "I4"},
    {"plate": "13 MT 040", "model": "Ford Transit",        "capacity": 16, "tracker_id": "TRK-040", "is_active": True, "assignment_line_code": "I5"},
    {"plate": "13 HZ 050", "model": "Mercedes Sprinter",   "capacity": 19, "tracker_id": "TRK-050", "is_active": True, "assignment_line_code": "I6"},
    {"plate": "13 NM 070", "model": "Otokar Sultan",       "capacity": 27, "tracker_id": "TRK-070", "is_active": True, "assignment_line_code": "I7"},
]

# ---------------------------------------------------------------------------
# Announcements — gerçekçi Bitlis duyuruları
# ---------------------------------------------------------------------------

ANNOUNCEMENTS = [
    {
        "title": "Kış Tarifesi Başladı",
        "body": (
            "15 Kasım itibarıyla şehir içi hatlarımızda kış tarifesi uygulanmaktadır. "
            "Karlı hava koşullarında Rahva — Üniversite hattında 10 dakikaya kadar rötar "
            "yaşanabilir. Vatandaşlarımızın toplu taşımayı tercih etmeleri önemle rica olunur."
        ),
        "type": "info",
        "priority": 1,
        "is_published": True,
        "expires_in_days": None,
        "affected_line_codes": ["H1", "H2", "H5"],
    },
    {
        "title": "Nemrut Krater Gölü Sezonu Açılıyor",
        "body": (
            "1 Haziran itibarıyla Tatvan merkezden Nemrut Krater Gölü'ne hafta sonları "
            "sefer düzenlenecektir. Hareket: 09:00 / Dönüş: 17:00. "
            "Biletler Tatvan otogarı gişesinden temin edilebilir."
        ),
        "type": "info",
        "priority": 1,
        "is_published": True,
        "expires_in_days": None,
        "affected_line_codes": ["I7"],
    },
    {
        "title": "Ramazan Ayı Özel Tarifesi",
        "body": (
            "Ramazan ayı boyunca iftar saatinden 1 saat önce (17:30-19:00) tüm şehir "
            "içi hatlarda sefer sıklığı artırılmıştır. Teravih sonrası (21:30-23:00) ek "
            "seferler düzenlenecektir. Hayırlı Ramazanlar."
        ),
        "type": "info",
        "priority": 0,
        "is_published": True,
        "expires_in_days": None,
        "affected_line_codes": ["H1", "H2", "H3", "H4", "H5", "H6"],
    },
    {
        "title": "Hersan — Otogar Hattında Geçici Güzergah Değişikliği",
        "body": (
            "Gazi Caddesi'nde yapılan asfalt çalışması nedeniyle H5 hattı geçici olarak "
            "Alemdar üzerinden Otogar'a ulaşacaktır. PTT durağı çalışma süresince iptal "
            "edilmiştir. Anlayışınız için teşekkür ederiz."
        ),
        "type": "info",
        "priority": 1,
        "is_published": True,
        "expires_in_days": 7,
        "affected_line_codes": ["H5"],
    },
    {
        "title": "Ahlat Kültür Turu — Selçuklu Mezarlığı",
        "body": (
            "UNESCO Dünya Mirası Geçici Listesi'nde yer alan Ahlat Selçuklu Meydan "
            "Mezarlığı'nı ziyaret etmek isteyen vatandaşlarımız için Bitlis — Ahlat "
            "hattımızda (I3) hafta sonu ek seferler düzenlenmektedir."
        ),
        "type": "info",
        "priority": 0,
        "is_published": True,
        "expires_in_days": None,
        "affected_line_codes": ["I3"],
    },
    {
        "title": "Üniversite Öğrencilerine İndirim",
        "body": (
            "Bitlis Eren Üniversitesi öğrencileri için H2 Rahva Ekspres hattında öğrenci "
            "kartı ile %40 indirim uygulanmaktadır. Öğrenci belgesi zorunludur."
        ),
        "type": "info",
        "priority": 0,
        "is_published": True,
        "expires_in_days": None,
        "affected_line_codes": ["H2"],
    },
]

# ---------------------------------------------------------------------------
# Favorites
# ---------------------------------------------------------------------------

FAVORITE_LINE_CODES = ["H1", "I1"]
FAVORITE_STOP_CODES = ["BTC-OTG", "BTC-BEU"]
