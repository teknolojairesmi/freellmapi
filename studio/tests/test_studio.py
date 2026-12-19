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
        s.github_token = None  # no shared counter: this ledger alone decides (local run)
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {"GITHUB_ACTIONS": ""}):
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

    def test_tech_has_four_slots_comedy_none(self):
        from studio.publisher import next_slot
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d))
            led = Ledger(Path(d) / "x.db")
            ok = ("T12:00:00", "T16:00:00", "T20:00:00", "T21:00:00")
            seen = []
            for i in range(4):
                slot = next_slot(s, led, "tech")
                self.assertTrue(slot.endswith(ok), slot)
                self.assertNotIn(slot, seen)
                seen.append(slot)
                led.claim_post(f"v{i}", "youtube", "c", slot)
            with self.assertRaises(RuntimeError):
                next_slot(s, led, "comedy")

    def test_comedy_is_switched_off(self):
        from studio.scheduler import QUOTA, run_engine
        self.assertEqual(QUOTA, {"comedy": 0, "tech": 5})
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="comedy", paid_generation=True, llm_base_url="http://x")
            out = run_engine(s, Ledger(s.db_path), "comedy")
            self.assertEqual(out["produced"], [])
            self.assertIn("kapalı", out["skipped"][0])

    def test_daily_runs_only_tech_and_survives_errors(self):
        from studio import scheduler
        calls = []

        def fake(settings, ledger, engine, extra=None):
            calls.append(engine)
            raise RuntimeError("boom")
        orig = scheduler.run_engine
        scheduler.run_engine = fake
        try:
            with tempfile.TemporaryDirectory() as d:
                s = _settings(data_dir=Path(d), engine=None, metricool_token=None)
                out = scheduler.run_daily(s, Ledger(Path(d) / "x.db"))
        finally:
            scheduler.run_engine = orig
        self.assertEqual(calls, ["tech"])
        self.assertEqual(out["engines"][0]["error"], "boom")
        self.assertIn("report", out)

    def test_failed_post_is_retried_then_given_up(self):
        from studio import publisher
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", dry_run=False, platforms=["youtube"], publisher="metricool",
                          metricool_token="t", metricool_user_id="u", metricool_blog_id="b")
            led = Ledger(s.db_path)
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            led.update_video("v1", status="scheduled", public_url="https://x/v.mp4")
            led.claim_post("v1", "youtube", "c", "2026-12-20T20:00:00")
            led.update_post("v1", "youtube", status="error", attempts=1, last_error="boom")

            class FakeClient:
                calls = 0

                def schedule(self, payload):
                    FakeClient.calls += 1
                    raise publisher.MetricoolError("still down")
            orig = publisher.Metricool.from_settings
            publisher.Metricool.from_settings = staticmethod(lambda st: FakeClient())
            try:
                publisher.publish_ready(s, led)   # attempt 2
                publisher.publish_ready(s, led)   # attempt 3
                publisher.publish_ready(s, led)   # gives up, no call
            finally:
                publisher.Metricool.from_settings = orig
            row = led.get_post("v1", "youtube")
            self.assertEqual(FakeClient.calls, 2)
            self.assertEqual(row["attempts"], 3)
            self.assertEqual(row["status"], "gave_up")

    def test_free_limit_queues_videos(self):
        from studio import publisher
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", dry_run=False, monthly_post_limit=2, publisher="metricool",
                          platforms=["youtube", "instagram", "tiktok"],
                          metricool_token="t", metricool_user_id="u", metricool_blog_id="b")
            led = Ledger(s.db_path)
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            led.update_video("v1", status="qc_passed", public_url="https://x/v.mp4")
            led.set_setting("auto_publish_approved_by_user", "yes")
            s = _settings(**{**s.__dict__, "auto_publish": True})
            orig = publisher.Metricool.from_settings
            publisher.Metricool.from_settings = staticmethod(lambda st: self.fail("must not call Metricool"))
            try:
                out = publisher.publish_ready(s, led)
            finally:
                publisher.Metricool.from_settings = orig
            self.assertIn("limit", out[0]["queued"])
            self.assertEqual(led.get_video("v1")["status"], "qc_passed")   # kept, not published
            self.assertIsNone(led.get_post("v1", "youtube"))

    def test_no_metricool_connection_queues_videos(self):
        from studio import publisher
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", dry_run=False, metricool_token=None, publisher="metricool")
            led = Ledger(s.db_path)
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            led.update_video("v1", status="approved")
            out = publisher.publish_ready(s, led)
            self.assertIn("bağlantısı yok", out[0]["queued"])
            self.assertEqual(led.get_video("v1")["status"], "approved")

    def test_direct_publishing_flow(self):
        """Every platform waits for its slot; YouTube is uploaded PUBLIC at the slot."""
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        from studio import platforms, publisher
        calls = []

        def fake_yt(settings, path, cap, desc):
            calls.append(("youtube", path))
            return {"id": "yt1", "status": "published", "link": "https://youtube.com/shorts/yt1", "privacy": "public"}

        def fake_ig(settings, url, caption):
            calls.append(("instagram", url))
            return {"id": "ig1", "status": "published", "link": "https://instagram.com/reel/x"}

        def fake_tt(settings, path, caption, dur):
            calls.append(("tiktok", dur))
            raise platforms.UncertainError("connection reset during upload")
        saved = (platforms.youtube_publish, platforms.instagram_publish, platforms.tiktok_publish)
        platforms.youtube_publish, platforms.instagram_publish, platforms.tiktok_publish = fake_yt, fake_ig, fake_tt
        try:
            with tempfile.TemporaryDirectory() as d:
                s = _settings(data_dir=Path(d), engine="tech", dry_run=False, publisher="direct",
                              platforms=["youtube", "instagram", "tiktok"],
                              youtube_client_id="i", youtube_client_secret="s", youtube_refresh_token="r",
                              instagram_token="ig", tiktok_client_key="k", tiktok_client_secret="s",
                              tiktok_refresh_token="r")
                led = Ledger(s.db_path)
                led.add_video("v1", "tech", "t", "t", EXAMPLE)
                video = Path(d) / "v.mp4"
                video.write_bytes(b"0")
                led.update_video("v1", status="approved", video_path=str(video), public_url="https://x/v.mp4")
                out = publisher.publish_ready(s, led)
                self.assertEqual(calls, [])                           # nothing is sent before the slot
                self.assertIn("queued", out[0]["platforms"]["youtube"])
                slot = led.get_post("v1", "youtube")["scheduled_for"]
                self.assertTrue(slot.endswith(("T12:00:00", "T16:00:00", "T20:00:00", "T21:00:00")))
                self.assertEqual(publisher.run_due(s, led), [])       # slot not reached yet
                past = (datetime.now(ZoneInfo(s.timezone)) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
                for pl in ("youtube", "instagram", "tiktok"):
                    led.update_post("v1", pl, scheduled_for=past)
                done = {r["platform"]: r["status"] for r in publisher.run_due(s, led)}
                self.assertEqual(done, {"youtube": "published", "instagram": "published", "tiktok": "uncertain"})
                # Nothing is sent twice: a second run does nothing at all.
                self.assertEqual(publisher.run_due(s, led), [])
                publisher.publish_ready(s, led)
                self.assertEqual([c[0] for c in calls], ["youtube", "instagram", "tiktok"])
                self.assertEqual(led.get_video("v1")["status"], "scheduled")
        finally:
            platforms.youtube_publish, platforms.instagram_publish, platforms.tiktok_publish = saved

    def test_youtube_kept_private_is_not_published_or_resent(self):
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        from studio import platforms, publisher
        calls = []

        def fake_upload(settings, path, cap, desc, when, privacy="private"):
            calls.append(privacy)
            return {"id": "yt9", "status": "uploaded", "link": "https://youtube.com/shorts/yt9"}

        saved = (platforms.youtube_upload, platforms.youtube_privacy)
        platforms.youtube_upload = fake_upload
        platforms.youtube_privacy = lambda settings, vid: {"privacy": "private", "upload": "uploaded",
                                                           "publish_at": None}
        try:
            with tempfile.TemporaryDirectory() as d:
                s = _settings(data_dir=Path(d), engine="tech", dry_run=False, publisher="direct",
                              platforms=["youtube"], youtube_client_id="i", youtube_client_secret="s",
                              youtube_refresh_token="r")
                led = Ledger(s.db_path)
                led.add_video("v1", "tech", "t", "t", EXAMPLE)
                video = Path(d) / "v.mp4"
                video.write_bytes(b"0")
                led.update_video("v1", status="approved", video_path=str(video))
                publisher.publish_ready(s, led)
                past = (datetime.now(ZoneInfo(s.timezone)) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
                led.update_post("v1", "youtube", scheduled_for=past)
                done = publisher.run_due(s, led)
                self.assertEqual(calls, ["public"])                   # requested as PUBLIC
                self.assertEqual(done[0]["status"], "private_locked")  # but not reported as published
                self.assertNotEqual(led.get_video("v1")["status"], "published")
                self.assertEqual(publisher.run_due(s, led), [])       # never uploaded twice
                self.assertEqual(calls, ["public"])
        finally:
            platforms.youtube_upload, platforms.youtube_privacy = saved

    def test_direct_error_is_retried_three_times(self):
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        from studio import platforms, publisher
        calls = []

        def fail(settings, url, caption):
            calls.append(1)
            raise platforms.PlatformError("HTTP 500")
        saved = platforms.instagram_publish
        platforms.instagram_publish = fail
        try:
            with tempfile.TemporaryDirectory() as d:
                s = _settings(data_dir=Path(d), engine="tech", dry_run=False, publisher="direct",
                              platforms=["instagram"], instagram_token="ig")
                led = Ledger(s.db_path)
                led.add_video("v1", "tech", "t", "t", EXAMPLE)
                led.update_video("v1", status="approved", public_url="https://x/v.mp4")
                publisher.publish_ready(s, led)
                past = (datetime.now(ZoneInfo(s.timezone)) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
                led.update_post("v1", "instagram", scheduled_for=past)
                for _ in range(5):
                    publisher.run_due(s, led)
                self.assertEqual(len(calls), 3)
                self.assertEqual(led.get_post("v1", "instagram")["status"], "gave_up")
        finally:
            platforms.instagram_publish = saved

    def test_direct_without_connections_keeps_video_queued(self):
        from studio import publisher
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", dry_run=False, publisher="direct",
                          youtube_client_id=None, instagram_token=None, tiktok_client_key=None)
            led = Ledger(s.db_path)
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            led.update_video("v1", status="approved")
            out = publisher.publish_ready(s, led)
            self.assertIn("bağlantısı yok", out[0]["queued"])
            self.assertEqual(led.get_video("v1")["status"], "approved")
            self.assertIsNone(led.get_post("v1", "youtube"))

    def test_platform_errors_hide_secrets(self):
        from studio import platforms
        s = _settings(youtube_refresh_token="SECRET-REFRESH", instagram_token="SECRET-IG")
        self.assertNotIn("SECRET", platforms._scrub(s, "bad token SECRET-REFRESH and SECRET-IG"))

    def test_facebook_reel_payload(self):
        p = build_payload("facebook", "fb", "https://x/v.mp4", "2026-12-20T20:00:00", "Europe/Istanbul",
                          COMEDY, "comedy")
        self.assertEqual(p["facebookData"], {"type": "REEL"})
        self.assertEqual(p["providers"], [{"network": "facebook"}])

    def test_daily_script_call_cap(self):
        from studio.script import ScriptError, _check_calls, _record_call
        with tempfile.TemporaryDirectory() as d:
            s = _settings(llm_max_calls_per_day=2)
            led = Ledger(Path(d) / "x.db")
            for _ in range(2):
                _check_calls(s, led)
                _record_call(led)
            with self.assertRaises(ScriptError):
                _check_calls(s, led)

    def test_failed_model_call_uses_no_quota(self):
        from unittest import mock
        from studio import script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(llm_base_url="https://x", llm_max_calls_per_day=2)
            led = Ledger(Path(d) / "x.db")
            with mock.patch.object(script, "_chat", side_effect=script.ScriptUnavailable("down")):
                with self.assertRaises(script.ScriptUnavailable):
                    script.generate(s, "tech", [], ledger=led)
            self.assertEqual(led.day_units("llm", __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%d")), 0)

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




class FreeTierGuardTests(unittest.TestCase):
    def test_shared_counter_blocks_over_monthly_cap(self):
        from studio import pipeline, usage
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", github_token="t", tts_free_only=True,
                          tts_monthly_cap=3_500_000)
            led = Ledger(s.db_path)
            orig = usage.used_this_month
            usage.used_this_month = lambda st: 3_499_900
            try:
                with self.assertRaises(pipeline.CostGuardError):
                    pipeline.guard_google_cost(s, led, EXAMPLE)
                usage.used_this_month = lambda st: 10_000
                pipeline.guard_google_cost(s, led, EXAMPLE)  # well under the cap: allowed
            finally:
                usage.used_this_month = orig

    def test_ci_without_token_refuses(self):
        from unittest import mock
        from studio import pipeline
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {"GITHUB_ACTIONS": "true"}):
            s = _settings(data_dir=Path(d), engine="tech", github_token=None, tts_free_only=True)
            with self.assertRaises(pipeline.CostGuardError):
                pipeline.guard_google_cost(s, Ledger(s.db_path), EXAMPLE)

    def test_unreadable_counter_refuses_in_free_only_mode(self):
        from studio import pipeline, usage
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", github_token="t", tts_free_only=True)

            def boom(st):
                raise usage.UsageError("HTTP 500")
            orig = usage.used_this_month
            usage.used_this_month = boom
            try:
                with self.assertRaises(pipeline.CostGuardError):
                    pipeline.guard_google_cost(s, Ledger(s.db_path), EXAMPLE)
            finally:
                usage.used_this_month = orig

    def test_voice_cache_bills_only_once(self):
        import numpy as np
        from studio import pipeline, tts
        calls = []

        class Fake:
            def scene(self, text):
                calls.append(text)
                return tts.SceneVoice(np.zeros(2400, np.float32), [tts.Chunk("merhaba", 0.0, 0.1)], 123)
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d))
            a, fresh1 = pipeline.cached_scene_voice(s, Fake(), "Merhaba dünya")
            b, fresh2 = pipeline.cached_scene_voice(s, Fake(), "Merhaba dünya")
            self.assertEqual((fresh1, fresh2), (True, False))
            self.assertEqual(len(calls), 1)
            self.assertEqual(b.chunks[0].text, "merhaba")
            self.assertEqual(b.characters, 123)

    def test_usage_add_retries_on_conflict(self):
        import base64
        import json as _json
        from unittest import mock
        from studio import usage
        s = _settings(github_token="t", github_repo="o/r")
        state = {"data": {}, "sha": "a", "puts": 0}

        class R:
            def __init__(self, code, body=None):
                self.status_code, self._b = code, body or {}

            def json(self):
                return self._b

        def get(url, **kw):
            if "/git/ref/" in url:
                return R(200)
            return R(200, {"content": base64.b64encode(_json.dumps(state["data"]).encode()).decode(),
                           "sha": state["sha"]})

        def put(url, **kw):
            state["puts"] += 1
            if state["puts"] == 1:
                return R(409)
            state["data"] = _json.loads(base64.b64decode(kw["json"]["content"]))
            return R(200)
        with mock.patch("requests.get", side_effect=get), mock.patch("requests.put", side_effect=put), \
                mock.patch("time.sleep"):
            total = usage.add(s, 857, "test")
        self.assertEqual(total, 857)
        self.assertEqual(state["puts"], 2)

    def test_same_name_asset_keeps_old_copy(self):
        from unittest import mock
        from studio import storage
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "v.mp4"
            f.write_bytes(b"new render")
            s = _settings(github_token="t", github_repo="o/r")
            rel = {"upload_url": "https://uploads/x{?name}", "assets": [
                {"id": 7, "name": "v.mp4", "size": 3, "created_at": "2026-12-18T13:39:52Z",
                 "browser_download_url": "https://old"}]}
            patched = {}

            class R:
                status_code = 201

                def json(self):
                    return {"browser_download_url": "https://new"}

            def patch(url, **kw):
                patched["name"] = kw["json"]["name"]
                return R()
            with mock.patch.object(storage, "_release", return_value=rel), \
                    mock.patch("requests.patch", side_effect=patch), mock.patch("requests.post", return_value=R()):
                url = storage.publish_file(s, f, "v.mp4")
            self.assertEqual(url, "https://new")
            self.assertEqual(patched["name"], "v-eski-20261218T133952.mp4")


class RobustnessTests(unittest.TestCase):
    def test_audio_fit_matches_any_length(self):
        import numpy as np
        from studio import audio
        rng = np.random.default_rng(1)
        for n in (1744084, 1744083):  # the real failing length from the first main-branch run
            self.assertEqual(len(audio.fit(audio.ambience(rng, n / audio.SR), n)), n)

    def test_script_model_busy_is_retried(self):
        from unittest import mock
        from studio import script

        class R:
            def __init__(self, code):
                self.status_code = code

            def raise_for_status(self):
                pass

            def json(self):
                return {"choices": [{"message": {"content": "{}"}}]}
        s = _settings(llm_base_url="https://x", llm_api_key="k")
        with mock.patch("requests.post", side_effect=[R(503), R(429), R(200)]) as post, mock.patch("time.sleep"):
            self.assertEqual(script._chat(s, "sys", "user"), "{}")
        self.assertEqual(post.call_count, 3)
        with mock.patch("requests.post", return_value=R(503)), mock.patch("time.sleep"):
            with self.assertRaises(script.ScriptError):
                script._chat(s, "sys", "user")

    def test_read_timeout_is_not_resent(self):
        from unittest import mock
        import requests
        from studio import script
        s = _settings(llm_base_url="https://x", llm_api_key="k")
        with mock.patch("requests.post", side_effect=requests.exceptions.ReadTimeout()) as post, \
                mock.patch("time.sleep"):
            with self.assertRaises(script.ScriptUnavailable):
                script._chat(s, "sys", "user")
        self.assertEqual(post.call_count, 1)

    def test_timed_out_call_still_counts(self):
        from datetime import datetime, timezone
        from unittest import mock
        from studio import script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(llm_base_url="https://x", llm_max_calls_per_day=5)
            led = Ledger(Path(d) / "x.db")
            with mock.patch.object(script, "_chat", side_effect=script.ScriptTimeout("slow")):
                with self.assertRaises(script.ScriptTimeout):
                    script.generate(s, "tech", [], ledger=led)
            self.assertEqual(led.day_units("llm", datetime.now(timezone.utc).strftime("%Y-%m-%d")), 1)

    def test_invalid_model_address_fails_at_once(self):
        from unittest import mock
        from studio import script
        s = _settings(llm_base_url="not a url", llm_api_key="k")
        with mock.patch("time.sleep") as sleep:
            with self.assertRaises(script.ScriptError):
                script._chat(s, "sys", "user")
        self.assertEqual(sleep.call_count, 1)  # only the initial zero wait

    def test_model_outage_stops_the_day_after_one_try(self):
        from unittest import mock
        from studio import scheduler, script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", llm_base_url="http://x", tts_provider="espeak")
            with mock.patch.object(scheduler, "generate", side_effect=script.ScriptUnavailable("down")) as gen, \
                    mock.patch.object(scheduler.trends, "notes", return_value=""):
                out = scheduler.run_engine(s, Ledger(s.db_path), "tech")
        self.assertEqual(gen.call_count, 1)
        self.assertEqual(len(out["skipped"]), 1)

    def test_fit_returns_a_copy(self):
        import numpy as np
        from studio import audio
        x = np.ones(10, np.float32)
        y = audio.fit(x, 5)
        y[:] = 0
        self.assertEqual(float(x.sum()), 10.0)

    def test_one_failed_script_does_not_stop_the_day(self):
        from unittest import mock
        import requests
        from studio import scheduler
        calls = []

        def gen(*a, **k):
            calls.append(1)
            raise requests.HTTPError("503 Server Error")
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", llm_base_url="http://x", tts_provider="espeak")
            with mock.patch.object(scheduler, "generate", side_effect=gen), \
                    mock.patch.object(scheduler.trends, "notes", return_value=""):
                out = scheduler.run_engine(s, Ledger(s.db_path), "tech")
        self.assertEqual(len(calls), 5)          # all five daily videos were attempted
        self.assertEqual(len(out["skipped"]), 5)


class YouTubePrivateTestUploadTests(unittest.TestCase):
    """The test upload must stay private forever: no publishAt is sent."""

    def _run_upload(self, when):
        from studio import platforms
        sent = {}

        class Resp:
            def __init__(self, code=200, body=None, headers=None):
                self.status_code, self._body, self.headers, self.text = code, body or {}, headers or {}, ""

            def json(self):
                return self._body

        def fake_post(url, **kw):
            if "token" in url:
                return Resp(body={"access_token": "x"})
            sent["meta"] = kw["json"]
            return Resp(headers={"Location": "https://upload.example/session"})

        def fake_put(url, **kw):
            return Resp(body={"id": "abc123"})

        saved = (platforms.requests.post, platforms.requests.put)
        platforms.requests.post, platforms.requests.put = fake_post, fake_put
        try:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "v.mp4"
                f.write_bytes(b"0" * 10)
                s = _settings(youtube_client_id="i", youtube_client_secret="s", youtube_refresh_token="r")
                out = platforms.youtube_upload(s, f, {"title": "t"}, "desc", when)
        finally:
            platforms.requests.post, platforms.requests.put = saved
        return out, sent["meta"]["status"]

    def test_test_upload_is_private_without_publish_time(self):
        out, status = self._run_upload(None)
        self.assertEqual(status["privacyStatus"], "private")
        self.assertNotIn("publishAt", status)
        self.assertEqual(out["status"], "private")

    def test_scheduled_upload_keeps_publish_time(self):
        out, status = self._run_upload("2026-12-19T12:00")
        self.assertEqual(status["privacyStatus"], "private")
        self.assertEqual(status["publishAt"], "2026-12-19T09:00:00Z")
        self.assertEqual(out["status"], "scheduled")

    def test_command_refuses_without_youtube_secrets(self):
        import os
        from studio.__main__ import main
        keys = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
        saved = {k: os.environ.pop(k, None) for k in keys}
        old_dir = os.environ.get("STUDIO_DATA_DIR")
        try:
            with tempfile.TemporaryDirectory() as d:
                os.environ["STUDIO_DATA_DIR"] = d
                self.assertEqual(main(["youtube-private-test"]), 3)
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
            if old_dir is None:
                os.environ.pop("STUDIO_DATA_DIR", None)
            else:
                os.environ["STUDIO_DATA_DIR"] = old_dir


class YouTubeReadBackTests(unittest.TestCase):
    def _publish(self, readback):
        from studio import platforms
        saved = (platforms.youtube_upload, platforms.youtube_privacy)
        platforms.youtube_upload = lambda *a, **k: {"id": "y1", "status": "uploaded", "link": "l"}
        platforms.youtube_privacy = lambda settings, vid: readback
        try:
            return platforms.youtube_publish(_settings(), Path("x.mp4"), {}, "d")
        finally:
            platforms.youtube_upload, platforms.youtube_privacy = saved

    def test_empty_read_back_is_uploaded_not_locked(self):
        self.assertEqual(self._publish({})["status"], "uploaded")

    def test_public_and_private_read_back(self):
        self.assertEqual(self._publish({"privacy": "public", "upload": "processed"})["status"], "published")
        self.assertEqual(self._publish({"privacy": "private", "upload": "uploaded"})["status"], "private_locked")

    def test_rejected_upload_is_never_retried(self):
        from studio import platforms
        with self.assertRaises(platforms.UncertainError):
            self._publish({"privacy": "public", "upload": "rejected"})


class PackagingRulesTests(unittest.TestCase):
    def _script(self, title, yt_tags, desc="Wi-Fi 7 neden bu kadar hızlı? Üç yeniliği kısaca anlattık, sen ne düşünüyorsun? 👇 Modem, telefon ve bilgisayar tarafında neyin değiştiğini, hangi cihazların bu hızı gerçekten kullanabildiğini ve evde kurulum yaparken nelere dikkat etmen gerektiğini sade bir dille özetledik."):
        return {"captions": {
            "youtube": {"title": title, "description": desc, "hashtags": yt_tags},
            "instagram": {"caption": "x", "hashtags": ["#wifi7", "#modem", "#internet", "#teknoloji", "#ag"]},
            "tiktok": {"caption": "y", "hashtags": ["#wifi7", "#modem", "#shorts"]}}}

    def test_good_title_passes(self):
        from studio.script import packaging_problems
        self.assertEqual(packaging_problems(self._script("Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀",
                                                         ["#shorts", "#wifi7", "#modem"])), [])

    def test_placeholder_titles_are_rejected(self):
        from studio.script import packaging_problems, title_problems
        for bad in ("Test Video 🔥", "Deneme yayını 😱 bugün", "Video 1 🚀 harika içerik", ""):
            self.assertTrue(title_problems(bad) or packaging_problems(self._script(bad, ["#a", "#b"])), bad)

    def test_needs_emoji_and_specific_hashtags(self):
        from studio.script import packaging_problems
        probs = packaging_problems(self._script("Wi-Fi 7 modeminizi çöpe mi atacak?", ["#shorts", "#teknoloji"]))
        self.assertTrue(any("emoji" in p for p in probs))
        self.assertTrue(any("youtube: needs at least 2 topic-specific" in p for p in probs))

    def test_repeated_title_or_hashtags_rejected(self):
        from studio.script import packaging_problems
        sc = self._script("Wi-Fi 7 modeminizi çöpe mi atacak? 🤯", ["#shorts", "#wifi7", "#modem"])
        recent = [{"title": "wi-fi 7 modeminizi çöpe mi atacak? 🤯", "hashtags": ["#modem", "#wifi7", "#shorts"]}]
        probs = packaging_problems(sc, recent)
        self.assertTrue(any("already used" in p for p in probs))
        self.assertEqual(sum("already used" in p for p in probs), 2)

    def test_four_slots_get_four_different_angles(self):
        from studio.script import angle_for
        self.assertEqual(len({angle_for("20261219", i) for i in range(4)}), 4)
        self.assertNotEqual(angle_for("20261219", 0), angle_for("20261220", 0))


class ScriptFallbackModelTests(unittest.TestCase):
    def test_daily_quota_switches_to_fallback_without_waiting(self):
        from unittest import mock
        from studio import script
        seen = []

        class R:
            def __init__(self, code, body):
                self.status_code, self._b = code, body

            def json(self):
                return self._b

            def raise_for_status(self):
                pass

        def post(url, json=None, headers=None, timeout=None):
            seen.append(json["model"])
            if json["model"] == "main":
                return R(429, {"error": {"message": "Quota exceeded: GenerateRequestsPerDayPerProjectPerModel"}})
            return R(200, {"choices": [{"message": {"content": "{}"}}]})

        s = _settings(llm_base_url="https://x/v1", llm_api_key="k", llm_model="main", llm_fallback_model="lite")
        with mock.patch.object(script.requests, "post", post), mock.patch("time.sleep") as sleep:
            self.assertEqual(script._chat(s, "sys", "user"), "{}")
        self.assertEqual(seen, ["main", "lite"])
        self.assertTrue(all(c.args[0] == 0 for c in sleep.call_args_list))   # no 15/45/90 s waits


class StockModeTests(unittest.TestCase):
    def _script(self, title):
        sc = json.loads(json.dumps(EXAMPLE))
        sc["captions"]["youtube"].update({"title": title, "description":
                                          "Wi-Fi 7 neden bu kadar hızlı? Üç yeniliği anlattık, sen ne düşünüyorsun? 👇 Modem, telefon ve bilgisayar tarafında neyin değiştiğini, hangi cihazların bu hızı gerçekten kullanabildiğini ve evde kurulum yaparken nelere dikkat etmen gerektiğini sade bir dille özetledik.",
                                          "hashtags": ["#shorts", "#wifi7", "#modem"]})
        sc["captions"]["instagram"]["hashtags"] = ["#wifi7", "#modem", "#internet", "#teknoloji", "#ag"]
        sc["captions"]["tiktok"]["hashtags"] = ["#wifi7", "#modem", "#shorts"]
        return sc

    def test_nothing_is_published_in_stock_mode(self):
        from studio import publisher
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none", auto_publish=True)
            led = Ledger(s.db_path)
            led.add_video("v1", "tech", "t", "t", EXAMPLE)
            led.update_video("v1", status="approved")
            self.assertEqual(publisher.publish_ready(s, led), [])
            with self.assertRaises(RuntimeError):
                publisher.publish_video(s, led, "v1")
            self.assertEqual(led.posts(), [])

    def test_good_video_is_stocked_and_bad_title_rejected(self):
        from unittest import mock
        from studio import storage
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none")
            led = Ledger(s.db_path)
            for vid, title in (("v1", "Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀"), ("v2", "Test Video")):
                led.add_video(vid, "tech", vid, vid, self._script(title))
                f = Path(d) / vid / "final.mp4"
                f.parent.mkdir()
                f.write_bytes(b"0")
                led.update_video(vid, status="qc_passed", video_path=str(f),
                                 public_url=f"https://h/r/{vid}.mp4")
            uploaded = []
            with mock.patch.object(storage, "publish_file",
                                   side_effect=lambda s_, path, name, ct="": uploaded.append((name, path.read_text())) or name):
                out = storage.stock_videos(s, led)
        self.assertEqual(out, {"stocked": ["v1"], "rejected": ["v2"]})
        share = dict(uploaded)["v1-paylasim.txt"]
        self.assertIn("Başlık: Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀", share)
        self.assertIn("#wifi7", share)


def _share_of(led, vid):
    return json.loads(led.get_video(vid)["script_json"]).get("stock_time", "")


class ReviewFixesTests(unittest.TestCase):
    def test_not_found_model_falls_back_instead_of_crashing(self):
        from unittest import mock
        from studio import script
        seen = []

        class R:
            def __init__(self, code, body):
                self.status_code, self._b = code, body

            def json(self):
                return self._b

        def post(url, json=None, headers=None, timeout=None):
            seen.append(json["model"])
            if json["model"] == "main":
                return R(404, {"error": {"message": "model not found"}})
            return R(200, {"choices": [{"message": {"content": "{}"}}]})

        s = _settings(llm_base_url="https://x/v1", llm_api_key="k", llm_model="main", llm_fallback_model="lite")
        with mock.patch.object(script.requests, "post", post), mock.patch("time.sleep"):
            self.assertEqual(script._chat(s, "sys", "user"), "{}")
        self.assertEqual(seen, ["main", "lite"])

    def test_bad_key_on_every_model_is_script_unavailable(self):
        from unittest import mock
        from studio import script

        class R:
            status_code = 401

            def json(self):
                return {}

        s = _settings(llm_base_url="https://x/v1", llm_api_key="k", llm_model="main", llm_fallback_model="lite")
        with mock.patch.object(script.requests, "post", lambda *a, **k: R()), mock.patch("time.sleep"):
            with self.assertRaises(script.ScriptUnavailable):
                script._chat(s, "sys", "user")

    def test_prompt_lists_every_checked_title(self):
        from unittest import mock
        from studio import script
        recent = [{"title": f"Eski başlık numarası {i} 🤯", "hashtags": []} for i in range(55)]
        prompts = []

        def chat(settings, system, user):
            prompts.append(user)
            raise script.ScriptTimeout("stop")

        with mock.patch.object(script, "_chat", chat):
            with self.assertRaises(Exception):
                script.generate(_settings(), "tech", [], recent=recent)
        self.assertIn("Eski başlık numarası 54 🤯", prompts[0])

    def test_rejected_video_does_not_shift_suggested_times(self):
        from unittest import mock
        from studio import storage
        sc = StockModeTests()._script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none")
            led = Ledger(s.db_path)
            for vid, title in (("20261219-a", "Test Video"), ("20261219-b", "Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀"),
                               ("20261219-c", "İlk 1 GB disk neden 250 kiloydu? 😱")):
                led.add_video(vid, "tech", vid, vid, sc(title))
                led.update_video(vid, status="qc_passed", public_url=f"https://h/r/{vid}.mp4")
            led.add_video("20261219-0", "tech", "f", "f", sc("x"))
            led.update_video("20261219-0", status="failed")
            uploaded = {}
            with mock.patch.object(storage, "publish_file",
                                   side_effect=lambda s_, path, name, ct="": uploaded.setdefault(name, path.read_text())):
                storage.stock_videos(s, led)
            self.assertIn("12:00", uploaded["20261219-b-paylasim.txt"])
            self.assertIn("16:00", uploaded["20261219-c-paylasim.txt"])

    def test_local_write_error_skips_one_video_only(self):
        from unittest import mock
        from studio import storage
        sc = StockModeTests()._script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none")
            led = Ledger(s.db_path)
            for vid in ("20261219-a", "20261219-b"):
                led.add_video(vid, "tech", vid, vid, sc("Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀" + vid[-1]))
                led.update_video(vid, status="qc_passed", public_url=f"https://h/r/{vid}.mp4")
            texts = {}

            def pub(s_, path, name, ct=""):
                if name.startswith("20261219-a"):
                    raise OSError("disk full")
                texts[name] = path.read_text()
                return name

            with mock.patch.object(storage, "publish_file", side_effect=pub):
                out = storage.stock_videos(s, led)
            self.assertEqual(out["stocked"], ["20261219-b"])
            self.assertIn("Önerilen yayın saati: 12:00", texts["20261219-b-paylasim.txt"])
            self.assertEqual(_share_of(led, "20261219-b"), "12:00")

    def test_stocked_video_without_saved_time_keeps_its_slot(self):
        from studio import storage
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none")
            led = Ledger(s.db_path)
            for vid in ("20261219-a", "20261219-b"):
                led.add_video(vid, "tech", vid, vid, EXAMPLE)
                led.update_video(vid, status="stocked")
            self.assertEqual(storage.suggested_time(s, led, "20261219-a"), "12:00")
            self.assertEqual(storage.suggested_time(s, led, "20261219-b"), "16:00")

    def test_daily_list_keeps_the_time_written_in_the_share_file(self):
        from unittest import mock
        from studio import storage
        sc = StockModeTests()._script
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", publisher="none")
            led = Ledger(s.db_path)
            led.add_video("20261219-a", "tech", "a", "a", sc("Wi-Fi 7 modeminizi çöpe mi atacak? 🤯🚀"))
            led.update_video("20261219-a", status="qc_passed")        # not archived yet
            led.add_video("20261219-b", "tech", "b", "b", sc("İlk 1 GB disk neden 250 kiloydu? 😱"))
            led.update_video("20261219-b", status="qc_passed", public_url="https://h/r/b.mp4")
            with mock.patch.object(storage, "publish_file", side_effect=lambda *a, **k: "x"):
                storage.stock_videos(s, led)
                self.assertEqual(storage.suggested_time(s, led, "20261219-b"), "12:00")
                led.update_video("20261219-a", status="rejected")       # a later run rejects A
                self.assertEqual(storage.suggested_time(s, led, "20261219-b"), "12:00")

    def test_report_translates_stock_statuses(self):
        from studio.report import STATUS_TR
        self.assertIn("stocked", STATUS_TR)
        self.assertIn("rejected", STATUS_TR)


class VisualStyleTests(unittest.TestCase):
    def test_five_videos_get_five_styles_and_order_changes_daily(self):
        from studio.render_tech import STYLES, style_for
        self.assertEqual(len({style_for("20261219", i) for i in range(5)}), 5)
        self.assertNotEqual([style_for("20261219", i) for i in range(5)],
                            [style_for("20261220", i) for i in range(5)])
        self.assertTrue(set(STYLES) >= {"neon", "aurora", "uzay", "terminal", "sinema"})

    def test_every_style_renders_stat_and_compare_frames(self):
        from studio.render_tech import STYLES, H, W, Segment, TechRenderer, Timeline
        for st in STYLES:
            segs = [Segment(0, 3, "İLK DİSK", (0, 229, 255), None, 0, stat="250 KG"),
                    Segment(3, 5, "HANGİSİ?", (255, 46, 196), None, 1, compare=("HDD", "SSD")),
                    Segment(5, 7, "SON", (170, 255, 0), None, 2)]
            r = TechRenderer(Timeline(duration=8, segments=segs, hook="Kanca", hook_end=1.0, cta="Yaz",
                                      cta_start=7, seed=5, beats=[3, 5, 7], style=st))
            for sec in (0.5, 2, 3.05, 4, 6, 7.5):
                self.assertEqual(r.frame(int(sec * 30)).shape, (H, W, 3), st)

    def test_stat_and_compare_are_validated(self):
        from studio.pipeline import _compare_of, _stat_of
        self.assertEqual(_stat_of({"stat": "250 KG"}), "250 KG")
        self.assertEqual(_stat_of({"stat": "çok büyük bir değer burada"}), "")
        self.assertEqual(_stat_of({"stat": "HIZLI"}), "")
        self.assertEqual(_compare_of({"compare": ["HDD", "SSD"]}), ("HDD", "SSD"))
        self.assertIsNone(_compare_of({"compare": ["tek"]}))


class ManualBatchTests(unittest.TestCase):
    def test_extra_batch_runs_even_when_todays_quota_is_done(self):
        from unittest import mock
        from studio import scheduler
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech", llm_base_url="https://x/v1")
            led = Ledger(s.db_path)
            with mock.patch.object(scheduler, "blocked_reason", return_value=None), \
                    mock.patch.object(scheduler, "generate", side_effect=RuntimeError("x")) as gen:
                scheduler.run_engine(s, led, "tech")
                self.assertEqual(gen.call_count, 5)
                gen.reset_mock()
                scheduler.run_engine(s, led, "tech", extra=2)
                self.assertEqual(gen.call_count, 2)

    def test_second_batch_times_start_again(self):
        from studio import storage
        with tempfile.TemporaryDirectory() as d:
            s = _settings(data_dir=Path(d), engine="tech")
            led = Ledger(s.db_path)
            for i in range(5):
                led.add_video(f"20261219-{i}", "tech", str(i), str(i), EXAMPLE)
                led.update_video(f"20261219-{i}", status="stocked")
            self.assertEqual(storage.suggested_time(s, led, "20261219-9"), "12:00")

    def test_short_description_is_rejected(self):
        from studio.script import packaging_problems
        sc = PackagingRulesTests()._script("Wi-Fi 7 modeminizi çöpe mi atacak? 🤯", ["#shorts", "#wifi7", "#modem"],
                                           desc="Kısa bir açıklama. 👇")
        self.assertTrue(any("4-6" in p for p in packaging_problems(sc)))


if __name__ == "__main__":
    unittest.main()
