# Backend – FastAPI

## Voraussetzungen

- [Python 3.10+](https://www.python.org/downloads/)
- PostgreSQL installiert & gestartet

## Setup

1. **Python Version prüfen**  
   Prüfe mit:

   ```bash
   python --version

   ```

2. **Benötigte Pakete installieren**

   ```bash
   cd backend
   # Install dependencies
   pip install -r requirements.txt
   python -m spacy download en_core_web_sm # spaCy Sprachmodell
   playwright install chromium

   # Start the development server
   uvicorn app.main:app --reload
   ```

3. **Server starten**

   ```bash
   uvicorn app.main:app --reload
   ```

   in Windows:

   ```bash
   uvicorn app.main:app
   ```

Danach kannst du die Anwendung im Browser öffnen: 

- http://127.0.0.1:8000

4. **Webscraper nutzen**
1. save: Holt den neuesten Snapshot der FDA-Seite von Archive.org und speichert ihn als HTML-Datei.
   ```bash
   $env:PYTHONPATH="." ; python .\app\services\fda_scraping.py save
   ```
1. archive: Holt einen Snapshot für ein bestimmtes Datum (Format: JahrMonatTag) und speichert ihn als HTML-Datei.
   ```bash
   $env:PYTHONPATH="." ; python .\app\services\fda_scraping.py archive <YYYYMMDD>
   ```
   Getestet wurden: 20210205, 20220217, 20230221, 20240407, 20250422
1. diff: Vergleicht zwei gespeicherte HTML-Dateien (nur den Block, der per CSS-Selector main extrahiert wird) und speichert das Ergebnis als Unified-Diff-Textdatei.
   ```bash
   $env:PYTHONPATH="." ; python .\app\services\fda_scraping.py diff <old.html> <new.html>
   ```
1. extract: Extrahiert aus einer HTML-Datei den Block, der per CSS-Selector main gefunden wird, und gibt ihn aus.
   ```bash
   $env:PYTHONPATH="." ; python .\app\services\fda_scraping.py extract <file.html>
   ```

## 🌐 API-Dokumentation

Nach dem Start erreichst du die Anwendung unter:

- Swagger UI: (http://127.0.0.1:8000/docs)

## Features

- JWT-Authentifizierung(/login)
- Strukturierter Dateivergleich(JSON,PDF,TXT,HTML)
