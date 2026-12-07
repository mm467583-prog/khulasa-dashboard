# الخلاصة AI — لوحة الرفع (Upload Dashboard)

**English below.**

لوحة تحكم بضغطة زر لرفع وجدولة فيديوهات قناة **الخلاصة AI** (`@AlKholasaAI`) على يوتيوب:
3 شورتس (2:00 / 4:00 / 6:00 مساءً) + الحلقة الرئيسية (8:00 مساءً)، بتوقيت القاهرة، كل يوم.

الداشبورد بيقرأ ملفات اليوم من مجلد القناة في Google Drive، وياخد العناوين
والوصف والتاجات من ملف النشر الموحّد «سكريبت وبيانات النشر»، وبعدين يرفع
كل فيديو Private ومتجدول على ميعاده، ويحط الصورة المصغّرة للحلقة الرئيسية.

## المميزات

- **زرار واحد لكل فيديو** («ارفع وجدول») + زرار **«ارفع الكل»** لليوم كله.
- **حماية من التكرار (إلزامية):** قبل أي رفع، الداشبورد بيدوّر على يوتيوب
  عن فيديو بنفس العنوان بالظبط. لو لقاه متجدول أو منشور في نفس اليوم،
  **بيرفض الرفع ويرجع اللينك الموجود** بدل ما يعمل نسخة تانية.
  (ده الغلط اللي حصل يوم 5 ديسمبر: نسختين من كل فيديو اتجدولوا في نفس المواعيد.)
- **اختيار النسخة الصح:** لو فولدر اليوم فيه أكتر من نسخة من نفس الفيديو،
  الداشبورد بيختار **أحدث نسخة مرفوعة** (القاعدة المتفق عليها)، وبيعرض
  النسخ التانية في الواجهة.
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
| `YT_TOKEN_JSON` | أيوه (للرفع) | **المحتوى الكامل** لملف `yt_token.json` — اتعمل في أول تفويض من Colab وموجود في Drive حساب القناة. |
| `YT_CLIENT_SECRET_JSON` | لو التوكن ناقصه client_id/secret | **المحتوى الكامل** لملف `client_secret.json` من Drive حساب القناة. |
| `DRIVE_TOKEN_JSON` | أيوه (لقراءة الدرايف) | توكن OAuth بصلاحية `drive.readonly`. شوف «إزاي تجيب توكن الدرايف» تحت. |
| `KHULASA_CHANNEL_ID` | لا (ليه قيمة افتراضية) | `UCfB-OZv307n6Gtm6mHPulZQ` |
| `KHULASA_DRIVE_FOLDER_ID` | لا | مجلد «قناة الخلاصة AI» |
| `KHULASA_DOC_ID` | لا | ملف «سكريبت وبيانات النشر» |
| `KHULASA_DOC_FILE` | لا (للتطوير بس) | مسار نسخة نصية محلية من ملف النشر بدل الدرايف |
| `PORT` | لا | Railway بيظبطه لوحده |

**مهم:** الصق المحتوى الكامل للملف JSON زي ما هو في قيمة المتغير
(سطر واحد). **متحطش أي توكن في الكود أو في GitHub أبداً.**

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
   (و `YT_CLIENT_SECRET_JSON` لو محتاجه).
5. افتح الدومين اللي Railway يدهولك — الداشبورد شغال.
6. حدّث التوكنات من نفس مكان Variables لما تتغير.

ملحوظة: التطبيق بيشتغل بـ worker واحد + threads، لأن حالة مهام الرفع
محفوظة في ذاكرة العملية. متزوّدش عدد الـ workers.

## التثبيت على الموبايل (PWA)

التطبيق PWA — يتثبت على الشاشة الرئيسية ويفتح زي تطبيق عادي:

**أندرويد (Chrome):**
1. افتح رابط الداشبورد في Chrome.
2. من قائمة النقاط (⋮) اختار **«Add to Home screen»** أو **«Install app»**.
3. هيظهر أيقونة «الخلاصة» على الشاشة الرئيسية — دوس عليها تفتح
   الداشبورد في وضع standalone من غير شريط المتصفح.

**آيفون (Safari):** زر المشاركة ← «Add to Home Screen».

ملحوظة: الـ service worker بيخزّن واجهة التطبيق بس (الصفحة والستايل
والأيقونات) عشان يفتح بسرعة. **ردود الـ API مش بتتخزن أبداً** — بيانات
اليوم وحالة الرفع دايماً طازجة من السيرفر.

## قواعد مهمة

- **ممنوع التكرار:** فيديو بنفس العنوان ومتجدول/منشور في نفس اليوم =
  مفيش رفع جديد، واللينك القديم هو اللي يرجع.
- **أحدث نسخة:** في فولدر اليوم، أحدث ملف مرفوع لكل خانة هو اللي بيترفع.
- **الخصوصية:** الرفع دايماً Private + `publishAt` (جدولة)، و
  `selfDeclaredMadeForKids = False`، وتصنيف 28 (علوم وتكنولوجيا).
- **فيسبوك مش مشمول:** الداشبورد ده ليوتيوب بس. الريلز والستوريز
  على فيسبوك لسه بالطريقة الحالية من المتصفح.

## بنية المشروع

```
app.py                  Flask app: routes + upload jobs
khulasa/
  config.py             env vars, slots/times, Cairo publishAt
  metadata.py           parser لملف النشر (عناوين/وصف/تاجات)
  drive_client.py       قراءة Drive: فولدر اليوم، تصدير الملف، تنزيل
  youtube_client.py     YouTube API: بحث، حماية تكرار، رفع، مصغّرة
templates/index.html    الواجهة (عربي RTL + PWA meta)
static/                 style.css, app.js, manifest.json, sw.js, icons
tests/test_metadata.py  unit tests (pytest)
Dockerfile / railway.json / Procfile / requirements.txt
```

---

# Khulasa AI — Upload Dashboard (English)

One-click dashboard to upload and schedule the daily **Khulasa AI**
(`@AlKholasaAI`) YouTube batch: 3 Shorts (14:00 / 16:00 / 18:00) +
main episode (20:00), Cairo time.

It reads the day's files from the channel's Google Drive folder, takes
titles/descriptions/tags from the consolidated publishing doc, uploads
each video as Private + scheduled, and sets the main episode's thumbnail.

## Highlights

- One button per video ("ارفع وجدول") + **"ارفع الكل"** for the whole day.
- **Duplicate guard (hard requirement):** before uploading, the dashboard
  searches YouTube for an exact-title match. If the video is already
  scheduled/published that day, it **refuses and returns the existing
  link** instead of uploading a second copy (the Dec 5 bug: two copies
  of every video got scheduled at the same times).
- **Newest version wins:** if a day folder holds several versions of the
  same video, the most recently uploaded one is picked; the others are
  listed in the UI.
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
| `YT_TOKEN_JSON` | yes (uploads) | Full contents of `yt_token.json` (created by the first Colab authorization; lives in the channel account's Drive). |
| `YT_CLIENT_SECRET_JSON` | if token lacks client id/secret | Full contents of `client_secret.json` from the channel account's Drive. |
| `DRIVE_TOKEN_JSON` | yes (Drive reads) | OAuth token with `drive.readonly` scope — see "How to get a Drive token" in the Arabic section above. |
| `KHULASA_CHANNEL_ID` / `KHULASA_DRIVE_FOLDER_ID` / `KHULASA_DOC_ID` | no (have defaults) | Channel / Drive folder / publishing doc IDs. |
| `KHULASA_DOC_FILE` | no (dev only) | Local plain-text export of the publishing doc instead of Drive. |
| `PORT` | no | Set by Railway. |

Never put any token in code or in GitHub — paste full JSON contents
into Railway Variables only.

## Deploy on Railway (from GitHub)

1. Push this project to a GitHub repo.
2. Railway → New Project → Deploy from GitHub repo.
3. Railway detects the `Dockerfile` and builds. (`railway.json` also sets
   the gunicorn start command.)
4. Set Variables: `YT_TOKEN_JSON`, `DRIVE_TOKEN_JSON`
   (and `YT_CLIENT_SECRET_JSON` if needed).
5. Open the Railway domain — the dashboard is live.

Note: single worker + threads (`gunicorn -w 1 --threads 8`), because
upload-job state lives in process memory. Do not raise the worker count.

## Install on the phone (PWA)

**Android (Chrome):** open the dashboard URL → ⋮ menu → **"Add to Home
screen"** (or "Install app"). The "الخلاصة" icon appears on the home
screen and opens the dashboard standalone, without the browser chrome.

**iPhone (Safari):** Share → "Add to Home Screen".

The service worker caches only the app shell (page, CSS, JS, icons) for
fast opens. **API responses are never cached** — day data and upload
status are always fresh from the server.

## Key rules

- **No duplicates:** same title scheduled/published on the same day =
  no new upload; the existing link is returned.
- **Newest version:** in the day folder, the latest uploaded file per
  slot is the one that gets uploaded.
- **Privacy:** uploads are always Private + `publishAt`, `selfDeclaredMadeForKids = False`, category 28.
- **Facebook is out of scope:** this dashboard is YouTube-only. Facebook
  Reels/Stories keep the current browser flow.
