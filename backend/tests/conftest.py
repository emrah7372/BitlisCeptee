"""
conftest.py — pytest paylaşılan yapılandırması.

BitlisCepte backend'ı `app.*` import yolunu kullanır. Testler proje kökünden
çalıştırılınca `app` paketinin bulunabilmesi için backend klasörünü sys.path'e
ekliyoruz. Ayrıca testlerde gerçek .env dosyasına ihtiyacımız yok; gerekli
ayarları ortam değişkeni olarak veriyoruz.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("SECRET_KEY", "test_secret_key_for_unit_tests_only_1234567890")
os.environ.setdefault("ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
os.environ.setdefault("ENVIRONMENT", "development")
