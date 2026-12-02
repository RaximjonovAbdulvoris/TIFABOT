# TIFABOT arxitekturasi

Taksopark uchun Telegram bot. Haydovchilar shu bot orqali
ulanish, avtomobilni brendlash va Spectre Energy uchun ariza yuboradi;
operatorlar arizalarni Telegram guruhlarida ko'rib chiqadi.

## 1. Texnologiyalar

| Qatlam | Nima ishlatilgan |
|---|---|
| Til | Python 3.11+ (asyncio) |
| Telegram | python-telegram-bot 21.6, long polling (`run_polling`) |
| Holat (state) | PTB `PicklePersistence` → `SecurePersistence` (Fernet bilan shifrlangan bitta fayl) |
| Ariza raqamlari | SQLite (`application_numbers.sqlite3`), `TF-000001` formatida |
| Rasmlar | Telegram `file_id` lar; rasmlar diskka yozilmaydi |
| OCR (ixtiyoriy) | Faqat mahalliy: Tesseract (`fast`), RapidOCR ONNX (`rapid`), Ollama qwen2.5vl (`ollama`) |
| Google Sheets | Ixtiyoriy, imzolangan (HMAC-SHA256) Apps Script webhook |
| Server | Linux + systemd (`deploy.sh`), `.env` orqali sozlama |
| CI | GitHub Actions: ruff + oflayn testlar |

Ma'lumotlar bazasi serveri, web-server yoki Docker yo'q: bot bitta jarayon,
holat `PERSIST_DIR` papkasidagi fayllarda saqlanadi.

## 2. Papkalar

```
bot/
  main.py               kirish nuqtasi: handlerlar, job queue, polling
  config.py             token (env)
  branding.py           kompaniya nomi, telefon, aloqa va ofis ma'lumotlari
  regions.py            ariza → guruh marshrutlash (APPLICATION_GROUP yoki shahar guruhlari)
  route_settings.py     bot_routes.json: terminaldan kiritilgan guruh IDlari
  configure.py          `python -m bot.configure single|tashkent|namangan|show|check`
  subscription.py       kanal/guruhga a'zolik tekshiruvi
  validation.py         telefon, davlat raqami, yil normalizatsiyasi
  application_ids.py    TF-000001 ketma-ket raqamlar (SQLite)
  secure_persistence.py shifrlangan holat fayli + kalit (0600)
  handlers/
    start.py            /start, shahar tanlash, menyu, aloqa, ofis manzili
    driver.py           haydovchi arizasi: telefon + 3 ta hujjat rasmi
    brand.py            Brend va Spectre arizasi
    operator.py         operator tugmalari, arxiv, izoh/javob relay
  brand_review.py       Brend/Spectre uchun "Tasdiqlansin / To'g'ri kelmadi"
  brand_sheets.py       tasdiqlangan arizalarni Google Sheetsga navbat bilan yuborish
  queue_moves.py        "Chala rasm" / "Boshqa park" guruhlariga xavfsiz ko'chirish
  background_ocr.py     OCR navbati, qayta urinish, operator kartasini yangilash
  document_ocr.py, fast_ocr.py, neural_ocr*.py, ocr_sandbox.py   OCR dvigatellari
  application_download.py  arizani ZIP qilib yuborish
  presentation.py, premium_emoji.py, template_cards.py, warmup.py  ko'rinish
integrations/brand_sheets.gs   Google Apps Script qabul qiluvchi
scripts/                 test bot, OCR o'rnatish, zaxira nusxa, tekshiruv skriptlari
tests/                   unittest (Telegram'ga ulanmaydi, hammasi mock)
deploy.sh                systemd xizmatini o'rnatish/yangilash
```

## 3. Foydalanuvchi oqimi

1. `/start` → shahar tanlash (Toshkent / Namangan) → tasdiqlash.
   Obuna kanali (va Namangan uchun qo'shimcha guruh) sozlangan bo'lsa, avval obuna tekshiriladi.
2. Menyu: Ulanish uchun ariza, Brend ariza, Spectre Energyga ariza,
   Bog'lanish, Ofis manzili, Hududni almashtirish.
3. **Haydovchi** (Ulanish uchun ariza): telefon → ogohlantirish (rozilik) →
   prava old tomoni → texpasport old tomoni → texpasport orqa tomoni →
   ariza darhol yuboriladi. Pasport, prava orqasi, selfie, litsenziya,
   mashina rasmlari va davlat raqami endi so'ralmaydi. Yangilanishdan oldin
   boshlangan formalar keyingi yetishmayotgan hujjatdan davom etadi.
4. **Brend / Spectre**: ism → telefon → model → yil → rang → davlat raqami.
5. Ariza yuborilgach foydalanuvchi `TF-xxxxxx` kodini oladi. Shahar ariza matnida ko'rsatiladi.

Barcha formalar bitta `ConversationHandler` ichida (`application_form`),
shuning uchun bir vaqtda ikki forma ochilmaydi. Holat persistence orqali
qayta ishga tushirishdan keyin ham saqlanadi.

## 4. Operator tomoni

Barcha arizalar bitta guruhga (`APPLICATION_GROUP`) tushadi.

**Haydovchi arizasi**: 3 ta rasmli albom + boshqaruv kartasi. Tugmalar (faqat guruh adminlari uchun):

- ✅ Tayyor — arxiv guruhiga nusxalaydi, tasdiqlangach asl xabarlarni o'chiradi, arizachiga xabar beradi.
- 🔴/🟡 Jarayonda — holatni almashtiradi.
- 📷 Chala rasm / 🚕 Boshqa park — arizani alohida navbat guruhiga ko'chiradi, keyin arizachiga tayyor matn yuboradi.
- 🗑 O'chirish — faqat shu ariza xabarlarini o'chiradi.
- 📦 Hujjatlarni yuklab olish — rasmlarni ZIP qilib yuboradi.

Har bir qadam "checkpoint" bilan saqlanadi: nusxa tasdiqlanmaguncha asl xabar
o'chirilmaydi, takror bosilganda allaqachon yuborilgan rasmlar qayta yuborilmaydi.

**Brend/Spectre arizasi** bitta xabar bo'lib tushadi, admin
"Tasdiqlansin" yoki "To'g'ri kelmadi" bosadi. Tasdiqlangani Google Sheets
navbatiga qo'shiladi (har 30 soniyada yuboriladi), rad etilgani o'chiriladi va
arizachiga xabar boriladi.

## 5. Fon vazifalari (job queue)

| Vazifa | Davriylik | Ish |
|---|---|---|
| `resume_pending` | 15 s | to'xtab qolgan OCR vazifalarini qayta boshlash |
| `brand_sheets.flush` | 30 s | Sheets navbati + Brend qarorlarini guruh/arizachiga sinxronlash |
| `refresh_operator_controls` | start + 2 s | eski Brend/Spectre tugmalarini olib tashlash |

## 6. Xavfsizlik

- Token va guruh IDlari faqat `.env` / `bot_routes.json` da, gitga tushmaydi.
- Holat fayli Fernet bilan shifrlangan, kalit `bot_persistence.key` (0600). Kalitni alohida zaxiralang.
- OCR faqat serverning o'zida; Ollama faqat `127.0.0.1`, RapidOCR worker tarmoqsiz (seccomp).
- Loglarga hujjat matni va token yozilmaydi; kutilmagan xatolar uchun faqat xato turi va kod joyi yoziladi.
- Sheets webhook HMAC imzo bilan, faqat `script.google.com` manziliga.

## 7. Sozlash va ishga tushirish

```sh
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env            # tokenni va guruh IDlarini kiriting
venv/bin/python -m bot.configure single --application=-100...
venv/bin/python -m bot.configure check
sudo bash deploy.sh             # tifabot.service
journalctl -u tifabot -f
```

Bitta token bilan ikki bot bir vaqtda ishlamasin (Telegram `Conflict` beradi).
