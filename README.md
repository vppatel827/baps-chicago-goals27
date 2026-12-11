# 2027 Goals Workshop display

Static page (no server). It reads a Google Sheet and shows the projector screens: ideas, scoring QR and count, timer, top 5 reveal, and wing plans.

- `index.html`: the page. Open it from GitHub Pages or straight from the file.
- `config.js`: optional. Put the sheet ID here, or use the page's Connect box.
- `qrcode.js`: QR code library (Kazuhiko Arase, MIT).
- `Code.gs`: Google Apps Script for the sheet. Adds the Workshop menu.
- `SETUP.md`: step by step.

Host with GitHub Pages: Settings > Pages > Deploy from branch > main, root.
