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


COMEDY = {
    "engine": "comedy", "topic": "Kemal bulaşık makinesi", "idea": "Kemal makineyi çalıştıramaz",
    "titles": ["a", "b", "c"], "thumbnail_idea": "köpük", "hook": "köpük patlar",
    "scenes": [{"duration": 5, "camera": "dolly in", "action": f"aksiyon {i}", "expression": "şaşkın",
                "dialogue": "", "sfx": "pop", "visual_prompt": "kitchen"} for i in range(4)],
    "cta": "Siz olsanız ne yapardınız?", "sound_design": "komik müzik",
    "captions": {
        "youtube": {"title": "Kemal ve bulaşık", "description": "yt metni", "tags": ["komedi"],
                    "hashtags": ["#shorts"]},
        "instagram": {"caption": "ig metni", "hashtags": ["#a", "#b", "#c", "#d", "#e"]},
        "tiktok": {"caption": "tt metni", "hashtags": ["#komedi"]},
        "facebook": {"caption": "fb metni", "hashtags": ["#komedi"]},
    },
}


def _settings(**kw):
    from studio.config import Settings
    s = Settings()
    for k, v in kw.items():
        setattr(s, k, v)
    return s


class EngineSeparationTests(unittest.TestCase):
    def test_comedy_example_is_valid(self):
        self.assertEqual(validate(COMEDY, "comedy"), [])

    def test_tech_format_is_rejected_in_comedy(self):
        bad = json.loads(json.dumps(COMEDY))
        bad["scenes"][0]["narration"] = "anlatıcı"
        bad["scenes"][1]["onscreen"] = "YAZI"
        self.assertTrue(any("format lock" in p for p in validate(bad, "comedy")))

    def test_comedy_format_is_rejected_in_tech(self):
        bad = json.loads(json.dumps(EXAMPLE))
        bad["scenes"][0]["dialogue"] = "replik"
        bad["scenes"][0]["camera"] = "pan"
        self.assertTrue(any("format lock" in p for p in validate(bad, "tech")))

    def test_script_for_other_engine_is_rejected(self):
        self.assertTrue(any("not 'tech'" in p for p in validate(COMEDY, "tech")))

    def test_each_engine_has_its_own_ledger(self):
        from studio.config import _engine_name
        with tempfile.TemporaryDirectory() as d:
            a = _settings(data_dir=Path(d), engine=_engine_name("A"))
            b = _settings(data_dir=Path(d), engine=_engine_name("B"))
            self.assertEqual(a.db_path.name, "motor-a.db")
            self.assertEqual(b.db_path.name, "motor-b.db")
            with self.assertRaises(ValueError):
                _engine_name("C")

    def test_register_refuses_other_engine(self):
        from studio import pipeline
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech")
            with self.assertRaises(ValueError):
                pipeline.register(s, Ledger(s.db_path), COMEDY)

    def test_fixed_slots_per_engine(self):
        from studio.publisher import next_slot
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d))
            led = Ledger(Path(d) / "x.db")
            self.assertTrue(next_slot(s, led, "comedy").endswith("T20:00:00"))
            self.assertTrue(next_slot(s, led, "tech").endswith("T21:00:00"))

    def test_comedy_is_skipped_without_paid_or_free_renderer(self):
        from studio.scheduler import run_engine
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="comedy", paid_generation=False, llm_base_url="http://x")
            out = run_engine(s, Ledger(s.db_path), "comedy")
            self.assertEqual(out["produced"], [])
            self.assertIn("ücretli", out["skipped"][0])

    def test_one_engine_failing_does_not_stop_the_other(self):
        from studio import scheduler
        calls = []

        def fake(settings, ledger, engine):
            calls.append(engine)
            if engine == "comedy":
                raise RuntimeError("boom")
            return {"engine": engine, "produced": [], "skipped": []}
        orig = scheduler.run_engine
        scheduler.run_engine = fake
        try:
            with tempfile.TemporaryDirectory() as d:
                s = _settings(data_dir=Path(d), engine=None, metricool_token=None)
                out = scheduler.run_daily(s, Ledger(Path(d) / "x.db"))
        finally:
            scheduler.run_engine = orig
        self.assertEqual(calls, ["comedy", "tech"])
        self.assertEqual(out["engines"][0]["error"], "boom")

    def test_facebook_reel_payload(self):
        p = build_payload("facebook", "fb", "https://x/v.mp4", "2026-12-20T20:00:00", "Europe/Istanbul",
                          COMEDY, "comedy")
        self.assertEqual(p["facebookData"], {"type": "REEL"})
        self.assertEqual(p["providers"], [{"network": "facebook"}])

    def test_daily_script_call_cap(self):
        from studio.script import ScriptError, _count_call
        with tempfile.TemporaryDirectory() as d:
            s = _settings(llm_max_calls_per_day=2)
            led = Ledger(Path(d) / "x.db")
            _count_call(s, led)
            _count_call(s, led)
            with self.assertRaises(ScriptError):
                _count_call(s, led)

    def test_ledger_backup(self):
        with tempfile.TemporaryDirectory() as d:
            led = Ledger(Path(d) / "motor-b.db")
            led.log("info", "x")
            dest = led.backup(Path(d) / "backups")
            self.assertTrue(dest.exists() and dest.name.startswith("motor-b-"))


class GeminiConfigTests(unittest.TestCase):
    def test_gemini_key_selects_official_openai_endpoint(self):
        import os
        from studio.config import GEMINI_OPENAI_BASE, Settings
        saved = {k: os.environ.pop(k, None) for k in ("STUDIO_LLM_BASE_URL", "STUDIO_LLM_API_KEY", "STUDIO_LLM_MODEL")}
        os.environ["GEMINI_API_KEY"] = "test-key"
        try:
            s = Settings()
            self.assertEqual(s.llm_base_url, GEMINI_OPENAI_BASE)
            self.assertEqual(s.llm_api_key, "test-key")
            self.assertTrue(s.llm_model.startswith("gemini"))
        finally:
            os.environ.pop("GEMINI_API_KEY")
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
