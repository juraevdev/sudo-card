# UzNext E-Card

Universal access e-card: Flutter ilova + FastAPI backend. Universitet, kutubxona, IT park va boshqa markazlar uchun.

## Oqim

1. **Skaner (enroll)** — yuzni skanerlaydi, ma’lumot kiritadi → karta + faollashtirish kodi  
2. **E-Card ilova** — kodni kiritadi → karta shu telefonga bog‘lanadi  
3. **E-Card** — har 30 soniyada yangilanadigan QR ko‘rsatadi  
4. **Skaner (gate)** — QR’ni o‘qiydi → `/access/verify` → ruxsat/rad + rasm  

Skaner ilovasi: `D:\Cloude\projects\sudo-scanner` (shu backend’ga ulanadi).

## Tezkor start

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Demo login: `SA-104237` / `park2026`  
Demo skaner kaliti: `dev-scanner-key`  
Docs: http://127.0.0.1:8000/docs

### E-Card (Flutter)

```bash
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

### Scanner (Flutter)

```bash
cd ..\sudo-scanner\app
flutter pub get
flutter run --dart-define=API_URL=http://10.0.2.2:8000 --dart-define=API_KEY=dev-scanner-key
```

## Play Market

Ko‘rsatmalar: [PLAY_STORE.md](PLAY_STORE.md)
