# Play Marketga chiqarish

Ikala ilova: **MID E-Card** (`uz.sudo.sudo_e_card`) va **MID Scanner** (`uz.sudo.sudo_scanner`).

## 1. Backend (majburiy)

1. PostgreSQL bilan serverga deploy qiling (`DATABASE_URL`).
2. `.env`:

```env
ENVIRONMENT=prod
SECRET_KEY=<32+ random>
ADMIN_API_KEY=<32+ random>
DATABASE_URL=postgresql+psycopg://...
SEED_DEMO=false
QR_TTL_SECONDS=30
```

3. HTTPS orqali oching (Play release cleartext HTTP’ni bloklaydi).
   Hozirgi API: `https://173-249-47-202.sslip.io`  
   Privacy: `https://173-249-47-202.sslip.io/privacy/`
4. Admin orqali tashkilot + `both`/`gate`/`enroll` skaner yarating. Skaner `apiKey` ni faqat bir marta ko‘rasiz — uni skaner qurilmasiga saqlang.

## 2. Imzo (upload keystore)

Har bir Android loyiha uchun:

```bash
keytool -genkey -v -keystore upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

`android/key.properties` yarating (`key.properties.example` dan):

```
storePassword=...
keyPassword=...
keyAlias=upload
storeFile=../upload-keystore.jks
```

`key.properties` va `.jks` ni git’ga qo‘ymang.

## 3. Release build

### E-Card (talaba/karta egasi)

```bash
cd D:\Cloude\projects\sudo_e-card
flutter pub get
flutter build appbundle --release --dart-define=API_BASE_URL=https://173-249-47-202.sslip.io
```

### Scanner (operator / turniket)

```bash
cd D:\Cloude\projects\sudo-scanner\app
flutter pub get
flutter build appbundle --release --dart-define=API_URL=https://173-249-47-202.sslip.io --dart-define=API_KEY=<skaner-kaliti>
```

AAB fayllar: `build/app/outputs/bundle/release/app-release.aab`  
Tayyor paket: `output/play-console/` (AAB + listing + signing zaxira)

## 4. Play Console

Har bir ilova uchun alohida listing:

| Maydon | E-Card | Scanner |
|--------|--------|---------|
| Package | `uz.sudo.sudo_e_card` | `uz.sudo.sudo_scanner` |
| Auditoriya | Karta egalari | Operatorlar / xavfsizlik |
| Ruxsatlar | Internet | Internet + kamera |
| Maxsus e’lon | — | Kamera: yuz/QR skaner |

Majburiy:

- Privacy Policy URL (biometriya + shaxsiy ma’lumot)
- Data safety: yuz shabloni, ism, telefon, karta identifikatorlari
- Screenshots (telefon)
- Content rating

## 5. Privacy Policy (qisqa matn, alohida sahifaga joylang)

Ilovalar kirish nazorati uchun ism, identifikator, telefon va (skanerda) yuz biometriyasini qayta ishlaydi. Ma’lumotlar tashkilot serverida saqlanadi, uchinchi tomonga sotilmaydi. Foydalanuvchi tashkilot administratori orqali o‘chirishni so‘rashi mumkin. O‘zbekiston qonunchiligiga muvofiq biometrik ma’lumotlar uchun rozilik olinadi.

## 6. Tekshiruv ro‘yxati

- [ ] Production backend HTTPS
- [ ] `ENVIRONMENT=prod`, demo seed o‘chiq
- [ ] Skaner kaliti ilova `--dart-define` orqali
- [ ] E-Card: kod bilan faollashtirish → aylanuvchi QR
- [ ] Scanner enroll: yuz → kod → E-Card’da faollashtirish
- [ ] Scanner gate: E-Card QR → ruxsat / rad
- [ ] Skrinshot E-Card’da bloklangan (Android FLAG_SECURE)
- [ ] AAB imzolangan upload keystore bilan
