# TIFA contest approval → Google Sheets

Only contest submissions use this export. Brand and Spectre stay group-only.
Group administrators approve or reject on the original contest post. A rejection
keeps the post and does not notify the applicant or send anything to Sheets.
Approval is saved before export. Failures remain pending and retry every 30 s.
Application codes and reserved rows prevent duplicates after network timeouts.

Target: https://docs.google.com/spreadsheets/d/13-pgBhxvLaxwuZHdh675dbdgVEzVKo3YuUD8b7FjwNc/edit
Tab: `Лист1`. The receiver initializes an empty tab with:
`Ariza kodi | Ism-familiya | Telefon | Buyurtmalar soni | Sana`.
An existing nonmatching header stops writes; no existing data is overwritten.

## Connect once

1. In the target workbook open Extensions → Apps Script. Use a separate project,
   paste `integrations/konkurs_sheets.gs`, and save.
2. Add private Script property `SHEETS_SECRET`: a random 32–256 character value
   using letters, digits, underscore or hyphen. Keep it private.
3. Deploy as a Web app, execute as yourself, accessible to Anyone. The endpoint
   accepts only signed, timestamped contest payloads; the sheet itself need not
   be public. Authorize Sheets access and copy the `/exec` deployment URL.
4. On the VPS run `venv/bin/python scripts/configure_konkurs_sheets.py`. Enter
   the `/exec` URL and the same secret (hidden input). Restart `tifabot`.
5. Submit a new test contest application, approve its original group post, and
   verify one row and `Google Sheetsga yozildi` status. Repeated clicks/retries
   must not create another row. An unapproved or rejected post must add no row.

Updating files or restarting does not clear persistence. Old contest messages
created before this feature have no review buttons; this change does not scan
or rewrite old group history. Approved posts remain queued if Google is not
configured yet. Do not remove persistence to clear a pending export.
