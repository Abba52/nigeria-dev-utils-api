"""
Nigeria Dev Utils API
=====================

A small, dependency-light Flask REST API that gives developers handy,
accurate Nigerian utilities:

  GET /api/states                All 36 states + FCT (capital, region, sample LGAs)
  GET /api/states/<slug>         One state by slug, abbreviation or name
  GET /api/banks                 Major Nigerian commercial & digital banks (reference)
  GET /api/time/wat              Current West Africa Time + conversions (UTC/EST/GMT/IST)
  GET /api/format/ngn            NGN money formatting, kobo conversion, optional USD
  GET /api/phone/validate        Validate + normalize Nigerian mobile numbers

Plus an interactive API explorer at "/".

Run locally:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000/

Author: Mohammad Lawal (@Abba52) — https://github.com/Abba52
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from flask import Flask, Response, jsonify, request
from flask.wrappers import Response as FlaskResponse

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# Data: 36 states + FCT
# ---------------------------------------------------------------------------
# Each entry: (name, abbreviation, capital, geopolitical region, sample LGAs)
# "lgas" holds 5 real LGAs per state as a sample, not the full list
# (Nigeria has 774 Local Government Areas in total).

_STATE_ROWS: list[tuple[str, str, str, str, list[str]]] = [
    # North Central
    ("Benue", "BE", "Makurdi", "North Central", ["Makurdi", "Gboko", "Otukpo", "Katsina-Ala", "Vandeikya"]),
    ("FCT", "FC", "Abuja", "North Central", ["Abuja Municipal", "Bwari", "Gwagwalada", "Kuje", "Kwali"]),
    ("Kogi", "KO", "Lokoja", "North Central", ["Lokoja", "Okene", "Kabba/Bunu", "Idah", "Ajaokuta"]),
    ("Kwara", "KW", "Ilorin", "North Central", ["Ilorin West", "Ilorin East", "Ilorin South", "Offa", "Asa"]),
    ("Nasarawa", "NA", "Lafia", "North Central", ["Lafia", "Keffi", "Karu", "Akwanga", "Wamba"]),
    ("Niger", "NI", "Minna", "North Central", ["Chanchaga", "Bosso", "Suleja", "Bida", "Kontagora"]),
    ("Plateau", "PL", "Jos", "North Central", ["Jos North", "Jos South", "Jos East", "Barkin Ladi", "Pankshin"]),
    # North East
    ("Adamawa", "AD", "Yola", "North East", ["Yola North", "Yola South", "Mubi North", "Mubi South", "Numan"]),
    ("Bauchi", "BA", "Bauchi", "North East", ["Bauchi", "Katagum", "Ningi", "Tafawa Balewa", "Toro"]),
    ("Borno", "BO", "Maiduguri", "North East", ["Maiduguri", "Jere", "Biu", "Bama", "Gwoza"]),
    ("Gombe", "GO", "Gombe", "North East", ["Gombe", "Akko", "Billiri", "Dukku", "Yamaltu/Deba"]),
    ("Taraba", "TA", "Jalingo", "North East", ["Jalingo", "Wukari", "Bali", "Gassol", "Takum"]),
    ("Yobe", "YO", "Damaturu", "North East", ["Damaturu", "Potiskum", "Nguru", "Bade", "Geidam"]),
    # North West
    ("Jigawa", "JI", "Dutse", "North West", ["Dutse", "Hadejia", "Gumel", "Kazaure", "Birnin Kudu"]),
    ("Kaduna", "KD", "Kaduna", "North West", ["Kaduna North", "Kaduna South", "Chikun", "Zaria", "Igabi"]),
    ("Kano", "KN", "Kano", "North West", ["Kano Municipal", "Fagge", "Dala", "Nasarawa", "Ungogo"]),
    ("Katsina", "KT", "Katsina", "North West", ["Katsina", "Funtua", "Daura", "Dutsin-Ma", "Malumfashi"]),
    ("Kebbi", "KE", "Birnin Kebbi", "North West", ["Birnin Kebbi", "Argungu", "Jega", "Zuru", "Yauri"]),
    ("Sokoto", "SO", "Sokoto", "North West", ["Sokoto North", "Sokoto South", "Wamako", "Bodinga", "Tambuwal"]),
    ("Zamfara", "ZA", "Gusau", "North West", ["Gusau", "Kaura Namoda", "Talata Mafara", "Anka", "Bungudu"]),
    # South East
    ("Abia", "AB", "Umuahia", "South East", ["Aba North", "Aba South", "Ohafia", "Umuahia North", "Umuahia South"]),
    ("Anambra", "AN", "Awka", "South East", ["Awka South", "Onitsha North", "Onitsha South", "Nnewi North", "Idemili North"]),
    ("Ebonyi", "EB", "Abakaliki", "South East", ["Abakaliki", "Afikpo North", "Ikwo", "Ezza South", "Ishielu"]),
    ("Enugu", "EN", "Enugu", "South East", ["Enugu North", "Enugu South", "Nsukka", "Udi", "Nkanu West"]),
    ("Imo", "IM", "Owerri", "South East", ["Owerri Municipal", "Owerri North", "Owerri West", "Okigwe", "Orlu"]),
    # South South
    ("Akwa Ibom", "AK", "Uyo", "South South", ["Uyo", "Eket", "Ikot Ekpene", "Oron", "Abak"]),
    ("Bayelsa", "BY", "Yenagoa", "South South", ["Yenagoa", "Sagbama", "Ogbia", "Nembe", "Southern Ijaw"]),
    ("Cross River", "CR", "Calabar", "South South", ["Calabar Municipal", "Calabar South", "Ikom", "Ogoja", "Obudu"]),
    ("Delta", "DE", "Asaba", "South South", ["Oshimili South", "Warri South", "Sapele", "Ughelli North", "Uvwie"]),
    ("Edo", "ED", "Benin City", "South South", ["Oredo", "Ikpoba-Okha", "Egor", "Esan West", "Etsako West"]),
    ("Rivers", "RI", "Port Harcourt", "South South", ["Port Harcourt", "Obio/Akpor", "Eleme", "Bonny", "Ikwerre"]),
    # South West
    ("Ekiti", "EK", "Ado Ekiti", "South West", ["Ado Ekiti", "Ikere", "Ikole", "Ijero", "Oye"]),
    ("Lagos", "LA", "Ikeja", "South West", ["Ikeja", "Eti-Osa", "Alimosho", "Lagos Island", "Ikorodu"]),
    ("Ogun", "OG", "Abeokuta", "South West", ["Abeokuta South", "Ado-Odo/Ota", "Ijebu Ode", "Sagamu", "Ifo"]),
    ("Ondo", "ON", "Akure", "South West", ["Akure South", "Ondo West", "Owo", "Okitipupa", "Odigbo"]),
    ("Osun", "OS", "Osogbo", "South West", ["Osogbo", "Ife Central", "Ilesa East", "Ede North", "Iwo"]),
    ("Oyo", "OY", "Ibadan", "South West", ["Ibadan North", "Ibadan South-West", "Ogbomosho North", "Oyo East", "Saki West"]),
]


def slugify(value: str) -> str:
    """Lowercase, hyphenated slug: 'Akwa Ibom' -> 'akwa-ibom'."""
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")


STATES: list[dict[str, Any]] = [
    {
        "name": name,
        "slug": slugify(name),
        "abbreviation": abbr,
        "capital": capital,
        "region": region,
        "lgas": lgas,
    }
    for name, abbr, capital, region, lgas in _STATE_ROWS
]
STATES_BY_SLUG: dict[str, dict[str, Any]] = {s["slug"]: s for s in STATES}
STATE_REGIONS: list[str] = [
    "North Central",
    "North East",
    "North West",
    "South East",
    "South South",
    "South West",
]

STATES_NOTE = (
    "All 36 states plus the Federal Capital Territory (FCT). 'lgas' lists 5 sample "
    "Local Government Areas per state and is not exhaustive (Nigeria has 774 LGAs). "
    "'region' is the geopolitical zone; 'abbreviation' is the common state code."
)

# ---------------------------------------------------------------------------
# Data: Nigerian banks (reference dataset)
# ---------------------------------------------------------------------------
# bank_code: NIBSS institution code used by Nigerian payment APIs / NIP transfers.
# nip_sort_code: the 9-digit CBN/NIBSS sort code (head-office reference) where
# one is published. Some digital banks use only a NIBSS bank code.
# This is a hand-curated reference dataset — always confirm with the CBN/NIBSS
# bank list before moving real money.

_BANK_ROWS: list[tuple[str, str, str, str | None, str, str | None]] = [
    # (name, type, bank_code, nip_sort_code, licence, website)
    ("Access Bank", "commercial", "044", "044150149", "Deposit Money Bank", "https://www.accessbankplc.com"),
    ("Citibank Nigeria", "commercial", "023", "023150005", "Deposit Money Bank", "https://www.citigroup.com/global/nigeria"),
    ("Ecobank Nigeria", "commercial", "050", "050150010", "Deposit Money Bank", "https://ecobank.com/ng"),
    ("Fidelity Bank", "commercial", "070", "070150003", "Deposit Money Bank", "https://www.fidelitybank.ng"),
    ("First Bank of Nigeria", "commercial", "011", "011151003", "Deposit Money Bank", "https://www.firstbanknigeria.com"),
    ("First City Monument Bank (FCMB)", "commercial", "214", "214150018", "Deposit Money Bank", "https://www.fcmb.com"),
    ("Guaranty Trust Bank (GTBank)", "commercial", "058", "058152036", "Deposit Money Bank", "https://www.gtbank.com"),
    ("Keystone Bank", "commercial", "082", "082150017", "Deposit Money Bank", "https://www.keystonebankng.com"),
    ("Polaris Bank", "commercial", "076", "076151006", "Deposit Money Bank", "https://www.polarisbanklimited.com"),
    ("Providus Bank", "commercial", "101", "101150017", "Deposit Money Bank", "https://www.providusbank.com"),
    ("Stanbic IBTC Bank", "commercial", "221", "221159522", "Deposit Money Bank", "https://www.stanbicibtcbank.com"),
    ("Standard Chartered Bank Nigeria", "commercial", "068", "068150015", "Deposit Money Bank", "https://www.sc.com/ng"),
    ("Sterling Bank", "commercial", "232", "232150016", "Deposit Money Bank", "https://www.sterling.ng"),
    ("United Bank for Africa (UBA)", "commercial", "033", "033154282", "Deposit Money Bank", "https://www.ubagroup.com"),
    ("Union Bank of Nigeria", "commercial", "032", "032154522", "Deposit Money Bank", "https://www.unionbankng.com"),
    ("Unity Bank", "commercial", "215", "215080024", "Deposit Money Bank", "https://www.unitybankng.com"),
    ("Wema Bank", "commercial", "035", "035150103", "Deposit Money Bank", "https://wemabank.com"),
    ("Zenith Bank", "commercial", "057", "057150013", "Deposit Money Bank", "https://www.zenithbank.com"),
    # Digital banks & mobile money
    ("Kuda", "digital", "090267", None, "Microfinance Bank", "https://kuda.com"),
    ("Moniepoint MFB", "digital", "090405", None, "Microfinance Bank", "https://moniepoint.com"),
    ("OPay", "digital", "100004", None, "Mobile Money", "https://www.opayweb.com"),
    ("PalmPay", "digital", "100033", None, "Mobile Money", "https://www.palmpay.com"),
    ("Paga", "digital", "100002", None, "Mobile Money", "https://www.paga.com"),
    ("9 Payment Service Bank (9PSB)", "digital", "120001", None, "Payment Service Bank", None),
    ("MoMo Payment Service Bank (MTN)", "digital", "120003", None, "Payment Service Bank", None),
]

BANKS: list[dict[str, Any]] = [
    {
        "name": name,
        "slug": slugify(name.replace("(", " ").replace(")", " ")),
        "type": btype,
        "bank_code": bank_code,
        "nip_sort_code": sort_code,
        "licence": licence,
        "website": website,
    }
    for name, btype, bank_code, sort_code, licence, website in _BANK_ROWS
]

BANKS_NOTE = (
    "Reference dataset (not live): major Nigerian commercial banks and digital banks / "
    "mobile money operators. 'bank_code' is the NIBSS institution code used by payment "
    "APIs; 'nip_sort_code' is the 9-digit CBN/NIP head-office sort code where published. "
    "Codes can change and branch sort codes differ — verify against the CBN/NIBSS list "
    "before using them for live transfers."
)

# ---------------------------------------------------------------------------
# Data: Nigerian mobile prefixes (NCC allocation table, Dec 2023)
# ---------------------------------------------------------------------------
# Mobile number portability (MNP) has been live since 2013, so a prefix tells you
# which operator the range was originally allocated to, not necessarily the
# current carrier.

NETWORK_PREFIXES: dict[str, list[str]] = {
    "MTN": [
        "0703", "0704", "0706", "0707", "0803", "0806", "0810",
        "0813", "0814", "0816", "0903", "0906", "0913", "0916",
    ],
    "Airtel": [
        "0701", "0708", "0802", "0808", "0812", "0901", "0902",
        "0904", "0907", "0911", "0912",
    ],
    "Glo": ["0705", "0805", "0807", "0811", "0815", "0905", "0915"],
    "9mobile": ["0809", "0817", "0818", "0908", "0909"],
    "Mafab": ["0801"],
    "M-Tel (nTel)": ["0804"],
}
PREFIX_TO_NETWORK: dict[str, str] = {
    prefix: network for network, prefixes in NETWORK_PREFIXES.items() for prefix in prefixes
}

PHONE_NOTE = (
    "Based on the Nigerian Communications Commission (NCC) mobile number allocation "
    "table. Mobile number portability (MNP) means the current network may differ from "
    "the prefix's original operator."
)

# ---------------------------------------------------------------------------
# Data: time zones
# ---------------------------------------------------------------------------

WAT = timezone(timedelta(hours=1), "WAT")
CONVERSION_ZONES: list[tuple[str, timezone]] = [
    ("UTC", timezone.utc),
    ("EST", timezone(timedelta(hours=-5), "EST")),
    ("GMT", timezone(timedelta(hours=0), "GMT")),
    ("IST", timezone(timedelta(hours=5, minutes=30), "IST")),
]
TIME_NOTE = (
    "Nigeria observes West Africa Time (WAT, UTC+1) all year with no daylight saving. "
    "EST here is fixed UTC-5; GMT is UTC+0; IST is India Standard Time (UTC+5:30)."
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _error(status: int, code: str, message: str) -> tuple[FlaskResponse, int]:
    return jsonify({"error": code, "message": message, "status": status}), status


def _iso_offset(dt: datetime) -> str:
    """Return '+05:30' style offset for an aware datetime."""
    offset = dt.utcoffset() or timedelta(0)
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    return f"{sign}{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def _parse_amount(raw: str) -> Decimal:
    """Parse a money amount like '1,500.50', '₦1500' or 'NGN 1500'."""
    cleaned = raw.strip().replace(",", "").replace("₦", "").replace("NGN", "").strip()
    if not cleaned:
        raise ValueError("amount is empty")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"'{raw}' is not a valid number") from exc
    if not value.is_finite():
        raise ValueError("amount must be a finite number")
    if abs(value) > Decimal("1e15"):
        raise ValueError("amount is too large (max 1e15)")
    return value


def _format_ngn(value: Decimal) -> str:
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded == 0:
        rounded = Decimal("0.00")
    sign = "-" if rounded < 0 else ""
    return f"{sign}\u20a6{abs(rounded):,.2f}"


def _format_usd(value: Decimal) -> str:
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded == 0:
        rounded = Decimal("0.00")
    sign = "-" if rounded < 0 else ""
    return f"{sign}${abs(rounded):,.2f}"


def _validate_phone(raw: str) -> dict[str, Any]:
    """Validate and normalize a Nigerian mobile number.

    Accepts 0xxxxxxxxxx (11 digits), 234xxxxxxxxxx, +234xxxxxxxxxx,
    or 00234xxxxxxxxxx, with optional spaces, dashes, dots or brackets.
    Returns a result dict with valid True/False.
    """
    original = raw
    cleaned = re.sub(r"[\s\-().]", "", raw.strip())

    result: dict[str, Any] = {"input": original, "valid": False}

    if not cleaned:
        result["reason"] = "Number is empty."
        return result

    if cleaned.startswith("+"):
        if not re.fullmatch(r"\+\d+", cleaned):
            result["reason"] = "Number contains characters that are not valid in a phone number."
            return result
        intl = cleaned
    elif cleaned.startswith("00"):
        if not re.fullmatch(r"00\d+", cleaned):
            result["reason"] = "Number contains characters that are not valid in a phone number."
            return result
        intl = "+" + cleaned[2:]
    elif re.fullmatch(r"\d+", cleaned):
        intl = None
    else:
        result["reason"] = "Number contains characters that are not valid in a phone number."
        return result

    if intl is not None:
        if not re.fullmatch(r"\+234\d{10}", intl):
            if intl.startswith("+234"):
                result["reason"] = (
                    "A Nigerian mobile number in international format is +234 followed by "
                    "10 digits (e.g. +2348031234567)."
                )
            else:
                result["reason"] = (
                    "Country code must be +234 (Nigeria). Other country codes are not supported."
                )
            return result
        nsn = intl[4:]  # 10 digits after +234
    else:
        if cleaned.startswith("234") and len(cleaned) == 13:
            nsn = cleaned[3:]
        elif cleaned.startswith("0") and len(cleaned) == 11:
            nsn = cleaned[1:]
        elif cleaned.startswith("01") or cleaned.startswith("2341"):
            result["reason"] = (
                "This looks like a Nigerian landline. Only mobile numbers "
                "(070x, 080x, 081x, 090x, 091x) are supported."
            )
            return result
        else:
            result["reason"] = (
                "Nigerian mobile numbers have 11 digits in local format (e.g. 08031234567) "
                "or 13 digits with the country code (e.g. 2348031234567)."
            )
            return result

    if not re.fullmatch(r"\d{10}", nsn):
        result["reason"] = "The national number must be 10 digits after the 0 or +234."
        return result

    local = "0" + nsn
    prefix = local[:4]
    network = PREFIX_TO_NETWORK.get(prefix)

    if nsn[0] == "1":
        result["reason"] = (
            "This looks like a Nigerian landline (01... for Lagos and other fixed lines). "
            "Only mobile numbers (070x, 080x, 081x, 090x, 091x) are supported."
        )
        return result

    if nsn[0] not in {"7", "8", "9"}:
        result["reason"] = (
            "Mobile national numbers start with 7, 8 or 9 after the leading 0 "
            "(e.g. 0803..., 0909...)."
        )
        return result

    if network is None:
        result["prefix"] = prefix
        result["reason"] = (
            f"Prefix {prefix} is not an active Nigerian mobile prefix in the NCC "
            "allocation table."
        )
        return result

    result.update(
        {
            "valid": True,
            "normalized": {
                "e164": f"+234{nsn}",
                "local": local,
                "msisdn": f"234{nsn}",
            },
            "country_code": "234",
            "prefix": prefix,
            "network": network,
            "network_note": PHONE_NOTE,
        }
    )
    return result


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


def create_app() -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False  # keep response fields in a readable, intentional order

    @app.after_request
    def _add_headers(response: FlaskResponse) -> FlaskResponse:
        if request.path.startswith("/api"):
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    # ---- Docs / explorer ------------------------------------------------

    @app.get("/")
    def index() -> Response:
        return Response(EXPLORER_HTML, mimetype="text/html")

    @app.get("/health")
    def health() -> Response:
        return jsonify(
            {
                "status": "ok",
                "service": "nigeria-dev-utils-api",
                "version": __version__,
                "time_wat": datetime.now(WAT).isoformat(timespec="seconds"),
            }
        )

    @app.get("/api")
    def api_index() -> Response:
        base = request.host_url.rstrip("/")
        endpoints = [
            {"method": "GET", "path": "/api/states", "description": "All 36 states + FCT with capital, region and 5 sample LGAs. Optional ?region= filter."},
            {"method": "GET", "path": "/api/states/<slug>", "description": "One state by slug, abbreviation or name (e.g. /api/states/lagos)."},
            {"method": "GET", "path": "/api/banks", "description": "Major Nigerian commercial and digital banks with NIBSS bank codes. Optional ?type=commercial|digital filter."},
            {"method": "GET", "path": "/api/time/wat", "description": "Current West Africa Time (UTC+1) plus UTC/EST/GMT/IST conversions. Optional ?at= ISO-8601 time."},
            {"method": "GET", "path": "/api/format/ngn?amount=1500000", "description": "Format Naira, kobo conversion, optional &usd_rate= (NGN per USD) USD conversion."},
            {"method": "GET", "path": "/api/phone/validate?number=08031234567", "description": "Validate and normalize Nigerian mobile numbers; returns E.164 and prefix/network info."},
        ]
        return jsonify(
            {
                "name": "nigeria-dev-utils-api",
                "version": __version__,
                "docs": f"{base}/",
                "endpoints": endpoints,
            }
        )

    # ---- States ---------------------------------------------------------

    @app.get("/api/states")
    def list_states() -> Response:
        region = request.args.get("region", "").strip()
        items = STATES
        if region:
            wanted = region.lower()
            items = [s for s in STATES if s["region"].lower() == wanted]
            if not items:
                return _error(
                    404,
                    "unknown_region",
                    f"No region named '{region}'. Valid regions: {', '.join(STATE_REGIONS)}.",
                )
        return jsonify(
            {
                "count": len(items),
                "meta": {
                    "country": "Nigeria",
                    "total_states": len(STATES),
                    "regions": STATE_REGIONS,
                    "note": STATES_NOTE,
                },
                "states": items,
            }
        )

    @app.get("/api/states/<slug>")
    def get_state(slug: str) -> Response:
        key = slug.strip().lower()
        state = STATES_BY_SLUG.get(slugify(key))
        if state is None:
            for s in STATES:
                if key == s["abbreviation"].lower() or key == s["name"].lower():
                    state = s
                    break
        if state is None:
            return _error(
                404,
                "state_not_found",
                f"No Nigerian state matches '{slug}'. See GET /api/states for all 37 entries.",
            )
        payload = dict(state)
        payload["meta"] = {"note": STATES_NOTE}
        return jsonify(payload)

    # ---- Banks ----------------------------------------------------------

    @app.get("/api/banks")
    def list_banks() -> Response:
        btype = request.args.get("type", "").strip().lower()
        items = BANKS
        if btype:
            if btype not in {"commercial", "digital"}:
                return _error(
                    400,
                    "invalid_type",
                    "type must be 'commercial' or 'digital'.",
                )
            items = [b for b in BANKS if b["type"] == btype]
        return jsonify(
            {
                "count": len(items),
                "meta": {
                    "country": "Nigeria",
                    "types": ["commercial", "digital"],
                    "note": BANKS_NOTE,
                },
                "banks": items,
            }
        )

    # ---- Time -----------------------------------------------------------

    @app.get("/api/time/wat")
    def time_wat() -> Response:
        at_raw = request.args.get("at", "").strip()
        if at_raw:
            text = at_raw.strip()
            if text.endswith(("Z", "z")):
                text = text[:-1] + "+00:00"
            try:
                dt = datetime.fromisoformat(text)
            except ValueError:
                return _error(
                    400,
                    "invalid_at",
                    "Parameter 'at' must be an ISO-8601 date/time, e.g. 2026-12-30T12:00:00Z "
                    "or 2026-12-30T13:00:00+01:00. A time without an offset is treated as WAT.",
                )
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=WAT)
            source = at_raw
        else:
            dt = datetime.now(WAT)
            source = "now"

        wat_dt = dt.astimezone(WAT)
        conversions: dict[str, Any] = {}
        for label, tz in CONVERSION_ZONES:
            conv = dt.astimezone(tz)
            conversions[label] = {
                "iso": conv.isoformat(timespec="seconds"),
                "abbreviation": label,
                "utc_offset": _iso_offset(conv),
                "date": conv.date().isoformat(),
                "time": conv.strftime("%H:%M:%S"),
            }

        return jsonify(
            {
                "input": source,
                "timezone": "Africa/Lagos",
                "abbreviation": "WAT",
                "utc_offset": "+01:00",
                "iso": wat_dt.isoformat(timespec="seconds"),
                "date": wat_dt.date().isoformat(),
                "time": wat_dt.strftime("%H:%M:%S"),
                "day_of_week": wat_dt.strftime("%A"),
                "unix": int(wat_dt.timestamp()),
                "conversions": conversions,
                "note": TIME_NOTE,
            }
        )

    # ---- NGN formatting -------------------------------------------------

    @app.get("/api/format/ngn")
    def format_ngn() -> Response:
        raw_amount = request.args.get("amount")
        if raw_amount is None or not raw_amount.strip():
            return _error(
                400,
                "missing_amount",
                "Query parameter 'amount' is required, e.g. /api/format/ngn?amount=1500000.",
            )
        try:
            amount = _parse_amount(raw_amount)
        except ValueError as exc:
            return _error(400, "invalid_amount", str(exc))

        rounded = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        kobo = int((rounded * 100).to_integral_value(rounding=ROUND_HALF_UP))

        payload: dict[str, Any] = {
            "input": raw_amount,
            "currency": "NGN",
            "amount": float(rounded),
            "formatted": _format_ngn(rounded),
            "formatted_code": f"NGN {abs(rounded):,.2f}" if rounded >= 0 else f"-NGN {abs(rounded):,.2f}",
            "kobo": kobo,
        }

        raw_rate = request.args.get("usd_rate")
        if raw_rate is not None and raw_rate.strip() != "":
            try:
                rate = _parse_amount(raw_rate)
            except ValueError as exc:
                return _error(400, "invalid_usd_rate", f"usd_rate: {exc}")
            if rate <= 0:
                return _error(
                    400,
                    "invalid_usd_rate",
                    "usd_rate must be greater than 0 (it is the number of Naira per 1 US Dollar).",
                )
            usd_value = (rounded / rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            payload["usd"] = {
                "rate": float(rate),
                "value": float(usd_value),
                "formatted": _format_usd(usd_value),
                "note": "Converted with the custom usd_rate you supplied; not a live exchange rate.",
            }

        return jsonify(payload)

    # ---- Phone validation ----------------------------------------------

    @app.get("/api/phone/validate")
    def phone_validate() -> Response:
        raw = request.args.get("number")
        if raw is None or not raw.strip():
            return _error(
                400,
                "missing_number",
                "Query parameter 'number' is required, e.g. /api/phone/validate?number=08031234567.",
            )
        result = _validate_phone(raw)
        return jsonify(result)

    # ---- JSON error handlers -------------------------------------------

    @app.errorhandler(404)
    def not_found(_err: Any) -> Any:
        if request.path.startswith("/api"):
            return _error(
                404,
                "not_found",
                f"No API route matches {request.path}. See GET /api for the endpoint list.",
            )
        return _error(404, "not_found", "Page not found. The API explorer is at /.")

    @app.errorhandler(405)
    def method_not_allowed(_err: Any) -> Any:
        return _error(405, "method_not_allowed", "Only GET requests are supported by this API.")

    @app.errorhandler(500)
    def server_error(_err: Any) -> Any:
        return _error(500, "server_error", "Something went wrong on the server.")

    return app


# ---------------------------------------------------------------------------
# Interactive API explorer (served at /)
# ---------------------------------------------------------------------------

EXPLORER_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Nigeria Dev Utils API — Interactive Explorer</title>
<meta name="description" content="A clean, free REST API for Nigerian developers: 36 states + FCT, capitals, sample LGAs, bank codes, WAT time conversions, Naira formatting and phone number validation.">
<style>
  :root {
    --bg: #070d18;
    --bg-soft: #0a1424;
    --surface: #0f1b2e;
    --surface-2: #122238;
    --border: rgba(148, 178, 214, 0.16);
    --border-strong: rgba(148, 178, 214, 0.3);
    --text: #e8eef8;
    --muted: #9db0ca;
    --accent: #34d399;
    --accent-strong: #10b981;
    --accent-ink: #04231a;
    --accent-soft: rgba(52, 211, 153, 0.12);
    --warning: #fbbf24;
    --info: #60a5fa;
    --purple: #a78bfa;
    --danger: #f87171;
    --radius: 16px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0;
    background: radial-gradient(1200px 600px at 80% -10%, rgba(16, 185, 129, 0.14), transparent 60%),
                radial-gradient(900px 500px at -10% 10%, rgba(96, 165, 250, 0.08), transparent 55%),
                var(--bg);
    color: var(--text);
    font-family: var(--sans);
    line-height: 1.55;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--accent); text-decoration: none; }
  a:hover { text-decoration: underline; }
  code, pre { font-family: var(--mono); }
  .wrap { max-width: 1040px; margin: 0 auto; padding: 0 20px; }

  header.site { padding: 28px 0 8px; }
  .topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; letter-spacing: -0.01em; }
  .brand-mark {
    width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center;
    background: linear-gradient(135deg, var(--accent) 0%, var(--accent-strong) 100%);
    color: var(--accent-ink); font-weight: 800; font-size: 0.85rem;
  }
  .nav-links { display: flex; gap: 16px; font-size: 0.9rem; }
  .nav-links a { color: var(--muted); }
  .nav-links a:hover { color: var(--text); }

  .hero { padding: 30px 0 10px; }
  .badge {
    display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px; border-radius: 999px;
    font-size: 0.78rem; font-weight: 600; border: 1px solid var(--border);
    background: var(--accent-soft); color: var(--accent); border-color: rgba(52, 211, 153, 0.3);
  }
  .badge .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.2); }
  h1 { font-size: clamp(1.9rem, 4.5vw, 2.7rem); line-height: 1.12; letter-spacing: -0.02em; margin: 16px 0 6px; }
  h1 .grad { background: linear-gradient(90deg, var(--accent) 0%, #7dd3fc 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
  .subtitle { color: var(--muted); font-size: clamp(1rem, 2.2vw, 1.12rem); max-width: 660px; margin: 0 0 18px; }
  .base-url {
    display: inline-flex; align-items: center; gap: 10px; padding: 8px 14px; border-radius: 12px;
    background: var(--surface); border: 1px solid var(--border); font-family: var(--mono); font-size: 0.9rem;
  }
  .base-url .label { color: var(--muted); font-family: var(--sans); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; }
  .copy-btn {
    background: transparent; color: var(--muted); border: 1px solid var(--border); border-radius: 8px;
    padding: 3px 9px; font-size: 0.75rem; cursor: pointer; font-family: var(--sans);
  }
  .copy-btn:hover { color: var(--accent); border-color: var(--accent); }

  .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 26px 0 8px; }
  .stat { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; }
  .stat .num { font-size: 1.35rem; font-weight: 800; color: var(--accent); letter-spacing: -0.02em; }
  .stat .lbl { font-size: 0.8rem; color: var(--muted); }
  @media (max-width: 720px) { .stats { grid-template-columns: repeat(2, 1fr); } }

  .section-title { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 38px 0 14px; flex-wrap: wrap; }
  .section-title h2 { font-size: 1.25rem; margin: 0; letter-spacing: -0.01em; }
  .section-title span { color: var(--muted); font-size: 0.86rem; }

  .endpoints { display: grid; gap: 16px; }
  .card {
    background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
    overflow: hidden; transition: border-color 0.15s ease, transform 0.15s ease;
  }
  .card:hover { border-color: var(--border-strong); }
  .card-head { padding: 18px 20px 14px; }
  .endpoint-line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .method {
    background: var(--accent-soft); color: var(--accent); border: 1px solid rgba(52, 211, 153, 0.3);
    padding: 2px 9px; border-radius: 7px; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.05em;
    font-family: var(--mono);
  }
  .path { font-family: var(--mono); font-size: 0.95rem; font-weight: 600; word-break: break-all; }
  .desc { color: var(--muted); font-size: 0.92rem; margin: 8px 0 0; }
  .params { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; align-items: flex-end; }
  .field { display: flex; flex-direction: column; gap: 4px; }
  .field label { font-size: 0.74rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
  .field input, .field select {
    background: var(--bg-soft); color: var(--text); border: 1px solid var(--border);
    border-radius: 9px; padding: 8px 11px; font-family: var(--mono); font-size: 0.86rem; min-width: 170px;
    outline: none;
  }
  .field input:focus, .field select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.15); }
  .run-btn {
    background: linear-gradient(135deg, var(--accent) 0%, var(--accent-strong) 100%);
    color: var(--accent-ink); border: none; border-radius: 9px; padding: 9px 16px;
    font-weight: 700; font-size: 0.86rem; cursor: pointer; white-space: nowrap;
    transition: filter 0.15s ease, transform 0.1s ease;
  }
  .run-btn:hover { filter: brightness(1.08); }
  .run-btn:active { transform: translateY(1px); }
  .run-btn:disabled { opacity: 0.6; cursor: wait; }

  .response { border-top: 1px solid var(--border); background: var(--bg-soft); display: none; }
  .response.visible { display: block; }
  .resp-bar { display: flex; align-items: center; gap: 10px; padding: 10px 20px; font-size: 0.78rem; color: var(--muted); flex-wrap: wrap; }
  .status-pill { padding: 2px 9px; border-radius: 999px; font-weight: 700; font-family: var(--mono); font-size: 0.74rem; }
  .status-ok { background: var(--accent-soft); color: var(--accent); }
  .status-warn { background: rgba(251, 191, 36, 0.12); color: var(--warning); }
  .status-err { background: rgba(248, 113, 113, 0.14); color: var(--danger); }
  .resp-url { font-family: var(--mono); font-size: 0.76rem; color: var(--muted); word-break: break-all; flex: 1; }
  .resp pre {
    margin: 0; padding: 16px 20px 20px; overflow-x: auto; font-size: 0.82rem; line-height: 1.55;
    max-height: 380px; color: var(--text); tab-size: 2;
  }
  .j-key { color: #7dd3fc; }
  .j-str { color: #86efac; }
  .j-num { color: #fbbf24; }
  .j-bool { color: #c4b5fd; }
  .j-null { color: #94a3b8; }

  footer { padding: 40px 0 56px; color: var(--muted); font-size: 0.86rem; text-align: center; }
  footer a { color: var(--muted); text-decoration: underline; }

  .toast {
    position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%) translateY(14px);
    background: var(--surface-2); border: 1px solid var(--border-strong); color: var(--text);
    padding: 9px 16px; border-radius: 10px; font-size: 0.85rem; opacity: 0; pointer-events: none;
    transition: opacity 0.2s ease, transform 0.2s ease; z-index: 50;
  }
  .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>

<header class="site">
  <div class="wrap">
    <div class="topbar">
      <div class="brand">
        <span class="brand-mark">NG</span>
        <span>nigeria-dev-utils-api</span>
      </div>
      <nav class="nav-links" aria-label="Links">
        <a href="#endpoints">Endpoints</a>
        <a href="/api">JSON index</a>
        <a href="https://github.com/Abba52/nigeria-dev-utils-api" target="_blank" rel="noopener">GitHub</a>
      </nav>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="hero">
    <span class="badge"><span class="dot"></span> Free · No API key · CORS enabled</span>
    <h1>Nigerian utilities,<br><span class="grad">one clean API.</span></h1>
    <p class="subtitle">
      States and capitals, bank codes, West Africa Time conversions, Naira formatting
      and phone number validation — built for Nigerian developers. Click any endpoint
      below to run it live and inspect the JSON.
    </p>
    <div class="base-url">
      <span class="label">Base URL</span>
      <span id="baseUrl">http://127.0.0.1:5000</span>
      <button class="copy-btn" onclick="copyText(document.getElementById('baseUrl').textContent, 'Base URL copied')">Copy</button>
    </div>
    <div class="stats">
      <div class="stat"><div class="num">37</div><div class="lbl">States + FCT</div></div>
      <div class="stat"><div class="num">25</div><div class="lbl">Banks in directory</div></div>
      <div class="stat"><div class="num">6</div><div class="lbl">Geopolitical regions</div></div>
      <div class="stat"><div class="num">0</div><div class="lbl">API keys required</div></div>
    </div>
  </section>

  <div class="section-title" id="endpoints">
    <h2>Interactive endpoints</h2>
    <span>Live fetch() against this server → pretty-printed JSON</span>
  </div>

  <section class="endpoints" id="endpointsList" aria-live="polite"></section>
</main>

<footer>
  <p>
    Built by <a href="https://github.com/Abba52" target="_blank" rel="noopener">Mohammad Lawal (@Abba52)</a> ·
    <a href="https://abba52.github.io" target="_blank" rel="noopener">Portfolio</a> ·
    Flask + Python · Reference datasets — verify before moving money.
  </p>
</footer>

<div class="toast" id="toast" role="status"></div>

<script>
const ENDPOINTS = [
  {
    id: 'states',
    path: '/api/states',
    desc: 'All 36 Nigerian states plus the FCT with capital, geopolitical region and 5 sample LGAs. Optional region filter.',
    params: [
      { name: 'region', type: 'select', options: ['', 'North Central', 'North East', 'North West', 'South East', 'South South', 'South West'], placeholder: 'All regions (optional)' }
    ]
  },
  {
    id: 'state',
    path: '/api/states/{slug}',
    desc: 'One state by slug, two-letter abbreviation or name. Returns 404 JSON for unknown states.',
    params: [
      { name: 'slug', type: 'path', value: 'lagos', placeholder: 'lagos' }
    ]
  },
  {
    id: 'banks',
    path: '/api/banks',
    desc: 'Major Nigerian commercial and digital banks with NIBSS bank codes and 9-digit NIP/CBN sort codes (reference dataset).',
    params: [
      { name: 'type', type: 'select', options: ['', 'commercial', 'digital'], placeholder: 'All types (optional)' }
    ]
  },
  {
    id: 'time',
    path: '/api/time/wat',
    desc: 'Current West Africa Time (UTC+1) plus conversions to UTC, EST, GMT and IST. Pass an ISO-8601 time in "at" to convert any moment.',
    params: [
      { name: 'at', type: 'text', value: '', placeholder: 'e.g. 2026-12-30T12:00:00Z (optional)' }
    ]
  },
  {
    id: 'ngn',
    path: '/api/format/ngn',
    desc: 'Format an amount as Naira (₦), convert to kobo, and optionally convert to USD with your own exchange rate (NGN per USD).',
    params: [
      { name: 'amount', type: 'text', value: '1500000', placeholder: '1500000' },
      { name: 'usd_rate', type: 'text', value: '', placeholder: 'e.g. 1600 (optional)' }
    ]
  },
  {
    id: 'phone',
    path: '/api/phone/validate',
    desc: 'Validate and normalize a Nigerian mobile number (+234 or 0xxx). Returns E.164, local format, prefix and original network operator.',
    params: [
      { name: 'number', type: 'text', value: '08031234567', placeholder: '08031234567 or +2348031234567' }
    ]
  }
];

const listEl = document.getElementById('endpointsList');
const baseUrl = window.location.origin;
document.getElementById('baseUrl').textContent = baseUrl;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function buildUrl(ep, values) {
  let path = ep.path;
  for (const p of ep.params) {
    if (p.type === 'path') {
      path = path.replace('{' + p.name + '}', encodeURIComponent((values[p.name] || '').trim() || p.value || ''));
    }
  }
  const params = new URLSearchParams();
  for (const p of ep.params) {
    if (p.type === 'path') continue;
    const v = (values[p.name] || '').trim();
    if (v) params.set(p.name, v);
  }
  const qs = params.toString();
  return path + (qs ? '?' + qs : '');
}

function escapeHtml(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function highlightJson(value) {
  const json = escapeHtml(JSON.stringify(value, null, 2));
  return json.replace(
    /("(\\u[a-fA-F0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false)\b|\bnull\b|-?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?)/g,
    function (match) {
      let cls = 'j-num';
      if (/^"/.test(match)) {
        cls = /:$/.test(match) ? 'j-key' : 'j-str';
      } else if (/true|false/.test(match)) {
        cls = 'j-bool';
      } else if (/null/.test(match)) {
        cls = 'j-null';
      }
      return '<span class="' + cls + '">' + match + '</span>';
    }
  );
}

function renderEndpoints() {
  for (const ep of ENDPOINTS) {
    const card = el('article', 'card');
    card.id = 'card-' + ep.id;

    const head = el('div', 'card-head');
    const line = el('div', 'endpoint-line');
    line.appendChild(el('span', 'method', 'GET'));
    line.appendChild(el('span', 'path', ep.path));
    head.appendChild(line);
    head.appendChild(el('p', 'desc', ep.desc));

    const params = el('div', 'params');
    const inputs = {};
    for (const p of ep.params) {
      const field = el('div', 'field');
      const label = el('label', '', p.name + (p.type === 'path' ? ' (path)' : ''));
      field.appendChild(label);
      let input;
      if (p.type === 'select') {
        input = document.createElement('select');
        for (const opt of p.options) {
          const o = document.createElement('option');
          o.value = opt;
          o.textContent = opt === '' ? (p.placeholder || 'Any') : opt;
          input.appendChild(o);
        }
      } else {
        input = document.createElement('input');
        input.type = 'text';
        input.value = p.value || '';
        input.placeholder = p.placeholder || '';
        input.addEventListener('keydown', function (e) { if (e.key === 'Enter') runEndpoint(ep, inputs); });
      }
      input.setAttribute('aria-label', ep.path + ' ' + p.name);
      inputs[p.name] = input;
      field.appendChild(input);
      params.appendChild(field);
    }
    const btn = el('button', 'run-btn', 'Run request');
    btn.type = 'button';
    btn.addEventListener('click', function () { runEndpoint(ep, inputs, btn); });
    params.appendChild(btn);
    head.appendChild(params);
    card.appendChild(head);

    const resp = el('div', 'response');
    resp.id = 'resp-' + ep.id;
    card.appendChild(resp);

    listEl.appendChild(card);
  }
}

async function runEndpoint(ep, inputs, btn) {
  const values = {};
  for (const key in inputs) values[key] = inputs[key].value;
  const path = buildUrl(ep, values);
  const respEl = document.getElementById('resp-' + ep.id);
  respEl.classList.add('visible');
  if (btn) { btn.disabled = true; btn.textContent = 'Running…'; }
  respEl.innerHTML = '<div class="resp-bar"><span class="status-pill status-warn">…</span><span class="resp-url">' + escapeHtml(baseUrl + path) + '</span></div>';

  const started = performance.now();
  try {
    const res = await fetch(path, { headers: { 'Accept': 'application/json' } });
    const ms = Math.round(performance.now() - started);
    let body = null;
    let isJson = true;
    try { body = await res.json(); } catch (err) { isJson = false; body = await res.text().catch(function () { return ''; }); }
    const cls = res.ok ? 'status-ok' : 'status-err';
    const bar = el('div', 'resp-bar');
    bar.appendChild(el('span', 'status-pill ' + cls, res.status + ' ' + res.statusText));
    bar.appendChild(el('span', 'resp-url', baseUrl + path));
    bar.appendChild(el('span', '', ms + ' ms'));
    const copy = el('button', 'copy-btn', 'Copy JSON');
    copy.type = 'button';
    copy.addEventListener('click', function () { copyText(JSON.stringify(body, null, 2), 'JSON copied'); });
    bar.appendChild(copy);

    const pre = document.createElement('pre');
    pre.innerHTML = isJson ? highlightJson(body) : escapeHtml(String(body));
    respEl.innerHTML = '';
    respEl.appendChild(bar);
    respEl.appendChild(pre);
  } catch (err) {
    const bar = el('div', 'resp-bar');
    bar.appendChild(el('span', 'status-pill status-err', 'Network error'));
    bar.appendChild(el('span', 'resp-url', String(err)));
    respEl.innerHTML = '';
    respEl.appendChild(bar);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Run request'; }
  }
}

let toastTimer = null;
function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () { t.classList.remove('show'); }, 1600);
}

function copyText(text, msg) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function () { showToast(msg || 'Copied'); }, function () { showToast('Copy failed'); });
  } else {
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); showToast(msg || 'Copied'); } catch (e) { showToast('Copy failed'); }
    document.body.removeChild(ta);
  }
}

renderEndpoints();
</script>
</body>
</html>
"""


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
