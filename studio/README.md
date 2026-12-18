# TEKNOLOJAİ Stüdyo — otomatik video üretim ve yayın hattı

`freellmapi` ağ geçidinin yanında çalışan, iki BAĞIMSIZ motorla günde 2 dikey video üreten
ve Metricool üzerinden Instagram Reels, YouTube Shorts, TikTok (ve bağlanınca Facebook Reels)
için planlayan modül.

| | Motor A — 3D komedi | Motor B — teknoloji |
|---|---|---|
| Günlük | 1 video | 1 video |
| Üretim | 15:00 (İstanbul) | 18:00 (İstanbul) |
| Yayın saati | 20:00 | 21:00 |
| İş akışı | `.github/workflows/studio-motor-a.yml` | `.github/workflows/studio-motor-b.yml` |
| Geçmiş / QC / maliyet | `motor-a.db`, dal `studio-data-a` | `motor-b.db`, dal `studio-data-b` |
| Biçim | altyazısız, karakterli, diyalog + efekt | Türkçe TTS, zorunlu altyazı, motion graphics |

Motorlar ayrı iş akışında, ayrı eşzamanlılık grubunda ve ayrı kayıt dosyasıyla çalışır; birinin
hatası diğerini durdurmaz. Biçim kilidi: komedi senaryosunda anlatım/ekran yazısı/altyazı,
teknoloji senaryosunda karakter/diyalog/kamera alanı reddedilir. Her çalışma kayıt dosyasını
veri dalına yeni bir commit olarak yazar (geçmiş = otomatik yedek); `backup` komutu tarihli kopya alır.
Ağ geçidinin koduna dokunmaz; senaryo yazımı için onun (veya herhangi bir OpenAI uyumlu
API'nin) `/v1/chat/completions` ucunu kullanır.

## Akış

```
senaryo (LLM, trend notları, tekrar engeli)
  -> maliyet tahmini (ledger'a "estimated" olarak yazılır)
  -> Motor B: Google TTS (SSML vurgu/duraklama + <mark> ile altyazı zamanlaması)
     Motor A: Runway gen4_image (sabit karakter referansları) -> image_to_video
  -> ses tasarımı (synth atmosfer, whoosh, glitch, impact, ducking, -14 LUFS)
  -> render 1080x1920 30fps H.264 (teknoloji: Türkçe altyazı gömülü; komedi: altyazısız)
  -> otomatik QC (çözünürlük, 30-60 sn, ses, loudness, siyah kare, altyazı)
  -> teslim paketi (delivery.md: 13 madde)
  -> onay kapısı -> GitHub Release'e yükleme (kalıcı herkese açık URL)
  -> Metricool: her platforma AYRI gönderi ve AYRI açıklama
  -> durum senkronu (yayın bağlantıları) -> günlük rapor
```

## Güvenlik kuralları (kodda zorunlu)

- Otomatik yayın iki anahtar birden açıkken çalışır: kullanıcı onayıyla verilen
  `enable-auto` bayrağı **ve** `STUDIO_AUTO_PUBLISH=true`. Aksi hâlde sadece tek tek
  onaylanan videolar gönderilir.
- `posts(video_id, platform)` benzersiz: aynı video bir platforma iki kez gönderilemez.
- Hiçbir video silinmez; tüm final dosyalar `studio-media` sürümünde arşivlenir.
- Runway harcaması `RUNWAY_DAILY_CREDIT_CAP` ile sınırlıdır (varsayılan 0 = harcama yok).
- Sosyal medya şifresi kullanılmaz; Metricool resmi API token'ı ile çalışır.

## Gerekli gizli anahtarlar (GitHub > Settings > Secrets and variables > Actions)

| Ad | Tür | Açıklama |
|---|---|---|
| `GOOGLE_TTS_API_KEY` | secret | Google Cloud projesinde Text-to-Speech API açık, API anahtarı bu API ile sınırlı |
| `GOOGLE_TTS_CREDENTIALS_JSON` | secret | (Alternatif) servis hesabı JSON'unun tamamı; bellekte token'a çevrilir, diske yazılmaz |
| `STUDIO_TTS_ENABLED` | variable | `true` olana kadar Google'a hiçbir ses sentezi isteği gitmez (varsayılan kapalı) |
| `STUDIO_PAID_GENERATION` | variable | `true` olana kadar Runway'e hiçbir üretim isteği gitmez (varsayılan kapalı) |
| `GEMINI_API_KEY` | secret | Senaryo modeli: Google AI Studio ücretsiz anahtarı (faturalandırma bağlı OLMAYAN proje). Resmî OpenAI uyumlu uç otomatik kullanılır |
| `STUDIO_LLM_MODEL` | variable | (İsteğe bağlı) Gemini model adı, varsayılan `gemini-3.8-flash` |
| `STUDIO_PLATFORMS` | variable | Varsayılan `instagram,youtube,tiktok`; Facebook bağlanınca `,facebook` eklenir |
| `STUDIO_LLM_BASE_URL` / `STUDIO_LLM_API_KEY` | secret | (Alternatif) başka bir OpenAI uyumlu senaryo ucu |
| `METRICOOL_USER_TOKEN`, `METRICOOL_USER_ID`, `METRICOOL_BLOG_ID` | secret | Metricool Advanced/Custom plan, Hesap ayarları > API |
| `RUNWAY_API_KEY` | secret | Runway geliştirici portalı API anahtarı (komedi motoru) |
| `RUNWAY_DAILY_CREDIT_CAP` | variable | Günlük kredi sınırı, örn. `450` |
| `RUNWAY_MODEL` | variable | `gen4_turbo` (5 kredi/sn, sessiz) veya `veo3.1_fast` (15 kredi/sn, sesli diyalog) |
| `STUDIO_AUTO_PUBLISH` | variable | `true` yalnızca kullanıcı otomatik moda onay verdikten sonra |

## Komutlar

`python -m studio help` — tüm komutlar. Yerel deneme (ücretsiz, robotik ses):

```
STUDIO_TTS_PROVIDER=espeak python -m studio add examples/tech_npu.json
STUDIO_TTS_PROVIDER=espeak python -m studio produce <video_id>
STUDIO_DRY_RUN=1 python -m studio publish <video_id>   # Metricool'a hiçbir şey gönderilmez
```

Testler: `python -m unittest discover -s tests`
