"""Test suite for nigeria-dev-utils-api.

Runs with either:
    python -m unittest discover -s tests -v
    python -m pytest tests -v      (if pytest is installed)
"""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import BANKS, STATES, app  # noqa: E402


class BaseCase(unittest.TestCase):
    def setUp(self) -> None:
        app.config.update(TESTING=True)
        self.client = app.test_client()


class TestExplorerAndMeta(BaseCase):
    def test_explorer_page(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/html", res.content_type)
        html = res.get_data(as_text=True)
        for needle in ["/api/states", "/api/banks", "/api/time/wat", "/api/format/ngn", "/api/phone/validate", "fetch("]:
            self.assertIn(needle, html)

    def test_health(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["service"], "nigeria-dev-utils-api")

    def test_api_index(self) -> None:
        res = self.client.get("/api")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(len(data["endpoints"]), 6)
        paths = " ".join(e["path"] for e in data["endpoints"])
        for p in ["/api/states", "/api/banks", "/api/time/wat", "/api/format/ngn", "/api/phone/validate"]:
            self.assertIn(p, paths)

    def test_unknown_api_route_returns_json_404(self) -> None:
        res = self.client.get("/api/does-not-exist")
        self.assertEqual(res.status_code, 404)
        self.assertIn("application/json", res.content_type)
        data = res.get_json()
        self.assertEqual(data["error"], "not_found")
        self.assertEqual(data["status"], 404)

    def test_unknown_page_returns_json_404(self) -> None:
        res = self.client.get("/nope")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.get_json()["error"], "not_found")

    def test_non_get_method_returns_json_405(self) -> None:
        res = self.client.post("/api/states")
        self.assertEqual(res.status_code, 405)
        self.assertIn("application/json", res.content_type)
        self.assertEqual(res.get_json()["error"], "method_not_allowed")

    def test_cors_header_on_api(self) -> None:
        res = self.client.get("/api/states")
        self.assertEqual(res.headers.get("Access-Control-Allow-Origin"), "*")


class TestStates(BaseCase):
    def test_count_and_shape(self) -> None:
        res = self.client.get("/api/states")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["count"], 37)
        self.assertEqual(len(STATES), 37)
        self.assertEqual(len(data["states"]), 37)

        names = [s["name"] for s in data["states"]]
        slugs = [s["slug"] for s in data["states"]]
        self.assertEqual(len(set(names)), 37, "state names must be unique")
        self.assertEqual(len(set(slugs)), 37, "state slugs must be unique")

        for s in data["states"]:
            for field in ("name", "slug", "abbreviation", "capital", "region", "lgas"):
                self.assertIn(field, s)
                self.assertTrue(s[field], f"{s.get('name')} missing {field}")
            self.assertIsInstance(s["lgas"], list)
            self.assertEqual(len(s["lgas"]), 5, f"{s['name']} should carry 5 sample LGAs")
            self.assertIn(s["region"], data["meta"]["regions"])

    def test_known_state_facts(self) -> None:
        by_name = {s["name"]: s for s in STATES}
        expected = {
            "Lagos": ("LA", "Ikeja", "South West"),
            "Kano": ("KN", "Kano", "North West"),
            "Rivers": ("RI", "Port Harcourt", "South South"),
            "Enugu": ("EN", "Enugu", "South East"),
            "Borno": ("BO", "Maiduguri", "North East"),
            "Kwara": ("KW", "Ilorin", "North Central"),
            "FCT": ("FC", "Abuja", "North Central"),
        }
        for name, (abbr, capital, region) in expected.items():
            s = by_name[name]
            self.assertEqual((s["abbreviation"], s["capital"], s["region"]), (abbr, capital, region))

    def test_all_six_regions_present(self) -> None:
        regions = {s["region"] for s in STATES}
        self.assertEqual(len(regions), 6)
        self.assertEqual(regions, {"North Central", "North East", "North West", "South East", "South South", "South West"})

    def test_region_filter_counts(self) -> None:
        expected = {
            "North Central": 7,
            "North East": 6,
            "North West": 7,
            "South East": 5,
            "South South": 6,
            "South West": 6,
        }
        total = 0
        for region, count in expected.items():
            res = self.client.get(f"/api/states?region={region.replace(' ', '%20')}")
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertEqual(data["count"], count, region)
            self.assertEqual(len(data["states"]), count, region)
            self.assertTrue(all(s["region"] == region for s in data["states"]))
            total += data["count"]
        self.assertEqual(total, 37)

    def test_region_filter_is_case_insensitive(self) -> None:
        res = self.client.get("/api/states?region=south%20west")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["count"], 6)

    def test_unknown_region_404(self) -> None:
        res = self.client.get("/api/states?region=Atlantis")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.get_json()["error"], "unknown_region")

    def test_state_detail_by_slug(self) -> None:
        res = self.client.get("/api/states/lagos")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["name"], "Lagos")
        self.assertEqual(data["capital"], "Ikeja")
        self.assertEqual(data["abbreviation"], "LA")
        self.assertIn("Ikeja", data["lgas"])
        self.assertIn("note", data["meta"])

    def test_state_detail_by_name_with_space(self) -> None:
        res = self.client.get("/api/states/Akwa%20Ibom")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["name"], "Akwa Ibom")
        self.assertEqual(res.get_json()["capital"], "Uyo")

    def test_state_detail_by_abbreviation(self) -> None:
        res = self.client.get("/api/states/kn")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["name"], "Kano")

    def test_state_detail_unknown_404(self) -> None:
        res = self.client.get("/api/states/atlantis")
        self.assertEqual(res.status_code, 404)
        data = res.get_json()
        self.assertEqual(data["error"], "state_not_found")
        self.assertEqual(data["status"], 404)
        self.assertIn("message", data)


class TestBanks(BaseCase):
    def test_bank_list_shape(self) -> None:
        res = self.client.get("/api/banks")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["count"], len(BANKS))
        self.assertGreaterEqual(data["count"], 20)
        self.assertIn("reference", data["meta"]["note"].lower())

        codes = [b["bank_code"] for b in data["banks"]]
        slugs = [b["slug"] for b in data["banks"]]
        self.assertEqual(len(set(codes)), len(codes), "bank codes must be unique")
        self.assertEqual(len(set(slugs)), len(slugs), "bank slugs must be unique")

        for b in data["banks"]:
            for field in ("name", "slug", "type", "bank_code", "nip_sort_code", "licence"):
                self.assertIn(field, b)
            self.assertIn(b["type"], {"commercial", "digital"})
            self.assertRegex(b["bank_code"], r"^\d{3,6}$")
            if b["type"] == "commercial":
                self.assertRegex(b["nip_sort_code"], r"^\d{9}$")

    def test_known_bank_codes(self) -> None:
        by_name = {b["name"]: b for b in BANKS}
        self.assertEqual(by_name["Access Bank"]["bank_code"], "044")
        self.assertEqual(by_name["Access Bank"]["nip_sort_code"], "044150149")
        self.assertEqual(by_name["Zenith Bank"]["bank_code"], "057")
        self.assertEqual(by_name["Zenith Bank"]["nip_sort_code"], "057150013")
        self.assertEqual(by_name["First Bank of Nigeria"]["bank_code"], "011")
        self.assertEqual(by_name["Guaranty Trust Bank (GTBank)"]["bank_code"], "058")
        self.assertEqual(by_name["Kuda"]["bank_code"], "090267")
        self.assertEqual(by_name["Kuda"]["type"], "digital")

    def test_type_filter(self) -> None:
        commercial = self.client.get("/api/banks?type=commercial").get_json()
        digital = self.client.get("/api/banks?type=digital").get_json()
        total = self.client.get("/api/banks").get_json()["count"]
        self.assertEqual(commercial["count"] + digital["count"], total)
        self.assertTrue(all(b["type"] == "commercial" for b in commercial["banks"]))
        self.assertTrue(all(b["type"] == "digital" for b in digital["banks"]))

    def test_invalid_type_400(self) -> None:
        res = self.client.get("/api/banks?type=crypto")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"], "invalid_type")


class TestTime(BaseCase):
    def test_now_wat(self) -> None:
        res = self.client.get("/api/time/wat")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["timezone"], "Africa/Lagos")
        self.assertEqual(data["abbreviation"], "WAT")
        self.assertEqual(data["utc_offset"], "+01:00")
        self.assertTrue(data["iso"].endswith("+01:00"))
        self.assertEqual(set(data["conversions"].keys()), {"UTC", "EST", "GMT", "IST"})

        wat_now = datetime.fromisoformat(data["iso"])
        self.assertEqual(wat_now.utcoffset().total_seconds(), 3600)
        server_now = datetime.now(timezone.utc)
        self.assertLess(abs((server_now - wat_now).total_seconds()), 10)

    def test_fixed_instant_conversions(self) -> None:
        res = self.client.get("/api/time/wat?at=2026-12-30T12:00:00Z")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["iso"], "2026-12-30T13:00:00+01:00")
        self.assertEqual(data["time"], "13:00:00")
        self.assertEqual(data["date"], "2026-12-30")
        self.assertEqual(data["day_of_week"], "Wednesday")
        self.assertEqual(data["unix"], int(datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc).timestamp()))

        conv = data["conversions"]
        self.assertEqual(conv["UTC"]["iso"], "2026-12-30T12:00:00+00:00")
        self.assertEqual(conv["EST"]["iso"], "2026-12-30T07:00:00-05:00")
        self.assertEqual(conv["GMT"]["iso"], "2026-12-30T12:00:00+00:00")
        self.assertEqual(conv["IST"]["iso"], "2026-12-30T17:30:00+05:30")
        self.assertEqual(conv["IST"]["utc_offset"], "+05:30")
        self.assertEqual(conv["IST"]["time"], "17:30:00")

    def test_naive_time_treated_as_wat(self) -> None:
        res = self.client.get("/api/time/wat?at=2026-01-15T09:30:00")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["iso"], "2026-01-15T09:30:00+01:00")
        self.assertEqual(data["conversions"]["UTC"]["iso"], "2026-01-15T08:30:00+00:00")

    def test_offset_input_converted(self) -> None:
        res = self.client.get("/api/time/wat?at=2026-06-01T08:00:00-05:00")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["iso"], "2026-06-01T14:00:00+01:00")

    def test_invalid_at_400(self) -> None:
        res = self.client.get("/api/time/wat?at=yesterday")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"], "invalid_at")


class TestFormatNGN(BaseCase):
    def test_basic_formatting(self) -> None:
        res = self.client.get("/api/format/ngn?amount=1500")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["currency"], "NGN")
        self.assertEqual(data["amount"], 1500.0)
        self.assertEqual(data["formatted"], "\u20a61,500.00")
        self.assertEqual(data["formatted_code"], "NGN 1,500.00")
        self.assertEqual(data["kobo"], 150000)
        self.assertNotIn("usd", data)

    def test_rounding_and_kobo(self) -> None:
        data = self.client.get("/api/format/ngn?amount=1234567.891").get_json()
        self.assertEqual(data["formatted"], "\u20a61,234,567.89")
        self.assertEqual(data["kobo"], 123456789)
        self.assertAlmostEqual(data["amount"], 1234567.89, places=2)

    def test_half_up_rounding_at_half_kobo(self) -> None:
        data = self.client.get("/api/format/ngn?amount=0.005").get_json()
        self.assertEqual(data["formatted"], "\u20a60.01")
        self.assertEqual(data["kobo"], 1)

    def test_zero_and_tiny_amounts(self) -> None:
        data = self.client.get("/api/format/ngn?amount=0").get_json()
        self.assertEqual(data["formatted"], "\u20a60.00")
        self.assertEqual(data["kobo"], 0)
        data = self.client.get("/api/format/ngn?amount=0.004").get_json()
        self.assertEqual(data["formatted"], "\u20a60.00")
        self.assertEqual(data["kobo"], 0)

    def test_commas_and_symbol_accepted(self) -> None:
        data = self.client.get("/api/format/ngn?amount=1,500.50").get_json()
        self.assertEqual(data["amount"], 1500.5)
        self.assertEqual(data["formatted"], "\u20a61,500.50")
        data = self.client.get("/api/format/ngn?amount=\u20a62,000").get_json()
        self.assertEqual(data["amount"], 2000.0)
        data = self.client.get("/api/format/ngn?amount=NGN%20500").get_json()
        self.assertEqual(data["amount"], 500.0)

    def test_negative_amount(self) -> None:
        data = self.client.get("/api/format/ngn?amount=-50").get_json()
        self.assertEqual(data["formatted"], "-\u20a650.00")
        self.assertEqual(data["formatted_code"], "-NGN 50.00")
        self.assertEqual(data["kobo"], -5000)

    def test_usd_conversion_with_custom_rate(self) -> None:
        res = self.client.get("/api/format/ngn?amount=160000&usd_rate=1600")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["usd"]["rate"], 1600.0)
        self.assertEqual(data["usd"]["value"], 100.0)
        self.assertEqual(data["usd"]["formatted"], "$100.00")

    def test_usd_conversion_rounding(self) -> None:
        data = self.client.get("/api/format/ngn?amount=1500000&usd_rate=1580").get_json()
        self.assertEqual(data["usd"]["value"], 949.37)
        self.assertEqual(data["usd"]["formatted"], "$949.37")

    def test_usd_negative(self) -> None:
        data = self.client.get("/api/format/ngn?amount=-160000&usd_rate=1600").get_json()
        self.assertEqual(data["usd"]["formatted"], "-$100.00")

    def test_missing_amount_400(self) -> None:
        for query in ["", "?amount=", "?amount=%20%20"]:
            res = self.client.get("/api/format/ngn" + query)
            self.assertEqual(res.status_code, 400, query)
            self.assertEqual(res.get_json()["error"], "missing_amount")

    def test_invalid_amount_400(self) -> None:
        for bad in ["abc", "NaN", "Infinity", "-Infinity", "1e16", "12.34.56"]:
            res = self.client.get("/api/format/ngn?amount=" + bad)
            self.assertEqual(res.status_code, 400, bad)
            self.assertEqual(res.get_json()["error"], "invalid_amount", bad)

    def test_invalid_usd_rate_400(self) -> None:
        for bad in ["0", "-1", "abc", "NaN"]:
            res = self.client.get("/api/format/ngn?amount=1000&usd_rate=" + bad)
            self.assertEqual(res.status_code, 400, bad)
            self.assertEqual(res.get_json()["error"], "invalid_usd_rate", bad)


class TestPhone(BaseCase):
    def assertValid(self, number: str, e164: str, local: str, prefix: str, network: str) -> dict:
        res = self.client.get("/api/phone/validate", query_string={"number": number})
        self.assertEqual(res.status_code, 200, number)
        data = res.get_json()
        self.assertTrue(data["valid"], f"{number} should be valid: {data}")
        self.assertEqual(data["normalized"]["e164"], e164)
        self.assertEqual(data["normalized"]["local"], local)
        self.assertEqual(data["normalized"]["msisdn"], e164.lstrip("+"))
        self.assertEqual(data["country_code"], "234")
        self.assertEqual(data["prefix"], prefix)
        self.assertEqual(data["network"], network)
        self.assertIn("network_note", data)
        return data

    def assertInvalid(self, number: str) -> dict:
        res = self.client.get("/api/phone/validate", query_string={"number": number})
        self.assertEqual(res.status_code, 200, number)
        data = res.get_json()
        self.assertFalse(data["valid"], f"{number} should be invalid")
        self.assertIn("reason", data)
        self.assertNotIn("normalized", data)
        return data

    def test_valid_local_formats(self) -> None:
        self.assertValid("08031234567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("0803 123 4567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("0803-123-4567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("(0803) 123.4567", "+2348031234567", "08031234567", "0803", "MTN")

    def test_valid_international_formats(self) -> None:
        self.assertValid("+2348031234567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("+234 803 123 4567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("+234-803-123-4567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("2348031234567", "+2348031234567", "08031234567", "0803", "MTN")
        self.assertValid("002348031234567", "+2348031234567", "08031234567", "0803", "MTN")

    def test_networks(self) -> None:
        self.assertValid("08021234567", "+2348021234567", "08021234567", "0802", "Airtel")
        self.assertValid("07081234567", "+2347081234567", "07081234567", "0708", "Airtel")
        self.assertValid("09121234567", "+2349121234567", "09121234567", "0912", "Airtel")
        self.assertValid("08051234567", "+2348051234567", "08051234567", "0805", "Glo")
        self.assertValid("07051234567", "+2347051234567", "07051234567", "0705", "Glo")
        self.assertValid("09091234567", "+2349091234567", "09091234567", "0909", "9mobile")
        self.assertValid("08171234567", "+2348171234567", "08171234567", "0817", "9mobile")
        self.assertValid("09161234567", "+2349161234567", "09161234567", "0916", "MTN")
        self.assertValid("08011234567", "+2348011234567", "08011234567", "0801", "Mafab")

    def test_invalid_structural(self) -> None:
        self.assertInvalid("0803123456")      # too short
        self.assertInvalid("080312345678")    # too long
        self.assertInvalid("12345")
        self.assertInvalid("0803123456a")
        self.assertInvalid("+234803123456")   # one digit short
        self.assertInvalid("+23480312345678")  # one digit long
        self.assertInvalid("+2338031234567")  # wrong country code
        self.assertInvalid("+447911123456")   # wrong country code
        self.assertInvalid("++2348031234567")

    def test_landline_rejected(self) -> None:
        data = self.assertInvalid("01234567890")
        self.assertIn("landline", data["reason"].lower())

    def test_unallocated_prefix_rejected(self) -> None:
        data = self.assertInvalid("08001234567")
        self.assertFalse(data["valid"])
        self.assertEqual(data.get("prefix"), "0800")
        self.assertIn("0800", data["reason"])

    def test_bad_leading_digit(self) -> None:
        self.assertInvalid("06123456789")

    def test_missing_number_400(self) -> None:
        for query in ["", "?number=", "?number=%20"]:
            res = self.client.get("/api/phone/validate" + query)
            self.assertEqual(res.status_code, 400, query)
            self.assertEqual(res.get_json()["error"], "missing_number")


if __name__ == "__main__":
    unittest.main()
