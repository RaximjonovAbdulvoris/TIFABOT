# Changelog

## 2.1.0
- Haydovchi arizasidan «📷 Chala rasm», «🚕 Boshqa park» va «🗑 O‘chirish»
  tugmalari olib tashlandi. Qolgan tugmalar: ✅ Tayyor, Jarayonda, 📦 ZIP.
  `INCOMPLETE_GROUP` / `OTHER_PARK_GROUP` sozlamalari endi kerak emas.

## 2.0.0
- Barcha arizalar (Ulanish, Brend, Spectre; ikkala shahar) bitta
  `APPLICATION_GROUP` guruhiga tushadi; arxiv ham bitta (`ARCHIVE_GROUP`).
  `python -m bot.configure single` buyrug'i qo'shildi.
- Kompaniya nomi, telefon, Telegram, kanal, Instagram va ofis manzillari
  `bot/branding.py` / `.env` orqali sozlanadi; bo'sh maydonlar ko'rsatilmaydi.
- Obuna kanali ixtiyoriy (`SUBSCRIPTION_CHANNEL_ID`, `SUBSCRIPTION_CHANNEL_URL`).
- Ariza kodi `TF-000001` formatida.
- Test-server skriptlari olib tashlandi; OCR o'rnatish skriptlari `.env` va
  `tifabot` xizmati bilan ishlaydi; zaxira skripti `scripts/backup_state.py`.

## 1.2.0
- "Ulanish uchun ariza" faqat telefon raqami, prava old tomoni, texpasport
  old va orqa tomonini so'raydi; oxirgi rasmdan keyin ariza darhol yuboriladi.
- Yuborish xato bo'lsa «🔁 Qayta yuborish» tugmasi.
- Brend va Spectre formalari o'zgarmadi.

## 1.1.0
- Telefon, davlat raqami va yil tekshiruvi (`bot/validation.py`).
- Guruh sozlamalari bo'lmasa bot yiqilmaydi; holat fayllari bitta papkada.
- SQLite ulanishi yopiladi; Brend qarorlarini sinxronlash cheksiz takrorlanmaydi.
- Foydalanuvchiga ichki xato matni ko'rsatilmaydi; shaxsiy xabarlar loglanmaydi.
- `.env.example`, `deploy.sh` (`SERVICE_NAME`), CI, `docs/ARCHITECTURE.md`.
