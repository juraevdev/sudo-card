# UzNext E-Card Access API

Ko‘p tashkilotli kirish nazorati: yuz orqali enroll, qurilmaga faollashtirish, aylanuvchi QR.

## Ishga tushirish

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Docs: http://127.0.0.1:8000/docs  
Test: `pip install -r requirements-dev.txt && pytest`

ONNX yuz modellari `backend/models/` da (yo‘q bo‘lsa birinchi ishga tushirishda yuklanadi).

## Demo (`ENVIRONMENT=dev`)

| Maydon | Qiymat |
|--------|--------|
| Login | `SA-104237` / `park2026` |
| Skaner | `dev-scanner-key` (mode `both`) |

## API qisqacha

- `POST /auth/login`, `POST /auth/activate` (faollashtirish kodi)
- `GET /card/me`, `GET /card/me/qr`, `GET /cards/me`
- `POST /access/verify` + `X-Scanner-Key`
- `GET /enroll/me`, `POST /enroll/scan`, `POST /enroll/register`
- `POST /admin/...` + `X-Admin-Key`

Batafsil: loyiha ildizidagi README va PLAY_STORE.md
