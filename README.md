# TIFABOT

Taksopark uchun Telegram bot: haydovchilarni ulash, avtomobilni brendlash va
Spectre Energy va Konkurs arizalari. Shahar tanlash talab qilinmaydi. Tuzilish va ma'lumot oqimi:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). O'zgarishlar: [CHANGELOG.md](CHANGELOG.md).

## Imkoniyatlar

- /start orqali bevosita asosiy menyu; shahar tanlash va hududni almashtirish yo‘q.
- **Ulanish uchun ariza**: telefon raqami → prava old tomoni → texpasport old
  tomoni → texpasport orqa tomoni. Ariza `TF-000001` kodi bilan operatorga ketadi.
- **Brend** va **Spectre Energy** arizalari: ism, telefon, model, yil, rang,
  davlat raqami. Admin guruhda tasdiqlaydi yoki rad etadi; tasdiqlanganlari
  ixtiyoriy ravishda Google Sheetsga yoziladi.
- Barcha arizalar bitta guruhga tushadi (`APPLICATION_GROUP`).
- `BRAND_APPLICATION_GROUP` va `SPECTRE_APPLICATION_GROUP` kiritilsa,
  ikkala shaharning arizalari turiga mos alohida guruhga boradi.
- **Konkurs🎁**: ism-familiya → telefon →
  faqat `100` tugmasi → sana (`kun.oy.yil`). `KONKURS_GROUP` ga oddiy matn
  yuboriladi; tasdiqlash tugmalari va Google Sheets eksporti yo'q.
- Haydovchi arizasi tugmalari: ✅ Tayyor (arxivga ko'chirish), Jarayonda,
  📦 ZIP yuklab olish.
- Hujjatlardan ma'lumotni faqat serverning o'zida o'qish (OCR), bulutli AI yo'q.
- Shifrlangan holat fayli, uzilishdan keyin davom etadigan yuborish va ko'chirish.

## O'rnatish

Python 3.11+:

```sh
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env          # token, guruh ID va aloqa ma'lumotlarini kiriting
set -a; . ./.env; set +a
venv/bin/python -m bot.main
```

Linux serverda (systemd): `sudo bash deploy.sh` — `tifabot.service` ni
o'rnatadi va qayta ishga tushiradi. Bitta token bilan faqat bitta bot ishlashi kerak.

Guruhni terminaldan ham sozlash mumkin:

```sh
venv/bin/python -m bot.configure single --application=-1001234567890
venv/bin/python -m bot.configure check --scope single
```

Turlarni ajratish uchun `single` buyrug'iga `--brand=-ID`, `--spectre=-ID`,
`--konkurs=-ID`, `--archive=-ID` parametrlarini ham qo'shing.

Bot ariza guruhi va arxiv guruhida administrator bo'lishi va
xabarlarni o'chirish huquqiga ega bo'lishi kerak. Obuna kanali ixtiyoriy:
`SUBSCRIPTION_CHANNEL_ID` bo'sh bo'lsa, obuna talab qilinmaydi. Yopiq kanal
uchun raqamli ID va `SUBSCRIPTION_CHANNEL_URL` taklif havolasini kiriting.

## Kompaniya ma'lumotlari

Nom, telefon, Telegram, kanal, Instagram va ofis manzillari `.env` dagi
`BRAND_NAME`, `SUPPORT_PHONE`, `TASHKENT_CONTACT_*`, `NAMANGAN_CONTACT_*`,
`TASHKENT_OFFICE_*`, `NAMANGAN_OFFICE_*` orqali beriladi (`bot/branding.py`).
Bo'sh maydonlar xabarlarda ko'rsatilmaydi. Ofis rasmini qo'shish uchun
`bot/templates/office.png` (Namangan) va `office_tashkent.png` fayllarini qo'ying.

## Tekshiruv

```sh
pip install ruff
ruff check bot scripts tests
TELEGRAM_BOT_TOKEN=123:offline venv/bin/python -m unittest discover -s tests -v
```

Testlar Telegramga ulanmaydi. GitHub Actions har push'da shularni ishga tushiradi.

## Hujjat OCR

`DOCUMENT_OCR_BACKEND`:

- `fast` (standart) — Tesseract: `sudo bash scripts/setup_fast_ocr.sh`
- `rapid` — RapidOCR ONNX, aniqroq: `sudo bash scripts/setup_neural_ocr.sh`
- `ollama` — sekin mahalliy model: `sudo bash scripts/setup_local_ocr.sh`

Skriptlar `.env` ni yangilaydi va `tifabot` xizmatini qayta ishga tushiradi
(boshqa nom uchun `SERVICE_NAME=...`). Rasmlar diskka yozilmaydi, ishchi jarayon
tarmoqsiz ishlaydi. O'qilgan qiymatlar faqat yordamchi: operator ularni asl
rasm bilan solishtirishi shart. `DOCUMENT_AI_ENABLED=0` OCR'ni butunlay o'chiradi.

## Google Sheets

Brend/Spectre arizalari faqat admin tasdiqlagandan keyin yoziladi. Sozlash:
[BRAND_SHEETS_SETUP.md](BRAND_SHEETS_SETUP.md).

## Zaxira nusxa

```sh
venv/bin/python scripts/backup_state.py              # ~/tifabot-backups/*.enc
venv/bin/python scripts/backup_state.py --verify FILE
venv/bin/python scripts/backup_state.py --verify FILE --restore-to NEW_DIR
```

Zaxirada `.env`, shifrlangan holat, uning kaliti va ariza hisoblagichi bor.
Parolsiz yoki `bot_persistence.key` siz holatni tiklab bo'lmaydi — kalitni
alohida saqlang. Holat, kalit va `.env` ni hech qachon gitga yuklamang.
