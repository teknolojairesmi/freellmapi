"""Command line: python -m studio <command>

  check [--only a,b]       read-only test of integrations (posts nothing, spends nothing);
                           names: ffmpeg, llm, google_tts, runway, metricool, safety
  add <script.json>        register a hand-written script (dedupe + cost estimate)
  generate <tech|comedy>   write a new script with the LLM and register it
  test-render <script.json> register (or reuse) a tech script, produce it once, print QC
  produce <video_id>       voice, sound, render and QC one video
  daily                    produce today's quota: 2 tech videos (Motor B) for 20:00 and 21:00;
                           Motor A (3D comedy) is switched off
  backup                   copy this engine's ledger to data/backups/ (dated, kept)
  archive                  upload finished videos (+ voice/mix audio) to the permanent media release
  run-log                  upload this run's report, event log and cost records to the release
  approve <video_id>       mark a QC-passed video as approved by the user
  publish [video_id]       upload + schedule approved videos (all QC-passed ones in auto mode)
  sync                     refresh publish status/links, renew tokens, retry failed posts
  due                      publish Instagram/TikTok posts whose slot time has come (direct API)
  tiktok-auth-url          print the TikTok authorisation link (client key is not secret)
  tiktok-auth              exchange TIKTOK_AUTH_CODE (secret) for a refresh token, stored as a secret
  report [YYYYMMDD]        daily production & publishing report
  estimate <script.json>   cost estimate without producing
  brands                   list Metricool brands (to find blogId)
  stock                        stock QC-passed videos with ready-to-paste texts (no posting)
  enable-auto / disable-auto   switch automatic publishing mode
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import costs, pipeline, report
from .config import load
from .db import Ledger
from .script import load_script


def main(argv: list[str]) -> int:
    if not argv or argv[0] in {"-h", "--help", "help"}:
        print(__doc__)
        return 0
    s = load()
    ledger = Ledger(s.db_path)
    cmd, args = argv[0], argv[1:]

    if cmd == "check":
        from .check import run
        annotate = "--annotate" in args
        only = None
        if "--only" in args:
            only = args[args.index("--only") + 1].split(",")
        rows = run(s, only)
        for r in rows:
            print(f"{r['status']:6} {r['integration']:28} {r['detail']}")
            if annotate:  # GitHub Actions annotation, readable from the PR checks
                level = "notice" if r["status"] == "OK" else "warning"
                print(f"::{level} title={r['integration']}::{r['status']} - {r['detail']}")
        return 0 if all(r["status"] == "OK" for r in rows) else 1
    if cmd == "add":
        script = load_script(Path(args[0]))
        vid = pipeline.register(s, ledger, script)
        print(vid)
    elif cmd == "estimate":
        print(json.dumps(costs.estimate(s, ledger, load_script(Path(args[0]))), ensure_ascii=False, indent=2))
    elif cmd == "generate":
        from .script import generate
        engine = args[0]
        from .trends import notes
        script = generate(s, engine, ledger.recent_topics(engine), notes(s, ledger, engine), ledger=ledger)
        print(pipeline.register(s, ledger, script))
    elif cmd == "test-render":
        from .script import topic_key
        script = load_script(Path(args[0]))
        if script.get("engine") != "tech":
            print("test-render only supports the tech engine (no paid generation)")
            return 2
        existing = [v for v in ledger.videos() if v["topic_key"] == topic_key(script["topic"])]
        vid = existing[0]["id"] if existing else pipeline.register(s, ledger, script)
        print(json.dumps(costs.estimate(s, ledger, script), ensure_ascii=False))
        res = pipeline.produce(s, ledger, vid, retries=0)
        print(vid)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    elif cmd in ("youtube-private-test", "youtube-public-test"):
        # One real YouTube test upload of a QC-passed tech video, then the
        # privacy is read back from YouTube.
        # - youtube-private-test: private, no publish time; never becomes public.
        # - youtube-public-test: PUBLIC (only on the user's explicit request);
        #   succeeds only if YouTube itself reports the video as public.
        from . import platforms
        from .script import render_caption
        public = cmd == "youtube-public-test"
        ids = [a for a in args if not a.startswith("-")]
        if len(ids) > 1:
            print("Yalnızca bir video kimliği verilebilir")
            return 2
        if not platforms.configured(s, "youtube"):
            print("EKSİK - YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN boş; yükleme yapılmadı")
            return 3
        done = [v for v in ledger.videos() if v["video_path"] and Path(v["video_path"]).exists()
                and v["status"] == "qc_passed" and v["engine"] == "tech" and (not ids or v["id"] == ids[0])]
        if not done:
            print("Kalite kontrolünden geçmiş test videosu yok; yükleme yapılmadı")
            return 1
        v = done[-1]
        cap = json.loads(v["script_json"])["captions"]["youtube"]
        if public:
            out = platforms.youtube_publish(s, Path(v["video_path"]), cap, render_caption("youtube", cap))
        else:
            cap = {**cap, "title": f"[TEST] {cap.get('title', '')}"[:100]}
            out = platforms.youtube_upload(s, Path(v["video_path"]), cap, render_caption("youtube", cap), None)
        st = platforms.youtube_privacy(s, out["id"])
        ledger.log("info", f"YouTube test yüklemesi ({'public' if public else 'private'}): {out['id']} durum={st}", v["id"])
        print(json.dumps({"video": v["id"], "youtube_id": out["id"], "link": out["link"], **st},
                         ensure_ascii=False, indent=2))
        if public and st.get("privacy") != "public":
            print(f"UYARI - video yüklendi ama YouTube herkese açık göstermiyor (durum: {st.get('privacy')})")
            return 4
        if not public and (st.get("privacy") != "private" or st.get("publish_at")):
            print("UYARI - video gizli değil veya yayın zamanı var; hemen kontrol edin")
            return 4
        return 0
    elif cmd == "produce":
        print(json.dumps(pipeline.produce(s, ledger, args[0]), ensure_ascii=False, indent=2))
    elif cmd == "daily":
        from .scheduler import run_daily
        print(json.dumps(run_daily(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "extra":   # manual batch: N more videos today, even if today's quota is done
        from .scheduler import run_daily
        n = int(args[0]) if args else 5
        if not 1 <= n <= 5:
            print("extra: 1-5 videos")
            return 2
        print(json.dumps(run_daily(s, ledger, extra=n), ensure_ascii=False, indent=2))
    elif cmd == "backup":
        print(ledger.backup(s.data_dir / "backups"))
    elif cmd == "archive":
        from .storage import archive_all
        print(json.dumps(archive_all(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "stock":
        from .storage import stock_videos
        print(json.dumps(stock_videos(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "run-log":
        from .storage import store_run_log
        print(json.dumps(store_run_log(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "approve":
        from .publisher import approve
        approve(ledger, args[0], args[1] if len(args) > 1 else "user")
        print("approved", args[0])
    elif cmd == "publish":
        from .publisher import publish_ready
        print(json.dumps(publish_ready(s, ledger, args[0] if args else None), ensure_ascii=False, indent=2))
    elif cmd == "due":
        from .publisher import maintain_tokens, run_due
        maintain_tokens(s, ledger)
        print(json.dumps(run_due(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "tiktok-auth-url":
        from urllib.parse import urlencode
        if not s.tiktok_client_key:
            print("TIKTOK_CLIENT_KEY boş")
            return 1
        print("https://www.tiktok.com/v2/auth/authorize/?" + urlencode({
            "client_key": s.tiktok_client_key, "scope": "user.info.basic,video.publish",
            "response_type": "code", "redirect_uri": s.tiktok_redirect_uri, "state": "teknolojai"}))
    elif cmd == "tiktok-auth":
        import os
        import requests
        from . import gh_secrets
        code = (os.environ.get("TIKTOK_AUTH_CODE") or "").strip()
        if not (code and s.tiktok_client_key and s.tiktok_client_secret):
            print("TIKTOK_AUTH_CODE, TIKTOK_CLIENT_KEY veya TIKTOK_CLIENT_SECRET boş")
            return 1
        from urllib.parse import unquote
        r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=30,
                          headers={"Content-Type": "application/x-www-form-urlencoded"},
                          data={"client_key": s.tiktok_client_key, "client_secret": s.tiktok_client_secret,
                                "code": unquote(code), "grant_type": "authorization_code",
                                "redirect_uri": s.tiktok_redirect_uri})
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if "refresh_token" not in body:
            print(f"TikTok kod değişimi başarısız: HTTP {r.status_code} {body.get('error', '')} "
                  f"{body.get('error_description', '')}"[:300])
            return 1
        gh_secrets.store(s, "TIKTOK_REFRESH_TOKEN", body["refresh_token"])
        print(f"TikTok bağlandı (kapsam: {body.get('scope')}); yenileme anahtarı GitHub secret'ına kaydedildi")
    elif cmd == "sync":
        from .publisher import maintain_tokens, sync_status
        if s.publisher == "direct":
            maintain_tokens(s, ledger)
            print(json.dumps(sync_status(s, ledger), ensure_ascii=False, indent=2))
            return 0
        if not s.metricool_token:
            print("Metricool bağlı değil; durum senkronu atlandı")
            return 0
        print(json.dumps(sync_status(s, ledger), ensure_ascii=False, indent=2))
        # Controlled retry of posts that Metricool reported as failed.
        from .publisher import auto_mode, publish_ready
        if auto_mode(s, ledger):
            print(json.dumps(publish_ready(s, ledger), ensure_ascii=False, indent=2))
    elif cmd == "brands":
        from .metricool import Metricool
        print(json.dumps(Metricool.from_settings(s).brands(), ensure_ascii=False, indent=2))
    elif cmd == "report":
        print(report.daily(s, ledger, args[0] if args else None))
    elif cmd == "enable-auto":
        ledger.set_setting("auto_publish_approved_by_user", "yes")
        print("auto-publish enabled (also requires STUDIO_AUTO_PUBLISH=true)")
    elif cmd == "disable-auto":
        ledger.set_setting("auto_publish_approved_by_user", "no")
        print("auto-publish disabled")
    else:
        print(f"unknown command {cmd}\n{__doc__}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
