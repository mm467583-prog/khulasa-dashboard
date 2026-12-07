# لوحة الرفع — الخلاصة AI وبامبو وآدم (Upload Dashboard)

**English below.**

لوحة تحكم بضغطة زر لرفع وجدولة فيديوهات **3 قنوات** على يوتيوب، من مكان واحد:

| القناة | الشورتس | الحلقة الرئيسية |
|---|---|---|
| **الخلاصة AI** (`@AlKholasaAI`) | 2:00 / 4:00 / 6:00 مساءً | 8:00 مساءً |
| **مغامرات بامبو** (`@bambo_adventures`) | 5:30 مساءً | 9:30 مساءً |
| **حدوتة مع آدم** (`@HadoutaWithAdam`) | 4:30 مساءً | 8:30 مساءً |

كل المواعيد بتوقيت القاهرة. كل قناة ليها توكن يوتيوب **خاص بيها** (التوكن مربوط
بقناة واحدة بس عن طريق اختيار القناة في خطوة التفويض — توكن قناة تانية
ميرفعش عليها).

## المميزات

- **مبدّل قنوات** في أعلى الصفحة (الخلاصة AI / بامبو / حدوتة مع آدم)، وكل قناة
  بكروتها ومواعيدها.
- **زرار واحد لكل فيديو** («ارفع وجدول») + زرار **«ارفع الكل»** لليوم كله.
- **حماية من التكرار (إلزامية):** قبل أي رفع، الداشبورد بيدوّر على يوتيوب
  عن فيديو بنفس العنوان بالظبط (ببحث `forMine` — البحث العادي مبيشوفش
  الفيديوهات الخاصة/المتجدولة). لو لقاه متجدول أو منشور، **بيرفض الرفع
  ويرجع اللينك الموجود** بدل ما يعمل نسخة تانية. الحماية شغالة **لكل قناة
  على حدة** (كل قناة بتوكنها).
- **الخلاصة AI:** البيانات من ملف النشر الموحّد «سكريبت وبيانات النشر»،
  والملفات من فولدر اليوم في الدرايف؛ لو الفولدر فيه أكتر من نسخة،
  الداشبورد بيختار **أحدث نسخة مرفوعة**.
- **بامبو وآدم:** مفيش فولدرات أيام — الدرايف متقسّم **مجلدات حلقات
  مرقّمة** (`63 - ...`). الداشبورد بيعرض قائمة الحلقات، وبتختار رقم
  الحلقة والشورت من القائمة (الافتراضي: أحدث مجلد). البيانات من ملف
  `youtube_metadata` جوه مجلد الحلقة (الداشبورد بيفهم التلات صيغ
  الموجودة في الدرايف: صيغة بامبو الجديدة، صيغة بامبو القديمة، وصيغة آدم).
  لو مجلد الحلقة مفيهوش ملف بيانات، بتملا العنوان والوصف والتاجات يدوياً
  في الواجهة قبل الرفع.
- **الترجمة (بامبو وآدم):** ملفات `subtitles_ar.srt` و `subtitles_en.srt`
  اللي في مجلد الحلقة بتترفع كترجمة للفيديو بعد الرفع (best-effort — لو
  فشلت، الرفع نفسه مبيفشلش).
- **تعديل قبل الرفع:** العنوان والوصف والتاجات قابلة للتعديل من الواجهة
  قبل ما تدوس رفع.
- **تقدّم حي:** الرفع بيشتغل في الخلفية، والواجهة بتتابع الحالة ولينك
  الفيديو أول ما يخلص.
- **PWA:** تتثبت على الموبايل كتطبيق (شوف «التثبيت على الموبايل» تحت).
- الصفحة بتشتغل حتى لو التوكنات لسه مش متظبطة — الأجزاء اللي محتاجة
  توكن بتوضح ده بدل ما التطبيق يقع.

## التشغيل محلياً

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# للتجربة من غير Drive: استخدم نسخة نصية من ملف النشر
export KHULASA_DOC_FILE=/path/to/doc-export.txt
python app.py   # http://localhost:5000
```

## متغيرات البيئة (Environment Variables)

| المتغير | لازم؟ | منين؟ |
|---|---|---|
| `YT_TOKEN_JSON` | أيوه (رفع الخلاصة) | **المحتوى الكامل** لملف `yt_token.json` بتاع قناة الخلاصة AI. |
| `YT_TOKEN_BAMBO_JSON` | أيوه (رفع بامبو) | **المحتوى الكامل** لتوكن قناة بامبو (يتعمل بتفويض منفصل — شوف تحت). |
| `YT_TOKEN_ADAM_JSON` | أيوه (رفع آدم) | **المحتوى الكامل** لتوكن قناة آدم (يتعمل بتفويض منفصل — شوف تحت). |
| `YT_CLIENT_SECRET_JSON` | لو التوكن ناقصه client_id/secret | **المحتوى الكامل** لملف `client_secret.json` من Drive حساب القناة. |
| `DRIVE_TOKEN_JSON` | أيوه (لقراءة الدرايف) | توكن OAuth بصلاحية `drive.readonly` — توكن واحد مشترك لكل القنوات. شوف «إزاي تجيب توكن الدرايف» تحت. |
| `KHULASA_CHANNEL_ID` | لا (ليه قيمة افتراضية) | `UCfB-OZv307n6Gtm6mHPulZQ` |
| `KHULASA_DRIVE_FOLDER_ID` | لا | مجلد «قناة الخلاصة AI» |
| `KHULASA_DOC_ID` | لا | ملف «سكريبت وبيانات النشر» |
| `KHULASA_DOC_FILE` | لا (للتطوير بس) | مسار نسخة نصية محلية من ملف النشر بدل الدرايف |
| `PORT` | لا | Railway بيظبطه لوحده |

**مهم:** الصق المحتوى الكامل للملف JSON زي ما هو في قيمة المتغير
(سطر واحد). **متحطش أي توكن في الكود أو في GitHub أبداً.**

### إزاي تعمل توكن قناة (YT_TOKEN_BAMBO_JSON / YT_TOKEN_ADAM_JSON)

نفس فكرة تفويض Colab بتاع الخلاصة، بس لازم تختار **القناة الصح في خطوة
التفويض** — التوكن مربوط بقناة واحدة بس:

1. في Colab (حساب `mm467583`) شغّل نوت بوك التفويض بنفس
   `client_secret.json` وبصلاحيتي `youtube.upload` + `youtube.readonly`.
2. لما جوجل يعرض اختيار الحساب وبعدين **اختيار القناة (delegation)**،
   اختار **مغامرات بامبو** (لتوكن بامبو) أو **حدوتة مع آدم** (لتوكن آدم) —
   مش الخلاصة AI.
3. احفظ التوكن الناتج في Drive باسم مختلف (مثلاً `yt_token_bambo.json`)،
   وخد محتواه الكامل وحطه في متغير Railway المناسب (`YT_TOKEN_BAMBO_JSON`
   أو `YT_TOKEN_ADAM_JSON`).

⚠️ **درس 7 ديسمبر:** توكن اتفوّض على قناة بامبو رفع فيديوهات الخلاصة
على بامبو بالغلط، واضطرينا نعيد الرفع ونمسح النسخ الغلط. اتأكد دايماً
من القناة في YouTube Studio بعد أول رفع بتوكن جديد، والداشبورد نفسه
بيعرض حالة كل فيديو (متجدول/منشور/مش مرفوع) على القناة الصح قبل الرفع.

### إزاي تجيب توكن الدرايف (DRIVE_TOKEN_JSON)

نفس فكرة تفويض Colab، بس بصلاحية قراءة الدرايف. في Colab (حساب القناة
`mm467583`) شغّل:

```python
!pip install -q google-auth-oauthlib
from google_auth_oauthlib.flow import InstalledAppFlow
flow = InstalledAppFlow.from_client_secrets_file(
    "/content/drive/MyDrive/client_secret.json",
    ["https://www.googleapis.com/auth/drive.readonly"])
flow.redirect_uri = "http://localhost:8080/"
url, _ = flow.authorization_url(access_type="offline", prompt="consent")
print(url)
# افتح اللينك، وافق، انسخ اللينك اللي رجع من شريط العنوان والصقه هنا:
raw = input("الصق اللينك: ").strip()
code = raw.split("code=")[1].split("&")[0]
flow.fetch_token(code=code)
print(flow.credentials.to_json())  # ← ده اللي يتحط في DRIVE_TOKEN_JSON
```

## النشر على Railway (من GitHub)

1. اعمل repo جديد على GitHub وحط فيه كل ملفات المشروع ده.
2. في Railway: New Project → Deploy from GitHub repo → اختار الـ repo.
3. Railway هيكتشف الـ `Dockerfile` لوحده ويبني التطبيق.
   (بديل: `railway.json` فيه `startCommand` بـ gunicorn.)
4. في Variables حط `YT_TOKEN_JSON` و `DRIVE_TOKEN_JSON`
   (و `YT_TOKEN_BAMBO_JSON` و `YT_TOKEN_ADAM_JSON` لما توكناتهم تجهز،
   و `YT_CLIENT_SECRET_JSON` لو محتاجه).
5. افتح الدومين اللي Railway يدهولك — الداشبورد شغال.
6. حدّث التوكنات من نفس مكان Variables لما تتغير.

ملحوظة: التطبيق بيشتغل بـ worker واحد + threads، لأن حالة مهام الرفع
محفوظة في ذاكرة العملية. متزوّدش عدد الـ workers.

## التثبيت على الموبايل (PWA)

التطبيق PWA — يتثبت على الشاشة الرئيسية ويفتح زي تطبيق عادي:

**أندرويد (Chrome):**
1. افتح رابط الداشبورد في Chrome.
2. من قائمة النقاط (⋮) اختار **«Add to Home screen»** أو **«Install app»**.
3. هيظهر أيقونة «لوحة الرفع» على الشاشة الرئيسية — دوس عليها تفتح
   الداشبورد في وضع standalone من غير شريط المتصفح.

**آيفون (Safari):** زر المشاركة ← «Add to Home Screen».

ملحوظة: الـ service worker بيخزّن واجهة التطبيق بس (الصفحة والستايل
والأيقونات) عشان يفتح بسرعة. **ردود الـ API مش بتتخزن أبداً** — بيانات
اليوم وحالة الرفع دايماً طازجة من السيرفر.

## قواعد مهمة

- **ممنوع التكرار:** فيديو بنفس العنوان ومتجدول/منشور في نفس اليوم =
  مفيش رفع جديد، واللينك القديم هو اللي يرجع. (الحماية لكل قناة على حدة.)
- **أحدث نسخة:** في فولدر اليوم (الخلاصة) أو مجلد الحلقة (بامبو/آدم)،
  أحدث ملف مرفوع لكل خانة هو اللي بيترفع.
- **الخصوصية:** الرفع دايماً Private + `publishAt` (جدولة)، و
  `selfDeclaredMadeForKids = False`، وتصنيف 28 للخلاصة (علوم وتكنولوجيا)
  و 24 لبامبو وآدم (ترفيه — الدليل التشغيلي مش بيحدد رقم تصنيف، فده
  اختيار موثّق من الداشبورد).
- **عناوين بامبو وآدم من غير هاشتاجات أبداً** (قاعدة الدليل التشغيلي) —
  الداشبورد بياخد العنوان من ملف بيانات النشر زي ما هو، فاتأكد منه هناك.
- **قوائم التشغيل و Related Video والترجمة الإنجليزية للعناوين:**
  خطوات يدوية في YouTube Studio بعد الرفع (الدليل التشغيلي) — الداشبورد
  مش بيعملها (ما عدا رفع ملفات الترجمة العربية والإنجليزية نفسها).
- **فيسبوك مش مشمول:** الداشبورد ده ليوتيوب بس. الريلز والستوريز
  على فيسبوك لسه بالطريقة الحالية من المتصفح.

## بنية المشروع

```
app.py                  Flask app: routes + upload jobs (multi-channel)
khulasa/
  config.py             CHANNELS: per-channel id, slots, category, token env
  metadata.py           parser لملف النشر (الخلاصة) + youtube_metadata (بامبو/آدم)
  episodes.py           مجلدات حلقات بامبو/آدم: اختيار الحلقة وتحميل ملفاتها
  drive_client.py       قراءة Drive: فولدر اليوم، مجلدات الحلقات، تنزيل
  youtube_client.py     YouTube API: بحث (forMine)، حماية تكرار، رفع، مصغّرة، ترجمة
templates/index.html    الواجهة (عربي RTL + مبدّل قنوات + PWA meta)
static/                 style.css, app.js, manifest.json, sw.js, icons
tests/test_metadata.py  unit tests: parser ملف النشر (الخلاصة)
tests/test_channels.py  unit tests: parser بامبو/آدم، القنوات، الحماية من التكرار
Dockerfile / railway.json / Procfile / requirements.txt
```

---

# Upload Dashboard — Khulasa AI, Bambo & Adam (English)

One-click dashboard to upload and schedule YouTube videos for **three
channels** from one panel:

| Channel | Shorts | Main episode |
|---|---|---|
| **Khulasa AI** (`@AlKholasaAI`) | 14:00 / 16:00 / 18:00 | 20:00 |
| **Bambo Adventures** (`@bambo_adventures`) | 17:30 | 21:30 |
| **Hadouta with Adam** (`@HadoutaWithAdam`) | 16:30 | 20:30 |

All times Cairo time. Each channel has its **own** YouTube token (a token
is bound to one channel via Google's delegation chooser).

## Highlights

- **Channel switcher** at the top (Khulasa AI / Bambo / Adam), each channel
  with its own cards and times.
- One button per video ("ارفع وجدول") + **"ارفع الكل"** for the whole day.
- **Duplicate guard (hard requirement):** before uploading, the dashboard
  searches YouTube for an exact-title match using `forMine` (a plain
  search does not see private/scheduled videos). If the video is already
  scheduled/published, it **refuses and returns the existing link**
  instead of uploading a second copy. The guard is **per-channel**
  (each channel uses its own token).
- **Khulasa AI:** metadata from the consolidated publishing doc, files
  from the day folder in Drive; newest uploaded version wins.
- **Bambo / Adam:** no day folders — Drive is organized in **numbered
  episode folders** (`63 - ...`). The dashboard lists the episodes; pick
  the episode and short numbers from the dropdowns (default: newest
  folder). Metadata comes from the `youtube_metadata` doc inside the
  episode folder (the parser understands all three formats found in
  Drive: Bambo new, Bambo old, Adam). If a folder has no metadata doc,
  fill in title/description/tags manually in the UI before uploading.
- **Captions (Bambo/Adam):** `subtitles_ar.srt` and `subtitles_en.srt`
  from the episode folder are uploaded as caption tracks after the video
  (best-effort — a caption failure never fails the upload).
- **Edit before upload:** title/description/tags are editable in the UI.
- **Live progress:** uploads run in background threads; the UI polls the
  job and shows the resulting youtu.be link.
- **PWA:** installable on the phone's home screen (see below).
- The page renders even when tokens are missing; token-gated parts show
  a clear "not configured" state instead of crashing.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export KHULASA_DOC_FILE=/path/to/doc-export.txt   # dev: local doc export
python app.py   # http://localhost:5000
```

## Environment variables

| Variable | Required? | Source |
|---|---|---|
| `YT_TOKEN_JSON` | yes (Khulasa uploads) | Full contents of the Khulasa AI channel's `yt_token.json`. |
| `YT_TOKEN_BAMBO_JSON` | yes (Bambo uploads) | Full contents of the Bambo channel's token (separate authorization — see below). |
| `YT_TOKEN_ADAM_JSON` | yes (Adam uploads) | Full contents of the Adam channel's token (separate authorization — see below). |
| `YT_CLIENT_SECRET_JSON` | if a token lacks client id/secret | Full contents of `client_secret.json` from the channel account's Drive. |
| `DRIVE_TOKEN_JSON` | yes (Drive reads) | OAuth token with `drive.readonly` scope — one shared token for all channels. |
| `KHULASA_CHANNEL_ID` / `KHULASA_DRIVE_FOLDER_ID` / `KHULASA_DOC_ID` | no (have defaults) | Channel / Drive folder / publishing doc IDs. |
| `KHULASA_DOC_FILE` | no (dev only) | Local plain-text export of the publishing doc instead of Drive. |
| `PORT` | no | Set by Railway. |

Never put any token in code or in GitHub — paste full JSON contents
into Railway Variables only.

### How to authorize a channel token (Bambo / Adam)

Same Colab authorization flow as Khulasa, but you must pick **the right
channel in the delegation step** — a token is bound to one channel only:

1. In Colab (account `mm467583`), run the authorization notebook with the
   same `client_secret.json` and scopes `youtube.upload` + `youtube.readonly`.
2. When Google shows the account chooser and then the **channel
   (delegation) chooser**, pick **مغامرات بامبو** (for the Bambo token) or
   **حدوتة مع آدم** (for the Adam token) — not الخلاصة AI.
3. Save the resulting token in Drive under a distinct name (e.g.
   `yt_token_bambo.json`) and paste its full contents into the matching
   Railway variable (`YT_TOKEN_BAMBO_JSON` / `YT_TOKEN_ADAM_JSON`).

⚠️ **Dec 7 lesson:** a token authorized for Bambo uploaded Khulasa
videos to Bambo by mistake; the batch had to be re-uploaded and the
wrong copies deleted. Always verify the channel in YouTube Studio after
the first upload with a new token — the dashboard itself shows each
video's status (scheduled/published/not uploaded) on the right channel
before uploading.

## Deploy on Railway (from GitHub)

1. Push this project to a GitHub repo.
2. Railway → New Project → Deploy from GitHub repo.
3. Railway detects the `Dockerfile` and builds. (`railway.json` also sets
   the gunicorn start command.)
4. Set Variables: `YT_TOKEN_JSON`, `DRIVE_TOKEN_JSON`
   (plus `YT_TOKEN_BAMBO_JSON` and `YT_TOKEN_ADAM_JSON` once their tokens
   are ready, and `YT_CLIENT_SECRET_JSON` if needed).
5. Open the Railway domain — the dashboard is live.

Note: single worker + threads (`gunicorn -w 1 --threads 8`), because
upload-job state lives in process memory. Do not raise the worker count.

## Install on the phone (PWA)

**Android (Chrome):** open the dashboard URL → ⋮ menu → **"Add to Home
screen"** (or "Install app"). The "لوحة الرفع" icon appears on the home
screen and opens the dashboard standalone, without the browser chrome.

**iPhone (Safari):** Share → "Add to Home Screen".

The service worker caches only the app shell (page, CSS, JS, icons) for
fast opens. **API responses are never cached** — day data and upload
status are always fresh from the server.

## Key rules

- **No duplicates:** same title scheduled/published on the same day =
  no new upload; the existing link is returned. (Per channel.)
- **Newest version:** in the day folder (Khulasa) or episode folder
  (Bambo/Adam), the latest uploaded file per slot is the one that gets
  uploaded.
- **Privacy:** uploads are always Private + `publishAt`, `selfDeclaredMadeForKids = False`, category 28 for Khulasa (Science & Technology) and 24 for Bambo/Adam (Entertainment — the SOP states no numeric category, so this is the dashboard's documented choice).
- **Bambo/Adam titles never contain hashtags** (SOP rule) — the dashboard
  takes the title from the metadata doc as-is, so keep it clean there.
- **Playlists, Related Video and English title/description localizations**
  remain manual YouTube Studio steps after upload (SOP) — the dashboard
  does not do them (except uploading the ar/en subtitle files themselves).
- **Facebook is out of scope:** this dashboard is YouTube-only. Facebook
  Reels/Stories keep the current browser flow.

## Project layout

```
app.py                  Flask app: routes + upload jobs (multi-channel)
khulasa/
  config.py             CHANNELS: per-channel id, slots, category, token env
  metadata.py           consolidated-doc parser (Khulasa) + youtube_metadata (Bambo/Adam)
  episodes.py           Bambo/Adam episode folders: pick an episode, load its files
  drive_client.py       Drive reads: day folder, episode folders, downloads
  youtube_client.py     YouTube API: forMine search, duplicate guard, upload, thumbnail, captions
templates/index.html    UI (Arabic RTL + channel switcher + PWA meta)
static/                 style.css, app.js, manifest.json, sw.js, icons
tests/test_metadata.py  unit tests: Khulasa publishing-doc parser
tests/test_channels.py  unit tests: Bambo/Adam parser, channels, duplicate guard
Dockerfile / railway.json / Procfile / requirements.txt
```
