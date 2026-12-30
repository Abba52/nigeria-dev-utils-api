# Nigeria Dev Utils API

A clean, free REST API of everyday Nigerian utilities for developers — **36 states + FCT (with capitals, geopolitical regions and sample LGAs), Nigerian bank codes, West Africa Time conversions, Naira formatting and phone number validation**. Built with Python 3.12 and Flask 3.1.3, with zero paid dependencies, no API keys and CORS enabled.

It also serves an **interactive API explorer** at `/` where you can click any endpoint, run it live with `fetch()`, and view pretty-printed JSON.

---

## Features

| Endpoint | What it returns |
| --- | --- |
| `GET /api/states` | All 36 states + FCT: name, slug, abbreviation, capital, geopolitical region and 5 sample LGAs. Optional `?region=` filter. |
| `GET /api/states/<slug>` | One state by slug, 2-letter abbreviation or name (e.g. `/api/states/lagos`, `/api/states/LA`, `/api/states/Akwa%20Ibom`). 404 JSON for unknown states. |
| `GET /api/banks` | 25 major Nigerian commercial and digital banks with NIBSS `bank_code` and 9-digit `nip_sort_code` (reference dataset). Optional `?type=commercial\|digital`. |
| `GET /api/time/wat` | Current West Africa Time (`Africa/Lagos`, UTC+1) plus conversions to UTC, EST, GMT and IST. Optional `?at=<ISO-8601>` to convert any moment. |
| `GET /api/format/ngn?amount=...` | Naira formatting (`₦1,500,000.00`), kobo conversion, and optional USD conversion with your own `&usd_rate=` (NGN per USD). |
| `GET /api/phone/validate?number=...` | Validates Nigerian mobile numbers in `0xxx` or `+234` form; returns normalized E.164, local format, prefix and original network operator. |
| `GET /api` | JSON index of all endpoints. |
| `GET /health` | Health check for uptime monitors and deployments. |
| `GET /` | Interactive API explorer and docs (dark navy/emerald theme). |

All errors are JSON: `{"error": "...", "message": "...", "status": 404}`.

---

## Quick start

```bash
git clone https://github.com/Abba52/nigeria-dev-utils-api.git
cd nigeria-dev-utils-api

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python app.py
```

Open **http://127.0.0.1:5000/** for the interactive explorer.

For production, any WSGI server works:

```bash
pip install gunicorn
gunicorn app:app --bind 0.0.0.0:8000
```

The app factory is `create_app()` in `app.py`, so it also runs with `flask --app app run`.

---

## API examples

### States

```bash
curl https://<your-host>/api/states
```

```json
{
  "count": 37,
  "meta": {
    "country": "Nigeria",
    "total_states": 37,
    "regions": ["North Central", "North East", "North West", "South East", "South South", "South West"],
    "note": "All 36 states plus the Federal Capital Territory (FCT). 'lgas' lists 5 sample Local Government Areas per state and is not exhaustive (Nigeria has 774 LGAs). 'region' is the geopolitical zone; 'abbreviation' is the common state code."
  },
  "states": [
    {
      "name": "Lagos",
      "slug": "lagos",
      "abbreviation": "LA",
      "capital": "Ikeja",
      "region": "South West",
      "lgas": ["Ikeja", "Eti-Osa", "Alimosho", "Lagos Island", "Ikorodu"]
    }
  ]
}
```

```bash
curl https://<your-host>/api/states/lagos
curl "https://<your-host>/api/states?region=South%20West"
curl https://<your-host>/api/states/atlantis      # 404 {"error":"state_not_found",...}
```

### Banks

```bash
curl https://<your-host>/api/banks?type=digital
```

```json
{
  "count": 7,
  "meta": {
    "country": "Nigeria",
    "types": ["commercial", "digital"],
    "note": "Reference dataset (not live): major Nigerian commercial banks and digital banks / mobile money operators. 'bank_code' is the NIBSS institution code used by payment APIs; 'nip_sort_code' is the 9-digit CBN/NIP head-office sort code where published. Codes can change and branch sort codes differ — verify against the CBN/NIBSS list before using them for live transfers."
  },
  "banks": [
    {
      "name": "Kuda",
      "slug": "kuda",
      "type": "digital",
      "bank_code": "090267",
      "nip_sort_code": null,
      "licence": "Microfinance Bank",
      "website": "https://kuda.com"
    }
  ]
}
```

### West Africa Time

```bash
curl https://<your-host>/api/time/wat
curl "https://<your-host>/api/time/wat?at=2026-12-30T12:00:00Z"
```

```json
{
  "input": "2026-12-30T12:00:00Z",
  "timezone": "Africa/Lagos",
  "abbreviation": "WAT",
  "utc_offset": "+01:00",
  "iso": "2026-12-30T13:00:00+01:00",
  "date": "2026-12-30",
  "time": "13:00:00",
  "day_of_week": "Wednesday",
  "unix": 1798632000,
  "conversions": {
    "UTC": {"iso": "2026-12-30T12:00:00+00:00", "abbreviation": "UTC", "utc_offset": "+00:00", "date": "2026-12-30", "time": "12:00:00"},
    "EST": {"iso": "2026-12-30T07:00:00-05:00", "abbreviation": "EST", "utc_offset": "-05:00", "date": "2026-12-30", "time": "07:00:00"},
    "GMT": {"iso": "2026-12-30T12:00:00+00:00", "abbreviation": "GMT", "utc_offset": "+00:00", "date": "2026-12-30", "time": "12:00:00"},
    "IST": {"iso": "2026-12-30T17:30:00+05:30", "abbreviation": "IST", "utc_offset": "+05:30", "date": "2026-12-30", "time": "17:30:00"}
  },
  "note": "Nigeria observes West Africa Time (WAT, UTC+1) all year with no daylight saving. EST here is fixed UTC-5; GMT is UTC+0; IST is India Standard Time (UTC+5:30)."
}
```

A time passed to `at` without an offset is treated as WAT.

### Naira formatting

```bash
curl "https://<your-host>/api/format/ngn?amount=1500000"
curl "https://<your-host>/api/format/ngn?amount=1500000&usd_rate=1580"
```

```json
{
  "input": "1500000",
  "currency": "NGN",
  "amount": 1500000.0,
  "formatted": "₦1,500,000.00",
  "formatted_code": "NGN 1,500,000.00",
  "kobo": 150000000,
  "usd": {
    "rate": 1580.0,
    "value": 949.37,
    "formatted": "$949.37",
    "note": "Converted with the custom usd_rate you supplied; not a live exchange rate."
  }
}
```

`amount` accepts commas and a leading `₦` or `NGN` (`1,500.50`, `₦2,000`). Rounding is half-up to the kobo. Negative amounts format as `-₦50.00`. Invalid or missing input returns a 400 JSON error.

### Phone validation

```bash
curl "https://<your-host>/api/phone/validate?number=08031234567"
curl "https://<your-host>/api/phone/validate?number=%2B234%20803%20123%204567"
```

```json
{
  "input": "+234 803 123 4567",
  "valid": true,
  "normalized": {
    "e164": "+2348031234567",
    "local": "08031234567",
    "msisdn": "2348031234567"
  },
  "country_code": "234",
  "prefix": "0803",
  "network": "MTN",
  "network_note": "Based on the Nigerian Communications Commission (NCC) mobile number allocation table. Mobile number portability (MNP) means the current network may differ from the prefix's original operator."
}
```

An invalid number returns HTTP 200 with `"valid": false` and a human-readable `reason`. Missing parameter returns 400.

Recognised networks and prefixes (NCC allocation table):

| Network | Prefixes |
| --- | --- |
| MTN | 0703, 0704, 0706, 0707, 0803, 0806, 0810, 0813, 0814, 0816, 0903, 0906, 0913, 0916 |
| Airtel | 0701, 0708, 0802, 0808, 0812, 0901, 0902, 0904, 0907, 0911, 0912 |
| Glo | 0705, 0805, 0807, 0811, 0815, 0905, 0915 |
| 9mobile | 0809, 0817, 0818, 0908, 0909 |
| Mafab | 0801 |
| M-Tel (nTel) | 0804 |

---

## Project structure

```
nigeria-dev-utils-api/
├── app.py                # Flask app factory, datasets, routes and the explorer HTML
├── tests/
│   └── test_api.py       # 46 unittest cases covering every endpoint and edge case
├── requirements.txt      # Flask==3.1.3
├── .gitignore
├── LICENSE               # MIT
└── README.md
```

## Running the tests

```bash
python -m unittest discover -s tests -v
# or, if you have pytest:
python -m pytest tests -v
```

---

## Data notes

- **States**: all 36 states plus the Federal Capital Territory, with official capitals and the six geopolitical zones. Each state carries 5 real sample LGAs — a sample, not the full 774-LGA list. Abbreviations are the commonly used state codes.
- **Banks**: a hand-curated reference dataset of 25 commercial and digital banks. `bank_code` is the NIBSS institution code used by Nigerian payment APIs; `nip_sort_code` is the published 9-digit CBN/NIP head-office sort code where one exists. Codes change and branch sort codes vary — **always confirm against the CBN/NIBSS bank list before moving money.**
- **Time**: computed with Python's `zoneinfo`/fixed offsets. Nigeria has no daylight saving, so WAT is always UTC+1. `EST` is fixed UTC-5 (US Eastern observes DST in summer).
- **USD conversion**: uses only the `usd_rate` you pass in; the API does not fetch live exchange rates.
- **Phone**: validation follows the NCC mobile number allocation table (Dec 2023), so unallocated/withdrawn prefixes and landlines are rejected. Mobile number portability means the original operator may differ from the current one.

## Built by

Mohammad Lawal — [@Abba52](https://github.com/Abba52) · [Portfolio](https://abba52.github.io)

MIT licensed — see [LICENSE](LICENSE).
