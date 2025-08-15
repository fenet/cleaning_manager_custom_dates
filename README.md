# Cleaning Manager — Custom Dates Bulk Repeat (Flask + SQLite3)

## Quick start
```bash
cd cleaning_manager_custom_dates
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000/

## Features
- Add cleaners
- Bulk add jobs for **custom dates** (comma or newline separated)
- Each date × cleaner creates its own job row (accurate reporting)


## Internationalization (English/Deutsch)

This project has been enhanced with Flask-Babel.

- Default locale: **en**
- Available: **en**, **de**
- Language switcher: top-right in the navbar (English / Deutsch)

### Run locally
```bash
pip install -r requirements.txt
export FLASK_APP=app.py
flask run
```
(Or `python app.py`)

### Translate
Edit the PO files under `translations/{en,de}/LC_MESSAGES/messages.po` and recompile if you add strings.
If you change strings, recompile with:
```bash
# optional: using msgfmt if available
msgfmt translations/de/LC_MESSAGES/messages.po -o translations/de/LC_MESSAGES/messages.mo
msgfmt translations/en/LC_MESSAGES/messages.po -o translations/en/LC_MESSAGES/messages.mo
```
