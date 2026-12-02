# Changelog

## 1.2.0 — qisqa haydovchi formasi
- "Ulanish uchun ariza" endi faqat telefon raqami, prava old tomoni,
  texpasport old va orqa tomonini so'raydi; oxirgi rasmdan keyin ariza
  darhol yuboriladi. Pasport, prava orqasi, selfie, litsenziya, 4 ta mashina
  rasmi va davlat raqami olib tashlandi.
- Yuborish xato bo'lsa, rasmlarni qayta yubormasdan «🔁 Qayta yuborish» tugmasi.
- Eski formani to'ldirayotganlar keyingi yetishmayotgan hujjatdan davom etadi.
- Yo'riqnoma kartalari 01/03–03/03; operator kartasida raqam qatori faqat
  eski arizalarda ko'rinadi.
- Warmup endi bo'sh `DRIVER_GROUP_1` bo'lsa Toshkent guruhidan foydalanadi.
- Brend va Spectre formalari o'zgarmadi.

## 1.1.0 — TIFABOT (HUMOBOT `6639154` asosida)

### Tuzatilgan xatolar
- `bot/config.py`: `DRIVER_GROUP_1/2` yoki `BRAND_GROUP` bo'lmasa bot `KeyError`
  bilan yiqilardi. Endi ular ixtiyoriy; token yo'q bo'lsa aniq xabar bilan to'xtaydi.
- `bot/main.py`: holat fayli joriy papkaga (`.`) yozilardi, hisoblagich va
  marshrutlar esa loyiha papkasiga. Endi hammasi bitta `PERSIST_DIR`/loyiha papkasida.
- `bot/handlers/brand.py`: telefon tekshiruvi deyarli har qanday matnni
  qabul qilardi (`1234567`). Endi haydovchi formasidagi kabi `998XXXXXXXXX`.
- Yil chegarasi `2030` qattiq yozilgan edi; endi joriy yil + 1.
- Davlat raqami: bo'shliq/chiziqcha olib tashlanadi, kirill `А В С ...` lotinga
  o'giriladi, faqat lotin harf va raqam qabul qilinadi (haydovchi va Brend uchun bir xil).
- `bot/application_ids.py`: SQLite ulanishi yopilmasdi (`with` faqat commit qiladi).
- `bot/brand_review.py`: arizachi botni bloklagan yoki xabar qo'lda o'chirilgan
  bo'lsa, har 30 soniyada cheksiz qayta urinish va ogohlantirish logi bo'lardi.
  Endi ~30 daqiqadan keyin to'xtaydi.
- Operator/arizachiga ichki xato matni (`{error}`) ko'rsatilardi; endi umumiy xabar.
- `require_region` ichidagi o'lik kod, ishlatilmagan importlar olib tashlandi.

### Yaxshilanishlar
- Umumiy `bot/validation.py` (telefon, raqam, yil) va unga testlar.
- Har bir shaxsiy xabar/forma qadami INFO darajasida loglanardi — DEBUG ga tushirildi.
- Kutilmagan xatolarda kod joyi (traceback) loglanadi, xato matnisiz.
- Ishlatilmaydigan Replit/TypeScript (pnpm, Express, Drizzle, React mockup) qoliplari olib tashlandi.
- `.env.example` barcha o'zgaruvchilar bilan to'ldirildi.
- `deploy.sh`: xizmat nomi `SERVICE_NAME` (standart `tifabot`), bo'sh token tekshiruvi.
- `pyproject.toml` to'g'rilandi, ruff sozlamasi, GitHub Actions CI.
- `docs/ARCHITECTURE.md` — struktura va oqim tavsifi.
