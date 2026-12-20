"""All settings come from environment variables so secrets never live in the repo."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from studio/.env (git-ignored). Real environment wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


# studio/.env first, then the repository root .env (both git-ignored).
_load_dotenv(Path(os.environ.get("STUDIO_ENV_FILE", str(STUDIO_ROOT / ".env"))))
_load_dotenv(STUDIO_ROOT.parent / ".env")


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is not None:
        value = value.strip()  # pasted secrets often carry a trailing newline or space
    return value if value not in (None, "") else default


def _flag(name: str, default: bool = False) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "evet"}


GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_FALLBACK_MODEL = "gemini-3.5-flash-lite"
GEMINI_DEFAULT_MODEL = "gemini-3.8-flash"

ENGINE_ALIASES = {"a": "comedy", "motor-a": "comedy", "comedy": "comedy",
                  "b": "tech", "motor-b": "tech", "tech": "tech"}
ENGINE_DB = {"comedy": "motor-a.db", "tech": "motor-b.db"}
ENGINE_LABEL = {"comedy": "Motor A (3D komedi)", "tech": "Motor B (teknoloji)"}


def _engine_name(value: str | None) -> str | None:
    if not value:
        return None
    key = value.strip().lower()
    if key not in ENGINE_ALIASES:
        raise ValueError(f"STUDIO_ENGINE must be A/comedy or B/tech, got {value!r}")
    return ENGINE_ALIASES[key]


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("STUDIO_DATA_DIR", str(STUDIO_ROOT / "data"))))
    timezone: str = field(default_factory=lambda: _env("STUDIO_TIMEZONE", "Europe/Istanbul"))

    # Script writing goes through any OpenAI-compatible endpoint, by default the
    # freellmapi gateway that lives in this repository.
    # If STUDIO_LLM_BASE_URL is empty but GEMINI_API_KEY is set, Google's free
    # Gemini API is used through its official OpenAI-compatible endpoint.
    llm_base_url: str | None = field(default_factory=lambda: _env("STUDIO_LLM_BASE_URL")
                                     or (GEMINI_OPENAI_BASE if _env("GEMINI_API_KEY") else None))
    llm_api_key: str | None = field(default_factory=lambda: _env("STUDIO_LLM_API_KEY") or _env("GEMINI_API_KEY"))
    llm_model: str = field(default_factory=lambda: _env("STUDIO_LLM_MODEL")
                           or (GEMINI_DEFAULT_MODEL if _env("GEMINI_API_KEY") and not _env("STUDIO_LLM_BASE_URL")
                               else "auto"))
    # Used only when the main model's free daily quota is used up (HTTP 429).
    # Gemini 3.8 Flash allows ~20 free requests a day; Flash-Lite many more.
    llm_fallback_model: str = field(default_factory=lambda: _env("STUDIO_LLM_FALLBACK_MODEL")
                                    or (GEMINI_FALLBACK_MODEL if _env("GEMINI_API_KEY")
                                        and not _env("STUDIO_LLM_BASE_URL") else ""))
    # Hard ceiling of script-writing calls per engine per day (free quota guard).
    llm_max_calls_per_day: int = field(default_factory=lambda: int(_env("STUDIO_LLM_MAX_CALLS_PER_DAY", "18")))
    # Metricool Free plan: at most 20 scheduled posts a month (user: stay on the free plan).
    # When the budget is used up, videos wait in the queue; nothing paid is started.
    monthly_post_limit: int = field(default_factory=lambda: int(_env("STUDIO_MONTHLY_POST_LIMIT", "20")))

    # Which engine this process runs: "comedy" (Motor A) or "tech" (Motor B).
    # Each engine keeps its own ledger file (history, QC, costs, posts).
    engine: str | None = field(default_factory=lambda: _engine_name(_env("STUDIO_ENGINE")))
    # Networks to publish to. Facebook Reels is supported but only listed once the
    # Facebook page is connected in Metricool.
    platforms: tuple = field(default_factory=lambda: tuple(
        p.strip() for p in _env("STUDIO_PLATFORMS", "instagram,youtube,tiktok").split(",") if p.strip()))

    # Voice. "google" is the production voice; "gateway" uses freellmapi's
    # /v1/audio/speech; "espeak" is an offline robotic voice for pipeline tests only.
    tts_provider: str = field(default_factory=lambda: _env("STUDIO_TTS_PROVIDER", "google"))
    google_tts_api_key: str | None = field(default_factory=lambda: _env("GOOGLE_TTS_API_KEY"))
    # Alternative to the API key: the service-account JSON itself (kept in memory only).
    google_tts_credentials_json: str | None = field(default_factory=lambda: _env("GOOGLE_TTS_CREDENTIALS_JSON"))
    # Master switch for real Google voice synthesis (billed per character after the
    # free tier). Off by default; only the user turns it on (STUDIO_TTS_ENABLED=true).
    tts_enabled: bool = field(default_factory=lambda: _flag("STUDIO_TTS_ENABLED", False))
    google_tts_voice: str = field(default_factory=lambda: _env("GOOGLE_TTS_VOICE", "tr-TR-Wavenet-E"))
    google_tts_rate: float = field(default_factory=lambda: float(_env("GOOGLE_TTS_SPEAKING_RATE", "1.15")))
    # USD per character after the free tier (WaveNet: 4M free chars/month, then $4 / 1M).
    google_tts_usd_per_char: float = field(default_factory=lambda: float(_env("GOOGLE_TTS_USD_PER_CHAR", "0.000004")))
    google_tts_free_chars_month: int = field(default_factory=lambda: int(_env("GOOGLE_TTS_FREE_CHARS", "4000000")))
    # Free-only mode: refuse any synthesis that would leave the monthly free tier.
    tts_free_only: bool = field(default_factory=lambda: _flag("STUDIO_TTS_FREE_ONLY", True))
    # Shared monthly stop line for ALL workflows together (counter on branch studio-usage),
    # kept well below the 4M free WaveNet characters.
    tts_monthly_cap: int = field(default_factory=lambda: int(_env("STUDIO_TTS_MONTHLY_CAP", "3500000")))
    # Hard ceiling per video, a guard against a runaway script.
    tts_max_chars_per_video: int = field(default_factory=lambda: int(_env("STUDIO_TTS_MAX_CHARS_PER_VIDEO", "3000")))

    # Runway (3D comedy engine).
    # RUNWAY_API_KEY is the name used in .env and GitHub secrets; RUNWAYML_API_SECRET
    # (the official SDK's name) is accepted too.
    runway_api_key: str | None = field(default_factory=lambda: _env("RUNWAY_API_KEY") or _env("RUNWAYML_API_SECRET"))
    runway_model: str = field(default_factory=lambda: _env("RUNWAY_MODEL", "gen4_turbo"))
    runway_credits_per_second: float = field(default_factory=lambda: float(_env("RUNWAY_CREDITS_PER_SECOND", "5")))
    # Master switch for anything that costs credits (Runway generation). Off by default;
    # only the user can turn it on (GitHub variable STUDIO_PAID_GENERATION=true).
    paid_generation: bool = field(default_factory=lambda: _flag("STUDIO_PAID_GENERATION", False))
    runway_daily_credit_cap: int = field(default_factory=lambda: int(_env("RUNWAY_DAILY_CREDIT_CAP", "0")))

    # Metricool.
    metricool_token: str | None = field(default_factory=lambda: _env("METRICOOL_USER_TOKEN"))
    metricool_user_id: str | None = field(default_factory=lambda: _env("METRICOOL_USER_ID"))
    metricool_blog_id: str | None = field(default_factory=lambda: _env("METRICOOL_BLOG_ID"))

    # How videos are published: "direct" = each platform's own official API (user
    # decision 2026-12-18, free, no monthly cap), "metricool" = Metricool API.
    # "none" (default since 2026-12-19): the studio only produces, checks and stocks
    # videos; the user publishes them by hand. "direct"/"metricool" are kept dormant.
    publisher: str = field(default_factory=lambda: _env("STUDIO_PUBLISHER", "none"))
    # YouTube Data API v3 (OAuth client + refresh token from the user's Google Cloud project).
    youtube_client_id: str | None = field(default_factory=lambda: _env("YOUTUBE_CLIENT_ID"))
    youtube_client_secret: str | None = field(default_factory=lambda: _env("YOUTUBE_CLIENT_SECRET"))
    youtube_refresh_token: str | None = field(default_factory=lambda: _env("YOUTUBE_REFRESH_TOKEN"))
    # Instagram API with Instagram Login (long-lived token of the professional account).
    instagram_token: str | None = field(default_factory=lambda: _env("INSTAGRAM_ACCESS_TOKEN"))
    instagram_user_id: str | None = field(default_factory=lambda: _env("INSTAGRAM_USER_ID"))
    instagram_api_version: str = field(default_factory=lambda: _env("INSTAGRAM_API_VERSION", "v23.0"))
    # TikTok Content Posting API (Direct Post).
    tiktok_client_key: str | None = field(default_factory=lambda: _env("TIKTOK_CLIENT_KEY"))
    tiktok_client_secret: str | None = field(default_factory=lambda: _env("TIKTOK_CLIENT_SECRET"))
    tiktok_refresh_token: str | None = field(default_factory=lambda: _env("TIKTOK_REFRESH_TOKEN"))
    tiktok_redirect_uri: str = field(default_factory=lambda: _env(
        "TIKTOK_REDIRECT_URI", "https://github.com/teknolojairesmi/freellmapi"))
    # Unaudited TikTok apps may only post SELF_ONLY; after the audit this can be PUBLIC_TO_EVERYONE.
    tiktok_privacy: str = field(default_factory=lambda: _env("TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE"))
    # Optional fine-grained GitHub token (this repo only, "Secrets: read and write") so the
    # studio can store renewed Instagram/TikTok tokens back into GitHub secrets by itself.
    secrets_token: str | None = field(default_factory=lambda: _env("STUDIO_SECRETS_TOKEN"))

    # Hosting for the public video URL Metricool downloads from.
    github_token: str | None = field(default_factory=lambda: _env("GITHUB_TOKEN") or _env("GH_TOKEN"))
    github_repo: str | None = field(default_factory=lambda: _env("GITHUB_REPOSITORY", "teknolojairesmi/freellmapi"))
    media_release_tag: str = field(default_factory=lambda: _env("STUDIO_MEDIA_RELEASE_TAG", "studio-media"))

    # Safety switches. Auto-publish stays off until the user explicitly approves it.
    auto_publish: bool = field(default_factory=lambda: _flag("STUDIO_AUTO_PUBLISH", False))
    dry_run: bool = field(default_factory=lambda: _flag("STUDIO_DRY_RUN", False))

    @property
    def db_path(self) -> Path:
        if self.engine:
            return self.data_dir / ENGINE_DB[self.engine]
        return self.data_dir / "studio.db"

    @property
    def output_dir(self) -> Path:
        return self.data_dir / "videos"


def load() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    s.output_dir.mkdir(parents=True, exist_ok=True)
    return s
