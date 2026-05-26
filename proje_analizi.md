# BitlisCepte — Teknik Proje Analizi
> Akademik Bitirme Raporu için hazırlanmıştır.

---

## 1. Proje Kimliği

| Alan | Değer |
|------|-------|
| Proje Adı | BitlisCepte |
| Açıklama | Bitlis Toplu Taşıma Uygulaması |
| Versiyon | 1.0.0+1 |
| Git Commit Sayısı | 1 (ilk commit: 2026-05-09) |
| Paket Adı (Dart) | `bitliscepte` |
| Android Bundle ID | `com.bitliscepte.bitliscepte` |
| iOS Bundle Display Name | `Bitliscepte` |
| Android minSdk | 21 |
| Android compileSdk | flutter.compileSdkVersion (Flutter SDK varsayılanı) |
| iOS Bundle Identifier | `$(PRODUCT_BUNDLE_IDENTIFIER)` (Xcode değişkeni) |
| Flutter SDK Gereksinimi | `>=3.3.0 <4.0.0` |

### Android İzinleri (`mobile/android/app/src/main/AndroidManifest.xml`)

```xml
<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION"/>
```

### iOS İzinleri (`mobile/ios/Runner/Info.plist`)

| İzin Anahtarı | Açıklama |
|---------------|----------|
| `NSLocationWhenInUseUsageDescription` | Sürücü modunda otobüs konumunu yolculara göstermek için konum bilgisi kullanılır. |
| `NSLocationAlwaysAndWhenInUseUsageDescription` | Arka planda da konum erişimi (sürücü modu). |

### Proje Klasör Ağacı (Derinlik 2)

```
BitlisCepte-main/
├── admin/               # React admin paneli (Vite + TypeScript)
│   ├── src/
│   └── dist/
├── backend/             # FastAPI Python backend
│   ├── app/
│   ├── alembic/
│   ├── media/
│   └── seed/
├── mobile/              # Flutter uygulaması
│   ├── lib/
│   ├── android/
│   ├── ios/
│   └── assets/
├── docker-compose.yml
└── tunnel.sh
```

### Kod Ölçeği

| Bileşen | Dosya Sayısı |
|---------|-------------|
| Flutter Dart dosyaları (`mobile/lib/`) | 59 |
| Python backend dosyaları (`backend/app/`) | 80 |
| Alembic migration dosyaları | 10 |

---

## 2. Teknoloji Stack'i

### 2.1 Flutter Bağımlılıkları (`mobile/pubspec.yaml`)

| Paket | Versiyon | Amaç |
|-------|----------|-------|
| `go_router` | ^14.3.0 | Navigasyon / routing |
| `flutter_riverpod` | ^2.5.1 | State management |
| `dio` | ^5.7.0 | HTTP client |
| `flutter_secure_storage` | ^9.2.2 | JWT token güvenli depolama |
| `intl` | ^0.19.0 | Tarih/saat formatlama |
| `flutter_map` | ^7.0.2 | Harita bileşeni (OpenStreetMap) |
| `flutter_map_cancellable_tile_provider` | ^3.0.2 | Harita tile yükleme |
| `latlong2` | ^0.9.1 | GPS koordinat modeli |
| `cupertino_icons` | ^1.0.8 | iOS tarzı ikonlar |
| `google_fonts` | ^6.2.1 | Premium tipografi |
| `flutter_animate` | ^4.5.0 | Animasyon |
| `url_launcher` | ^6.3.1 | Harici bağlantı açma |
| `google_sign_in` | ^6.2.2 | Google OAuth (native) |
| `google_sign_in_web` | ^0.12.4+4 | Google OAuth (web) |
| `country_flags` | ^3.2.0 | SVG dil bayrakları |
| `image_picker` | ^1.1.2 | Profil fotoğrafı seçimi |
| `geolocator` | ^13.0.1 | GPS — sürücü modu konum takibi |

### 2.2 Python Backend Bağımlılıkları (`backend/requirements.txt`)

| Paket | Versiyon | Amaç |
|-------|----------|-------|
| `fastapi` | 0.115.0 | Web framework |
| `uvicorn[standard]` | 0.30.6 | ASGI sunucu |
| `sqlalchemy` | 2.0.36 | ORM (async) |
| `alembic` | 1.13.3 | DB migration |
| `asyncpg` | 0.31.0 | PostgreSQL async driver |
| `psycopg2-binary` | 2.9.10 | PostgreSQL sync driver (Alembic) |
| `pydantic` | 2.9.2 | Veri doğrulama |
| `pydantic-settings` | 2.5.2 | .env ayar yönetimi |
| `redis` | 5.1.1 | Redis client (rate limit, cache) |
| `python-jose[cryptography]` | 3.3.0 | JWT işleme |
| `cryptography` | >=42.0.0 | Kriptografi (Fernet şifrelemesi) |
| `passlib[bcrypt]` | 1.7.4 | Şifre hash (bcrypt) |
| `python-multipart` | 0.0.12 | Dosya yükleme (form-data) |
| `httpx` | 0.27.2 | Async HTTP client (OSRM vb.) |
| `email-validator` | 2.2.0 | E-posta doğrulama |
| `google-auth` | 2.35.0 | Google OAuth token doğrulama |

### 2.3 Admin Panel Bağımlılıkları (`admin/package.json`)

| Paket | Versiyon | Amaç |
|-------|----------|-------|
| `react` | ^18.2.0 | UI framework |
| `react-router-dom` | ^6.22.3 | SPA routing |
| `@tanstack/react-query` | ^5.28.0 | Server state management |
| `zustand` | ^4.5.2 | Client state management |
| `axios` | ^1.6.8 | HTTP client |
| `tailwindcss` | ^3.4.3 | CSS utility framework |
| `leaflet` + `react-leaflet` | ^1.9.4 / ^4.2.1 | Harita bileşeni |
| `recharts` | ^2.12.2 | Grafik/istatistik |
| `@dnd-kit/core` + `sortable` | ^6.3.1 / ^10.0.0 | Drag-and-drop rota editörü |
| `lucide-react` | ^0.365.0 | İkon seti |
| `react-hot-toast` | ^2.4.1 | Bildirim toast'ları |
| `date-fns` | ^3.6.0 | Tarih formatlama |
| `vite` | ^5.2.6 | Build aracı |
| `typescript` | ^5.4.3 | Tip güvenliği |

### 2.4 Altyapı

| Servis | Versiyon | Port (docker) |
|--------|----------|---------------|
| PostgreSQL | 16-alpine | 5433:5432 |
| Redis | 7-alpine | 6381:6379 |
| FastAPI (uvicorn) | — | 8001:8000 |

---

## 3. Mimari

### 3.1 Genel Mimari Şeması

```
┌─────────────────────────┐
│  Flutter Mobil Uygulama │  ←── REST API ──→  ┌──────────────────┐
│  (Android / iOS / Web)  │                     │  FastAPI Backend │
└─────────────────────────┘                     │  (uvicorn ASGI)  │
                                                └──────┬───────────┘
┌─────────────────────────┐                           │
│   React Admin Paneli    │  ←── REST API ──→         ├── PostgreSQL
│   (Vite + TypeScript)   │                           ├── Redis
└─────────────────────────┘                           └── /media (statik dosyalar)
```

Admin paneli, backend Docker container'ı içinden `/admin` path'inde doğrudan servis edilir (`/admin_dist` bind-mount).

### 3.2 Flutter Uygulama Mimarisi

**Giriş noktası:** `mobile/lib/main.dart`

Uygulama `MaterialApp` + `SplashScreen` ile başlar; state management olarak `flutter_riverpod` kullanılır. Routing için `go_router` paketi seçilmiş olmakla birlikte, ana navigasyon `AppShell` (bottom navigation bar) üzerinden `IndexedStack` ile yönetilir.

#### Bottom Navigation Sekmeler (5 sekme)

| İndex | İkon | Sekme Adı | Dart Dosyası |
|-------|------|-----------|--------------|
| 0 | `directions_bus_rounded` | Hatlar | `features/lines/lines_screen.dart` |
| 1 | `schedule_rounded` | Seferler | `features/schedules/schedules_screen.dart` |
| 2 (orta/ana) | `home_rounded` | Ana Sayfa | `features/home/home_screen.dart` |
| 3 | `campaign_rounded` | Duyurular | `features/announcements/announcements_screen.dart` |
| 4 | `person_rounded` | Profil | `features/profile/profile_screen.dart` |

#### Flutter Modül Yapısı (`mobile/lib/`)

```
lib/
├── main.dart
├── core/
│   ├── api_client.dart          # Dio tabanlı HTTP + auto-refresh interceptor
│   ├── auth_service.dart        # JWT token yönetimi
│   ├── favorites_controller.dart# Favori hatlar/duraklar (ValueNotifier)
│   ├── file_download.dart       # Platform-specific dosya indirme
│   ├── file_download_stub.dart  # Web stub
│   ├── file_download_web.dart   # Web implementasyonu
│   ├── maps_launcher.dart       # Harici harita uygulaması açma
│   ├── mock_live.dart           # Canlı takip test verisi
│   ├── motion.dart              # Animasyon sabitleri
│   ├── refresh_bus.dart         # Tab-switch refresh sinyali (ValueNotifier)
│   ├── refresh_mixin.dart       # Sayfa refresh mixin'i
│   ├── theme.dart               # Renk paleti, tipografi, gölgeler
│   ├── theme_controller.dart    # Tema yönetimi
│   └── translation_service.dart # Google Translate API entegrasyonu
├── features/
│   ├── announcements/           # Duyurular ekranı
│   ├── auth/                    # Giriş/kayıt ekranları
│   ├── driver/                  # Sürücü modu (GPS yayını)
│   ├── home/                    # Ana sayfa + AppShell
│   ├── lines/                   # Hat listesi ve detay ekranı
│   ├── notifications/           # Bildirim kutusu ekranı
│   ├── profile/                 # Profil ve alt sayfalar
│   ├── schedules/               # Sefer saatleri ekranı
│   ├── splash/                  # Başlangıç ekranı
│   └── stops/                   # Durak listesi ekranı
└── shared/
    ├── models.dart              # Tüm DTO modelleri
    └── widgets/
        ├── announcement_banner.dart
        ├── error_state.dart
        ├── favorite_heart_button.dart
        ├── line_card.dart
        ├── line_picker_sheet.dart
        ├── news_hero.dart
        ├── premium_chip.dart
        ├── premium_hero.dart
        ├── section_header.dart
        ├── skeleton.dart
        ├── timeline.dart
        ├── tr.dart              # Çeviri widget'ı
        └── transport_choice_card.dart
```

### 3.3 Backend Mimari (`backend/app/`)

FastAPI **katmanlı mimari** kullanır:

```
API Layer (api/v1/*.py)       ← HTTP request/response
    ↓
Service Layer (services/*.py) ← İş mantığı
    ↓
Model/Schema Layer            ← SQLAlchemy ORM + Pydantic
    ↓
Database (PostgreSQL + Redis)
```

**Middleware Stack (LIFO sırası):**
1. `RequestLoggingMiddleware` — request_id atama, süre ölçümü
2. `RequestSizeLimitMiddleware` — JSON: 1 MB, media upload: 8 MB limit
3. `SecurityHeadersMiddleware` — güvenlik başlıkları
4. `CORSMiddleware` — origin kontrolü

### 3.4 FastAPI Router'ları (`backend/app/api/v1/__init__.py`)

Kayıtlı 19 router, hepsi `/api/v1` prefix'i altında:

| Router | Prefix/Tag | Açıklama |
|--------|-----------|----------|
| `auth_router` | `/auth` | Kimlik doğrulama |
| `profile_router` | `/me` | Kullanıcı profili |
| `lines_router` | `/lines`, `/admin/lines` | Hat yönetimi |
| `stops_router` | `/stops`, `/admin/stops` | Durak yönetimi |
| `schedules_router` | `/schedules`, `/admin/schedules` | Sefer saati yönetimi |
| `vehicles_router` | `/vehicles`, `/admin/vehicles` | Araç yönetimi |
| `announcements_router` | `/announcements`, `/admin/announcements` | Duyuru yönetimi |
| `dashboard_router` | `/admin/dashboard` | Admin istatistik paneli |
| `admin_users_router` | `/admin/users` | Admin kullanıcı yönetimi |
| `push_router` | `/push` | Push bildirim |
| `notifications_router` | `/me/notifications`, `/admin/notifications` | In-app bildirimler |
| `route_router` | `/routes` | Rota geometrisi |
| `external_news_router` | `/external-news` | Dış haber kaynağı |
| `uploads_router` | `/admin/uploads` | Medya dosyası yükleme |
| `translate_router` | `/translate` | Google Translate |
| `devices_router` + `device_router` | `/devices` | GPS cihaz yönetimi |
| `smtp_router` | `/admin/smtp` | SMTP ayarları |

---

## 4. Özellik Matrisi

### 4.1 Flutter Mobil Özellikler

| Özellik | Screen Dosyası | Açıklama |
|---------|---------------|----------|
| Giriş (e-posta/şifre) | `features/auth/login_screen.dart` | JWT tabanlı giriş |
| OTP ile giriş | `features/auth/otp_login_screen.dart` | E-posta OTP kodu |
| Kayıt | `features/auth/register_screen.dart` | Yeni hesap oluşturma |
| Ana Sayfa | `features/home/home_screen.dart` | Dashboard, haberler, hızlı erişim |
| Hat Listesi | `features/lines/lines_screen.dart` | Şehir içi / şehirlerarası hat listesi |
| Hat Detay | `features/lines/line_detail_screen.dart` | Güzergah, duraklar, harita, canlı takip |
| Sefer Saatleri | `features/schedules/schedules_screen.dart` | Hat × gün tipi × yön filtreli tablo |
| Durak Listesi | `features/stops/stops_screen.dart` | Durak arama, harita |
| Duyurular | `features/announcements/announcements_screen.dart` | Duyuru feed'i (okunmamış badge) |
| Duyuru Detay | `features/announcements/announcement_detail_screen.dart` | Kapak fotoğrafı, detay içerik |
| Bildirimler | `features/notifications/notifications_screen.dart` | In-app bildirim kutusu |
| Sürücü Modu | `features/driver/driver_mode_screen.dart` | Sürücü GPS yayını |
| Profil | `features/profile/profile_screen.dart` | Kullanıcı profili ana sayfa |
| Profil Düzenle | `features/profile/profile_edit_screen.dart` | Ad, avatar düzenleme |
| Şifre Değiştir | `features/profile/change_password_screen.dart` | Şifre güncelleme |
| Favori Hatlar | `features/profile/favorite_lines_screen.dart` | Kaydedilmiş hatlar |
| Favori Duraklar | `features/profile/favorite_stops_screen.dart` | Kaydedilmiş duraklar |
| Bildirim Ayarları | `features/profile/notification_settings_screen.dart` | Bildirim tercihleri |
| Dil Seçimi | `features/profile/language_screen.dart` | Uygulama dili (Google Translate) |
| Hesap Verileri | `features/profile/account_data_screen.dart` | Hesap bilgisi görüntüleme |
| Hesap İstatistikleri | `features/profile/account_stats_screen.dart` | Kullanım istatistikleri |
| Yardım & Destek | `features/profile/help_support_screen.dart` | Yardım sayfası |
| Hakkında | `features/profile/about_screen.dart` | Uygulama bilgisi |

### 4.2 React Admin Panel Sayfaları (`admin/src/pages/`)

| Sayfa | Dosya | Açıklama |
|-------|-------|----------|
| Dashboard | `Dashboard.tsx` | KPI kartları, grafikler, son aktivite |
| Hatlar | `Lines.tsx` | Hat listesi CRUD |
| Hat Rotası | `LineRoute.tsx` | Drag-and-drop durak sıralaması, harita |
| Duraklar | `Stops.tsx` | Durak CRUD |
| Seferler | `Schedules.tsx` | Sefer saati yönetimi |
| Araçlar | `Vehicles.tsx` | Araç CRUD + sefer başlatma/bitirme |
| Duyurular | `Announcements.tsx` | Duyuru CRUD + yayınlama |
| Bildirimler | `Notifications.tsx` | In-app bildirim gönderimi |
| Push Bildirimleri | `PushNotifications.tsx` | Push token yönetimi |
| Kullanıcılar | `Users.tsx` | Admin kullanıcı yönetimi |
| Canlı Takip | `LiveTracking.tsx` | Araç GPS canlı harita |
| Cihazlar | `Devices.tsx` | GPS cihaz yönetimi |
| SMTP Ayarları | `SmtpSettings.tsx` | E-posta sunucu ayarları |
| Ayarlar | `Settings.tsx` | Genel sistem ayarları |
| Sürücü Modu | `DriverMode.tsx` | Admin sürücü modu |
| Giriş | `Login.tsx` | Admin giriş ekranı |

---

## 5. Veritabanı Modelleri

### 5.1 Tablo Listesi ve Alanları

#### `users` tablosu (`backend/app/models/user.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | UUID (PK) | Benzersiz kullanıcı kimliği |
| `email` | String(255), unique | E-posta adresi (nullable) |
| `phone` | String(20), unique | Telefon numarası (nullable) |
| `password_hash` | Text | bcrypt şifreli parola (nullable) |
| `full_name` | String(100) | Tam ad |
| `role` | String(20) | `user` veya `admin` |
| `is_active` | Boolean | Hesap aktif mi |
| `google_sub` | String(64), unique | Google OAuth stable ID |
| `avatar_url` | String(512) | Profil fotoğrafı URL |
| `district` | String(50) | İlçe bilgisi |
| `marketing_opt_in` | Boolean | Pazarlama onayı |
| `created_at`, `updated_at` | Timestamp | Zaman damgaları |
| `deleted_at` | Timestamp | Soft delete |

#### `lines` tablosu (`backend/app/models/line.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | UUID (PK) | Hat kimliği |
| `line_type_id` | SmallInteger (FK) | Hat türü (şehir içi / şehirlerarası) |
| `code` | String(20), unique | Hat kodu (örn. "001") |
| `name` | String(100) | Hat adı |
| `origin_label` | String(100) | Kalkış noktası etiketi |
| `destination_label` | String(100) | Varış noktası etiketi |
| `color_hex` | String(7) | Haritada gösterim rengi (#RRGGBB) |
| `route_geojson` | JSONB | GeoJSON güzergah geometrisi |
| `operator_notes` | Text | Operatör notları |
| `is_active` | Boolean | Hat aktif mi |
| `created_by`, `updated_by` | UUID (FK) | Değişiklik kaydı |

#### `stops` tablosu (`backend/app/models/stop.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | UUID (PK) | Durak kimliği |
| `name` | String(100) | Durak adı |
| `code` | String(20), unique | Durak kodu |
| `latitude`, `longitude` | Numeric(9,6) | GPS koordinatları |
| `is_terminal` | Boolean | Ana terminal mi |
| `is_active` | Boolean | Durak aktif mi |
| `scope` | String(20) | `city` veya `intercity` |

#### `line_stops` tablosu

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | UUID (PK) | |
| `line_id` | UUID (FK → lines) | |
| `stop_id` | UUID (FK → stops) | |
| `direction` | String(10) | `forward` (gidiş) / `backward` (dönüş) |
| `sequence_order` | SmallInteger | Durak sırası |
| `distance_from_origin_m` | Integer | Başlangıçtan mesafe (metre) |
| `estimated_duration_sec` | Integer | Tahmini süre (saniye) |

#### `schedules` + `schedule_times` tabloları (`backend/app/models/schedule.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | UUID (PK) | |
| `line_id` | UUID (FK → lines) | |
| `name` | String(80) | Sefer adı |
| `day_type` | String(20) | `weekday` / `saturday` / `sunday` / `all` |
| `direction` | String(10) | `forward` / `backward` |
| `valid_from`, `valid_until` | Date | Geçerlilik tarihleri |
| `is_active` | Boolean | |
| **schedule_times.departure_time** | Time | Kalkış saati (HH:MM) |

#### `vehicles`, `vehicle_assignments`, `vehicle_trips`, `vehicle_locations` (`backend/app/models/vehicle.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `plate` | String(15), unique | Araç plakası |
| `code` | String(20), unique | Admin görüntüleme kodu |
| `model` | String(60) | Araç modeli |
| `capacity` | SmallInteger | Kapasite |
| `tracker_id` | String(60), unique | GPS cihaz kimliği |
| `vehicle_type` | String(20) | `bus` vb. |
| `status` | String(20) | `idle` / `active` / `maintenance` |
| `location_source` | String(20) | `phone` / `simulator` / `real_gps` |

#### `announcements` + `announcement_lines` (`backend/app/models/announcement.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `title` | String(150) | Başlık |
| `body` | Text | İçerik |
| `type` | String(30) | `general` / `disruption` / `info` |
| `priority` | SmallInteger | Sıralama önceliği |
| `is_pinned` | Boolean | Sabitlenmiş mi |
| `image_url` | String(512) | Kapak görseli URL |
| `is_published` | Boolean | Yayınlandı mı |
| `published_at`, `expires_at` | Timestamp | Yayın ve sona erme zamanları |

#### `notifications` tablosu (`backend/app/models/notification.py`)

| Alan | Tip | Açıklama |
|------|-----|----------|
| `user_id` | UUID (FK → users) | Alıcı kullanıcı |
| `title` | String(160) | Bildirim başlığı |
| `body` | Text | İçerik |
| `type` | String(32) | `system` / `alert` / `promo` / `announcement` |
| `channel` | String(20) | `inapp` (zil ikonlu) / `email` (SMTP) |
| `source_type`, `source_id` | String / UUID | Kaynağa geri bağlantı |
| `is_read` | Boolean | Okundu mu |
| `read_at` | Timestamp | Okunma zamanı |

#### Diğer Tablolar

| Tablo | Amaç |
|-------|-------|
| `favorite_lines` | Kullanıcı–hat favori ilişkisi (composite PK) |
| `favorite_stops` | Kullanıcı–durak favori ilişkisi (composite PK) |
| `notification_settings` | Bildirim tercihleri (user_id PK) |
| `push_tokens` | Cihaz push token'ları (platform: ios/android/web) |
| `refresh_tokens` | JWT refresh token'ları (SHA-256 hashed) |
| `devices` | GPS cihaz kayıtları (token_hash, Fernet şifreli) |
| `smtp_settings` | SMTP yapılandırması (tekil satır, singleton_key) |
| `line_types` | Hat tür referans tablosu |

### 5.2 Alembic Migration Tarihçesi (`backend/alembic/versions/`)

| Migration Dosyası | Konu |
|-------------------|------|
| `301180b2d9d7_add_profile_favorites_notification_.py` | Profil, favoriler, bildirimler |
| `a1b2c3d4e5f6_add_google_oauth_fields.py` | Google OAuth alanları |
| `a2b3c4d5e6f7_add_smtp_settings.py` | SMTP ayarları tablosu |
| `a7b8c9d0e1f2_extend_vehicles.py` | Araç modeli genişletme |
| `b2c3d4e5f6a7_add_district_and_marketing_optin.py` | İlçe ve pazarlama onayı |
| `b8c9d0e1f2a3_add_devices.py` | GPS cihaz tablosu |
| `c3d4e5f6a7b8_add_announcement_image_pin.py` | Duyuru görsel ve sabitleme |
| `d4e5f6a7b8c9_add_stop_scope.py` | Durak kapsamı (şehir içi/dışı) |
| `e5f6a7b8c9d0_add_notifications.py` | In-app bildirim tablosu |
| `f6a7b8c9d0e1_add_line_stop_direction.py` | Hat-durak yön alanı |
| `9a8b7c6d5e4f_add_notification_channel.py` | Bildirim kanalı (inapp/email) |

---

## 6. API Endpoint Kataloğu

### 6.1 Auth (`/api/v1/auth`)

| Method | Path | Açıklama |
|--------|------|----------|
| POST | `/auth/register` | Yeni hesap oluşturma |
| POST | `/auth/login` | E-posta + şifre girişi |
| POST | `/auth/google` | Google ID token ile giriş |
| POST | `/auth/refresh` | Access token yenileme |
| POST | `/auth/logout` | Çıkış + token iptali |
| GET | `/auth/me` | Giriş yapan kullanıcı bilgisi |
| POST | `/auth/otp/request` | E-posta OTP kodu talep et |
| POST | `/auth/otp/verify` | OTP kodu doğrula ve token al |

### 6.2 Hat Yönetimi (`/api/v1/lines`)

| Method | Path | Erişim | Açıklama |
|--------|------|--------|----------|
| GET | `/line-types` | Public | Hat türü listesi |
| GET | `/lines` | Public | Aktif hat listesi |
| GET | `/lines/{id}` | Public | Hat detayı + duraklar |
| GET | `/lines/{id}/route-geometry` | Public | OSRM yol geometrisi (Redis cached) |
| GET | `/admin/lines` | Admin | Tüm hatlar (pasif dahil) |
| POST | `/admin/lines` | Admin | Hat oluştur |
| PUT | `/admin/lines/{id}` | Admin | Hat güncelle |
| PATCH | `/admin/lines/{id}/status` | Admin | Hat aktif/pasif |
| DELETE | `/admin/lines/{id}` | Admin | Hat soft-delete |
| GET/POST/DELETE | `/admin/lines/{id}/stops` | Admin | Hat durak yönetimi |
| PUT | `/admin/lines/{id}/stops` | Admin | Toplu durak sıralaması (drag-drop) |

### 6.3 Sefer Saatleri (`/api/v1/schedules`)

| Method | Path | Erişim | Açıklama |
|--------|------|--------|----------|
| GET | `/lines/{id}/schedules` | Public | Hat sefer tablosu |
| GET | `/schedules/{id}` | Public | Tekil sefer |
| GET/POST/PUT/DELETE | `/admin/schedules/*` | Admin | Sefer CRUD |
| GET/POST/PUT/DELETE | `/admin/schedules/{id}/times/*` | Admin | Kalkış saati yönetimi |

### 6.4 Araç ve Canlı Takip (`/api/v1/vehicles`)

| Method | Path | Erişim | Açıklama |
|--------|------|--------|----------|
| GET | `/lines/{id}/live` | Public | Hat üzerindeki canlı araçlar |
| GET | `/vehicles/{id}/location` | Public | Araç son konumu |
| POST | `/vehicles/{id}/location` | Admin | GPS konum güncelleme |
| GET/POST/PUT/DELETE | `/admin/vehicles/*` | Admin | Araç CRUD |
| GET/POST | `/admin/trips/*` | Admin | Sefer başlatma/bitirme/iptal |

### 6.5 Duyurular (`/api/v1/announcements`)

| Method | Path | Erişim | Açıklama |
|--------|------|--------|----------|
| GET | `/announcements` | Public | Aktif duyuru feed'i |
| GET | `/announcements/{id}` | Public | Duyuru detayı |
| GET | `/lines/{id}/announcements` | Public | Hata özel duyurular |
| GET/POST/PUT/DELETE | `/admin/announcements/*` | Admin | Duyuru CRUD |
| PATCH | `/admin/announcements/{id}/publish` | Admin | Duyuru yayınla |
| PATCH | `/admin/announcements/{id}/unpublish` | Admin | Duyuru geri al |

### 6.6 Bildirimler (`/api/v1/notifications`)

| Method | Path | Erişim | Açıklama |
|--------|------|--------|----------|
| GET | `/me/notifications` | Auth | Bildirim listesi |
| GET | `/me/notifications/unread-count` | Auth | Okunmamış sayısı |
| POST | `/me/notifications/mark-read` | Auth | Okundu işaretle |
| DELETE | `/me/notifications/{id}` | Auth | Bildirimi sil |
| POST | `/admin/notifications` | Admin | Toplu bildirim gönder (inapp + email) |
| GET | `/admin/notifications` | Admin | Tüm bildirimleri listele |
| DELETE | `/admin/notifications/{id}` | Admin | Bildirimi sil |
| GET | `/admin/users/search` | Admin | Kullanıcı arama |

---

## 7. Güvenlik Mimarisi

### 7.1 JWT Kimlik Doğrulama (`backend/app/core/security.py`)

| Parametre | Değer |
|-----------|-------|
| Algoritma | HS256 |
| Access token süresi | 15 dakika |
| Refresh token süresi | 7 gün |
| Refresh token depolama | SHA-256 hash olarak PostgreSQL'de |
| Access token iptal | Redis blacklist (JTI bazlı) |
| Şifre hash | bcrypt |

**JWT Payload alanları:**
- `sub` — Kullanıcı UUID
- `role` — `user` veya `admin`
- `jti` — Benzersiz token kimliği (Redis blacklist için)
- `type` — `access` (yanlış kullanım koruması)
- `iat`, `exp` — Zaman damgaları

### 7.2 Rate Limiting (Redis tabanlı, `backend/app/core/rate_limit.py`)

| Endpoint | Limit | Pencere |
|----------|-------|---------|
| `POST /auth/login` | 10 istek/IP | 60 saniye |
| `POST /auth/register` | 5 istek/IP | 5 dakika |
| `POST /auth/refresh` | 20 istek/IP | 60 saniye |
| `POST /auth/otp/*` | 5 istek/IP | 60 saniye |

### 7.3 Brute-Force Koruması

- 5 başarısız giriş denemesi sonrası IP 15 dakika kilitlenir.
- Kilitleme kontrolü, kimlik bilgisi doğrulamadan **önce** yapılır (timing attack koruması).

### 7.4 Request Boyut Limitleri

| Endpoint Türü | Limit |
|---------------|-------|
| JSON API endpointleri | 1 MB |
| Admin medya yükleme (`/admin/uploads/*`) | 8 MB |

### 7.5 SMTP Şifre Şifreleme

SMTP parolaları Fernet simetrik şifreleme ile saklanır. Şifreleme anahtarı `SECRET_KEY` ayarından SHA-256 ile türetilir; ham parola asla loglanmaz veya API yanıtlarında dönmez.

### 7.6 Flutter — Token Yönetimi (`mobile/lib/core/api_client.dart`)

- Token'lar `flutter_secure_storage` ile güvenli depolanır.
- 401 hata alındığında interceptor otomatik olarak refresh token ile yeni access token alır ve orijinal isteği yeniden dener.
- Eş zamanlı 401 isteklerini tek bir refresh çağrısına indirger (coalescing).
- API base URL `--dart-define=API_BASE_URL=...` ile derleme zamanında geçirilir; yoksa platform'a göre (Android emülatör: `10.0.2.2`, diğer: `localhost`) otomatik seçilir.

---

## 8. Özel Teknik Özellikler

### 8.1 Canlı Araç Takibi

- Araç GPS konumları Redis'te tutulur (TTL: 2 saat).
- Her GPS güncellemesi ayrıca PostgreSQL `vehicle_locations` tablosuna da yazılır (tarihsel kayıt).
- Mobil uygulama `/lines/{id}/live` endpoint'ini sorgular.
- Sürücü modu: Flutter uygulaması `geolocator` paketi ile GPS koordinatlarını arka planda toplar.

### 8.2 Rota Geometrisi (OSRM)

- Hat durakları arasındaki gerçek yol güzergahı OSRM üzerinden hesaplanır.
- Sonuç Redis'te 7 gün cache'lenir.
- Yanıt formatı: GeoJSON koordinat dizisi + her durağın koordinat indeksleri.

### 8.3 Duyuru Fan-Out

Bir duyuru yayınlandığında:
1. Duyuru `is_published=True` olarak işaretlenir.
2. Arka plan görevi olarak her uygun kullanıcıya birer `Notification` satırı eklenir (fan-out).
3. Push bildirim gönderimi ayrıca `push_dispatcher` ile tetiklenir.

### 8.4 Çok Dilli Destek (Google Translate)

- `mobile/lib/core/translation_service.dart` — Google Translate REST API v2 entegrasyonu.
- Çeviri sonuçları Redis'te 30 gün cache'lenir.
- Her istek başına maksimum 80 metin (aşırı kota tüketimini önler).
- Çeviri yoksa Türkçe orijinal metin gösterilir.

### 8.5 Refresh Bus Mekanizması

`mobile/lib/core/refresh_bus.dart` — `ValueNotifier<int>` tabanlı basit sinyal yolu. Tab değişiminde veya uygulama ön plana geldiğinde bütün sayfalara "verilerini tazele" sinyali gönderir; push/WebSocket altyapısına gerek olmadan veri güncelliği sağlanır.

### 8.6 Tema

`mobile/lib/core/theme.dart` — Bitlis / Van Gölü estetiğine dayalı özel renk paleti:
- **Primary**: Derin teal (`#1F6F73`)
- **Accent**: Toprak / bal tonu (`#C77F32`)
- **Surface**: Parşömen / taş (`#F5EDE0`)
- Sadece açık tema; koyu tema bilinçli olarak çıkarılmış (markanın doğal ton sistemi korunmak için).

---

## 9. En Büyük Dart Dosyaları

| Dosya | Satır Sayısı |
|-------|-------------|
| `features/lines/lines_screen.dart` | 2.957 |
| `features/lines/line_detail_screen.dart` | 1.919 |
| `features/profile/profile_screen.dart` | 1.051 |
| `features/schedules/schedules_screen.dart` | 1.046 |
| `features/auth/auth_widgets.dart` | 1.021 |
| `features/stops/stops_screen.dart` | 984 |
| `shared/widgets/news_hero.dart` | 898 |
| `features/auth/register_screen.dart` | 849 |
| `features/announcements/announcement_detail_screen.dart` | 719 |
| `features/home/home_screen.dart` | 655 |

---

## 10. Test Durumu

| Tür | Dosya | Not |
|-----|-------|-----|
| Flutter Widget Testi | `mobile/test/widget_test.dart` | Yalnızca iskelet test; içerik yok |
| Python Unit Testleri | — | Test dosyası bulunmamaktadır |

Proje kapsamında otomatik test altyapısı henüz oluşturulmamış; testler "belirtilmemiş" düzeydedir.

---

## 11. Varlıklar (Assets)

| Dosya | Konum |
|-------|-------|
| `bitlis_city.jpg` | `mobile/assets/images/` |
| `bitlis_kalesi.jpg` | `mobile/assets/images/` |
| Yüklenen medya (duyuru kapakları vb.) | `backend/media/announcements/` |
| Profil avatarları | `backend/media/avatars/` |

---

## 12. Docker ve Deployment

**`docker-compose.yml`** üç servis tanımlar:

| Servis | Image | Host Port |
|--------|-------|-----------|
| `db` | `postgres:16-alpine` | 5433 |
| `redis` | `redis:7-alpine` (persistence: AOF) | 6381 |
| `backend` | Dockerfile (Python 3.x) | 8001 |

Admin panel build artifact'i (`admin/dist/`) Docker volume ile backend container'a bind-mount edilir ve `/admin` path'inde FastAPI StaticFiles üzerinden servis edilir. Deployment `uvicorn --reload` modunda çalışır (development varsayılanı).

---

## 13. Uzak Erişim: Cloudflare Tunnel

**Dosya:** `tunnel.sh`

### 13.1 Genel Bakış

Proje, internet üzerinden erişilebilir geçici bir HTTPS adresi oluşturmak için **Cloudflare Tunnel** (`cloudflared`) kullanır. Bu yaklaşım; statik IP, port yönlendirme veya domain satın alımı gerektirmeden yerel geliştirme ortamını dış dünyaya açar.

> Benzer araçlarla (ngrok, localtunnel) aynı amaca hizmet eder; fark olarak Cloudflare altyapısı üzerinden çalışır ve ücretsiz `trycloudflare.com` alt-alan adı atar.

### 13.2 Nasıl Çalışır?

```
Geliştirici Bilgisayarı               Cloudflare Edge            Dış Kullanıcı
┌──────────────────────────┐          ┌─────────────────┐        ┌────────────┐
│  Docker Backend          │          │                 │        │            │
│  localhost:8001          │◄────────►│ trycloudflare   │◄──────►│  Tarayıcı  │
│                          │  TLS     │ .com/xxxxx      │ HTTPS  │  / Mobil   │
│  + Admin Panel /admin    │  Tünel   │                 │        │            │
└──────────────────────────┘          └─────────────────┘        └────────────┘
```

**Akış:**
1. `./tunnel.sh` çalıştırılır.
2. `caffeinate -i` komutu Mac'in uyku moduna girmesini engeller (tünel sürekli açık kalır).
3. `cloudflared tunnel --url http://localhost:8001` komutu Cloudflare altyapısına bağlanır.
4. Cloudflare otomatik olarak `https://xxxx-xxxx.trycloudflare.com` biçiminde rastgele bir geçici URL atar.
5. Script bu URL'yi çıktıdan yakalar ve:
   - Terminale `✅ ADMİN PANELİ: https://xxxx.trycloudflare.com/admin` olarak basar.
   - macOS bildirim sistemi üzerinden `osascript` ile masaüstü bildirimi gönderir.
   - URL'yi `/tmp/tunnel-url.txt` dosyasına yazar.
6. Tünel koptuğunda script 5 saniye bekleyip otomatik yeniden bağlanır (`while true` döngüsü).

### 13.3 `tunnel.sh` Tam İşlev Listesi

| İşlev | Kullanılan Komut | Açıklama |
|-------|-----------------|----------|
| Uyku modu engelleme | `caffeinate -i` | Mac ekranı kapansa da sistem uyanık kalır |
| Tünel başlatma | `cloudflared tunnel --url http://localhost:8001` | Yerel portu Cloudflare'e bağlar |
| URL yakalama | `grep -o 'https://[a-z0-9-]*\.trycloudflare\.com'` | Çıktıdan regex ile URL ayıklanır |
| Dosyaya yazma | `echo "$URL" > /tmp/tunnel-url.txt` | URL diğer script'ler tarafından okunabilir |
| Masaüstü bildirimi | `osascript -e "display notification ..."` | macOS native bildirim (ses: Glass) |
| Sinyal yönetimi | `trap cleanup SIGINT SIGTERM` | Ctrl+C ile temiz kapatma |
| Otomatik yeniden bağlanma | `while true; do ... sleep 5; done` | Kesintisiz çalışma garantisi |

### 13.4 Flutter Uygulamasında API URL Yönetimi (`mobile/lib/core/api_client.dart`)

Cloudflare Tunnel URL'si değişken olduğundan (her başlatmada farklı), Flutter uygulaması API base URL'sini **derleme zamanı sabit değişkeni** (`--dart-define`) ile alır:

```bash
# Tünel URL'si örnek: https://abc-xyz.trycloudflare.com

flutter run \
  --dart-define=API_BASE_URL=https://abc-xyz.trycloudflare.com/api/v1
```

`API_BASE_URL` geçilmezse platform'a göre otomatik yerel adres seçilir:

```dart
static String get baseUrl {
  if (_envBaseUrl.isNotEmpty) return _envBaseUrl;          // Tünel / production
  if (kIsWeb)  return 'http://localhost:8001/api/v1';      // Flutter Web
  if (isAndroid) return 'http://10.0.2.2:8001/api/v1';    // Android Emülatör
  return 'http://localhost:8001/api/v1';                   // iOS Sim / Desktop
}
```

### 13.5 Geliştirme Senaryosu — Uçtan Uca Akış

```
1. docker compose up -d          → Backend + DB + Redis başlar (port 8001)
2. ./tunnel.sh                   → Cloudflare tüneli açılır, URL alınır
3. URL kopyalanır (örn. https://abc.trycloudflare.com)
4. flutter run \
     --dart-define=API_BASE_URL=https://abc.trycloudflare.com/api/v1
                                 → Fiziksel telefon / web / emülatör tünele bağlanır
5. Admin paneli: https://abc.trycloudflare.com/admin → Tarayıcıdan erişim
```

### 13.6 Güvenlik Notu

`trycloudflare.com` URL'leri herkese açık, geçici ve tahmin edilemez adreslerdir. Üretim ortamı için:
- Kalıcı Cloudflare Tunnel (kayıtlı domain + `cloudflared` servis olarak çalıştırma) veya
- Bir VPS üzerinde reverse proxy (nginx + certbot) tercih edilmelidir.

---

*Bu belge `/Users/huseyin.ayataa/Desktop/BitlisCepte-main` proje kök dizinindeki kaynak dosyalar gerçek zamanlı okunarak oluşturulmuştur.*
