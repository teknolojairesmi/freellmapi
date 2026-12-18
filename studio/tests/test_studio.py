import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio.db import Ledger  # noqa: E402
from studio.metricool import build_payload, parse_post  # noqa: E402
from studio.script import render_caption, topic_key, validate  # noqa: E402
from studio.tts import split_chunks, _ssml_for_chunks  # noqa: E402

EXAMPLE = json.loads((Path(__file__).resolve().parent.parent / "examples" / "tech_npu.json").read_text())


class ScriptTests(unittest.TestCase):
    def test_example_is_valid(self):
        self.assertEqual(validate(EXAMPLE, "tech"), [])

    def test_instagram_needs_five_hashtags(self):
        bad = json.loads(json.dumps(EXAMPLE))
        bad["captions"]["instagram"]["hashtags"] = ["#a", "#b"]
        self.assertTrue(any("5 hashtags" in p for p in validate(bad, "tech")))

    def test_same_caption_everywhere_is_rejected(self):
        bad = json.loads(json.dumps(EXAMPLE))
        same = "Aynı metin"
        bad["captions"]["youtube"]["description"] = same
        bad["captions"]["instagram"]["caption"] = same
        bad["captions"]["tiktok"]["caption"] = same
        self.assertTrue(any("different" in p for p in validate(bad, "tech")))

    def test_topic_key_ignores_order_and_turkish_letters(self):
        self.assertEqual(topic_key("Yapay zekâ çipi NPU"), topic_key("NPU çipi yapay zeka"))


class LedgerTests(unittest.TestCase):
    def test_post_cannot_be_claimed_twice(self):
        with tempfile.TemporaryDirectory() as d:
            led = Ledger(Path(d) / "s.db")
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            self.assertTrue(led.claim_post("v1", "youtube", "x", "2026-12-19T09:30:00"))
            self.assertFalse(led.claim_post("v1", "youtube", "x", "2026-12-19T09:30:00"))


class TTSTests(unittest.TestCase):
    def test_chunks_cover_all_words(self):
        text = "Telefonunun içinde, sadece *yapay zekâ* için çalışan ayrı bir işlemci var... Adı: NPU."
        chunks = split_chunks(text)
        self.assertEqual(" ".join(chunks).split(), text.replace("*", "").split())
        ssml, c2 = _ssml_for_chunks(text)
        self.assertEqual(chunks, c2)
        self.assertIn('<emphasis level="strong">yapay</emphasis>', ssml)
        self.assertEqual(ssml.count("<mark"), len(chunks) + 1)


class MetricoolTests(unittest.TestCase):
    def test_payload_per_platform(self):
        yt = build_payload("youtube", render_caption("youtube", EXAMPLE["captions"]["youtube"]),
                           "https://x/v.mp4", "2026-12-19T09:30:00", "Europe/Istanbul", EXAMPLE, "tech",
                           private_test=True)
        self.assertEqual(yt["providers"], [{"network": "youtube"}])
        self.assertEqual(yt["youtubeData"]["type"], "short")
        self.assertEqual(yt["youtubeData"]["privacy"], "private")
        ig = build_payload("instagram", "c", "u", "2026-12-19T09:30:00", "Europe/Istanbul", EXAMPLE, "tech")
        self.assertEqual(ig["instagramData"]["type"], "REEL")
        self.assertTrue(ig["autoPublish"])
        tt = build_payload("tiktok", "c", "u", "2026-12-19T09:30:00", "Europe/Istanbul", EXAMPLE, "tech")
        self.assertEqual(tt["tiktokData"]["privacyOption"], "PUBLIC_TO_EVERYONE")

    def test_parse_post(self):
        resp = {"data": {"id": 42, "providers": [{"network": "youtube", "status": "PUBLISHED",
                                                   "publicUrl": "https://youtu.be/x"}]}}
        self.assertEqual(parse_post(resp), {"id": "42", "status": "PUBLISHED", "link": "https://youtu.be/x",
                                            "detail": None})


class PaidGuardTests(unittest.TestCase):
    def test_runway_refuses_without_paid_switch(self):
        import os
        from studio.comedy import Runway, RunwayError
        from studio.config import Settings
        os.environ.pop("STUDIO_PAID_GENERATION", None)
        s = Settings()
        s.runway_api_key, s.runway_daily_credit_cap = "key_test", 1000
        with tempfile.TemporaryDirectory() as d:
            rw = Runway(s, Ledger(Path(d) / "s.db"), None)
            with self.assertRaises(RunwayError):
                rw._budget(10)


class GoogleTTSGuardTests(unittest.TestCase):
    def _settings(self, **kw):
        from studio.config import Settings
        s = Settings()
        s.tts_enabled = False
        s.google_tts_api_key = None
        s.google_tts_credentials_json = None
        for k, v in kw.items():
            setattr(s, k, v)
        return s

    def test_synthesis_refused_while_switch_off(self):
        from studio.tts import GoogleTTS
        with self.assertRaises(RuntimeError) as cm:
            GoogleTTS(self._settings(google_tts_api_key="AIza-test"))
        self.assertIn("disabled", str(cm.exception))

    def test_check_reports_missing_without_network(self):
        from studio.check import check_google_tts
        self.assertEqual(check_google_tts(self._settings())["status"], "EKSİK")

    def test_bad_service_account_json_is_reported_without_echo(self):
        from studio.check import check_google_tts
        secret = '{"type": "authorized_user", "client_secret": "SUPERSECRET"}'
        row = check_google_tts(self._settings(google_tts_credentials_json=secret))
        self.assertEqual(row["status"], "HATA")
        self.assertNotIn("SUPERSECRET", row["detail"])

    def test_google_error_is_explained(self):
        from unittest.mock import MagicMock
        from studio.check import explain_google_error
        r = MagicMock(status_code=403)
        r.json.return_value = {"error": {"status": "PERMISSION_DENIED", "message": "Requests are blocked.",
                                         "details": [{"reason": "API_KEY_SERVICE_BLOCKED"}]}}
        out = explain_google_error(r, self._settings(google_tts_api_key="AIzaX"))
        self.assertIn("kısıtlanmamış", out)
        self.assertIn("API_KEY_SERVICE_BLOCKED", out)

    def test_free_only_guard_blocks_paid_usage(self):
        from studio.pipeline import CostGuardError, guard_google_cost
        s = self._settings(google_tts_api_key="AIzaX")
        s.tts_provider = "google"
        s.google_tts_free_chars_month = 0  # free tier already used up
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(CostGuardError):
                guard_google_cost(s, Ledger(Path(d) / "s.db"), EXAMPLE)
            s.google_tts_free_chars_month = 4_000_000
            guard_google_cost(s, Ledger(Path(d) / "s.db"), EXAMPLE)  # within free tier: allowed

    def test_mask_removes_secret(self):
        from studio.google_auth import mask
        s = self._settings(google_tts_api_key="AIzaSECRET")
        self.assertEqual(mask("bad key AIzaSECRET", s), "bad key ***")


if __name__ == "__main__":
    unittest.main()
