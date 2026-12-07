/* Khulasa AI upload dashboard — frontend logic. No frameworks. */
(function () {
  "use strict";

  var dateInput = document.getElementById("date");
  var loadBtn = document.getElementById("loadBtn");
  var uploadAllBtn = document.getElementById("uploadAllBtn");
  var allStatus = document.getElementById("allStatus");
  var cardsEl = document.getElementById("cards");
  var bannerEl = document.getElementById("configBanner");
  var dayInfoEl = document.getElementById("dayInfo");
  var rawSectionEl = document.getElementById("rawSection");

  var currentDay = null;
  var pollTimers = {};

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtSize(bytes) {
    if (bytes == null) return "";
    if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + " MB";
    return Math.round(bytes / 1024) + " KB";
  }

  function fmtDuration(sec) {
    if (sec == null) return "";
    var m = Math.floor(sec / 60), s = Math.round(sec % 60);
    return m + ":" + String(s).padStart(2, "0");
  }

  var YT_LABEL = {
    not_uploaded: "مش مرفوع", scheduled: "متجدول", published: "منشور",
    unknown: "الحالة غير معروفة"
  };
  var UPLOAD_LABEL = {
    done: "اترفع ✅", failed: "فشل", duplicate: "موجود أصلاً", running: "جارٍ الرفع…"
  };

  function statusBadge(v) {
    var yt = v.youtube || { status: "unknown" };
    if (v.upload && v.upload.url) {
      return '<span class="badge done">' + esc(UPLOAD_LABEL.done) + "</span>";
    }
    return '<span class="badge ' + esc(yt.status) + '">' + esc(YT_LABEL[yt.status] || yt.status) + "</span>";
  }

  function renderDay(day) {
    currentDay = day;

    // Config banner
    var missing = [];
    if (day.drive_status !== "ok") missing.push("الدرايف (DRIVE_TOKEN_JSON)");
    if (day.youtube_status !== "ok") missing.push("يوتيوب (YT_TOKEN_JSON)");
    if (missing.length) {
      bannerEl.className = "banner warn";
      bannerEl.textContent = "تنبيه: " + missing.join(" + ") + " مش متظبطين — الصفحة هتعرض البيانات المتاحة بس، والرفع مش هيشتغل لحد ما يتظبطوا."
        + (day.drive_error ? " (" + day.drive_error + ")" : "")
        + (day.youtube_error ? " (" + day.youtube_error + ")" : "");
    } else {
      bannerEl.className = "banner ok";
      bannerEl.textContent = "كل حاجة متوصلة ✅ — الدرايف واليوتيوب جاهزين.";
    }

    var info = [];
    info.push("التاريخ: " + day.date);
    if (day.folder) info.push("فولدر اليوم: " + day.folder.name);
    else if (day.drive_status === "ok") info.push("⚠ مفيش فولدر لليوم ده في الدرايف.");
    if (day.doc_day_found) info.push("بيانات النشر: من ملف النشر (" + (day.doc_source || "") + ")");
    else info.push("⚠ ملف النشر مفيهوش قسم لليوم ده — عدّل البيانات يدوياً قبل الرفع.");
    dayInfoEl.textContent = info.join(" · ");
    rawSectionEl.textContent = day.raw_section || "لا يوجد نص.";

    cardsEl.innerHTML = "";
    day.videos.forEach(function (v) {
      var card = document.createElement("div");
      card.className = "card";
      card.id = "card-" + v.slot;

      var fileLine = v.file
        ? "<b>" + esc(v.file.name) + "</b> · " + fmtSize(v.file.size)
          + (v.file.duration_sec != null ? " · " + fmtDuration(v.file.duration_sec) : "")
          + (v.file.width ? " · " + v.file.width + "×" + v.file.height : "")
        : "⚠ مفيش ملف فيديو في فولدر اليوم للخانة دي.";
      var altLine = (v.alternatives && v.alternatives.length > 1)
        ? "<div class=\"file-line\">نسخ تانية في الفولدر: " + esc(v.alternatives.slice(1).join("، ")) + "</div>"
        : "";
      var thumbLine = v.thumbnail
        ? "<div class=\"file-line\">الصورة المصغّرة: <b>" + esc(v.thumbnail.name) + "</b></div>"
        : (v.slot === "main" ? "<div class=\"file-line\">⚠ مفيش صورة مصغّرة في الفولدر.</div>" : "");
      var ytLine = v.youtube && v.youtube.url
        ? "<div class=\"file-line\">يوتيوب: <a href=\"" + esc(v.youtube.url) + "\" target=\"_blank\" rel=\"noopener\">" + esc(v.youtube.url) + "</a>"
          + (v.youtube.publish_at ? " · " + esc(v.youtube.publish_at) : "") + "</div>"
        : "";

      card.innerHTML =
        '<div class="card-head"><h2>' + esc(v.label) + '</h2>'
        + '<span class="time-chip">' + esc(v.publish_time) + '</span>'
        + statusBadge(v) + "</div>"
        + '<div class="file-line">' + fileLine + "</div>" + altLine + thumbLine + ytLine
        + '<div class="field"><label>العنوان</label>'
        + '<input type="text" data-field="title" value="' + esc(v.title || "") + '"></div>'
        + '<details class="meta"><summary>الوصف والتاجات</summary>'
        + '<div class="field"><label>الوصف</label>'
        + '<textarea data-field="description">' + esc(v.description || "") + "</textarea></div>"
        + '<div class="field"><label>التاجات (مفصولة بفاصلة)</label>'
        + '<input type="text" data-field="tags" value="' + esc((v.tags || []).join(", ")) + '"></div>'
        + "</details>"
        + '<div class="card-actions">'
        + '<button class="btn btn-primary" data-upload="' + esc(v.slot) + '">⬆ ارفع وجدول</button>'
        + '<span class="all-status" data-status="' + esc(v.slot) + '"></span>'
        + "</div>"
        + '<div class="progress hidden" data-progress="' + esc(v.slot) + '"><div></div></div>'
        + '<div class="result" data-result="' + esc(v.slot) + '"></div>';

      cardsEl.appendChild(card);
    });

    cardsEl.querySelectorAll("[data-upload]").forEach(function (btn) {
      btn.addEventListener("click", function () { uploadSlot(btn.getAttribute("data-upload")); });
    });
  }

  function collectOverrides(slot) {
    var card = document.getElementById("card-" + slot);
    if (!card) return {};
    function val(field) {
      var el = card.querySelector('[data-field="' + field + '"]');
      return el ? el.value : "";
    }
    return { title: val("title"), description: val("description"), tags: val("tags") };
  }

  function collectAllOverrides() {
    var out = {};
    if (!currentDay) return out;
    currentDay.videos.forEach(function (v) { out[v.slot] = collectOverrides(v.slot); });
    return out;
  }

  function setResult(slot, html) {
    var el = document.querySelector('[data-result="' + slot + '"]');
    if (el) el.innerHTML = html;
  }

  function setProgress(slot, pct, show) {
    var wrap = document.querySelector('[data-progress="' + slot + '"]');
    if (!wrap) return;
    wrap.classList.toggle("hidden", !show);
    var bar = wrap.querySelector("div");
    if (bar) bar.style.width = Math.max(0, Math.min(100, pct || 0)) + "%";
  }

  function pollJob(jobId, slots, onDone) {
    if (pollTimers[jobId]) clearInterval(pollTimers[jobId]);
    pollTimers[jobId] = setInterval(function () {
      fetch("/api/job/" + jobId)
        .then(function (r) { return r.json(); })
        .then(function (job) {
          (slots || Object.keys(job.results || {})).forEach(function (slot) {
            var res = (job.results || {})[slot];
            if (!res) return;
            if (res.state === "running") setProgress(slot, res.progress || 5, true);
            else if (res.state === "done") {
              setProgress(slot, 100, true);
              setResult(slot, '✅ اترفع واتجدول: <a href="' + esc(res.url) + '" target="_blank" rel="noopener">' + esc(res.url) + "</a>");
            } else if (res.state === "duplicate") {
              setProgress(slot, 100, true);
              setResult(slot, '⚠ الفيديو ده موجود أصلاً على يوتيوب — مرفعناش نسخة تانية: <a href="' + esc(res.url) + '" target="_blank" rel="noopener">' + esc(res.url) + "</a>");
            } else if (res.state === "failed") {
              setProgress(slot, 0, false);
              setResult(slot, '<span class="err">❌ فشل: ' + esc(res.error || "خطأ غير معروف") + "</span>");
            }
          });
          if (job.state === "done" || job.state === "failed") {
            clearInterval(pollTimers[jobId]);
            if (onDone) onDone(job);
          }
        })
        .catch(function () { /* keep polling; next tick retries */ });
    }, 2000);
  }

  function uploadSlot(slot) {
    var btn = document.querySelector('[data-upload="' + slot + '"]');
    if (btn) btn.disabled = true;
    setResult(slot, "");
    setProgress(slot, 5, true);
    fetch("/api/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: dateInput.value, slot: slot, overrides: collectOverrides(slot) })
    })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, body: j }; }); })
      .then(function (res) {
        if (!res.ok) {
          setProgress(slot, 0, false);
          setResult(slot, '<span class="err">❌ ' + esc(res.body.error || "خطأ") + "</span>");
          if (btn) btn.disabled = false;
          return;
        }
        pollJob(res.body.job_id, [slot], function () { if (btn) btn.disabled = false; });
      })
      .catch(function (e) {
        setProgress(slot, 0, false);
        setResult(slot, '<span class="err">❌ ' + esc(e.message) + "</span>");
        if (btn) btn.disabled = false;
      });
  }

  function uploadAll() {
    uploadAllBtn.disabled = true;
    allStatus.textContent = "جارٍ رفع الكل…";
    fetch("/api/upload-all", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: dateInput.value, overrides: collectAllOverrides() })
    })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, body: j }; }); })
      .then(function (res) {
        if (!res.ok) {
          allStatus.textContent = "❌ " + (res.body.error || "خطأ");
          uploadAllBtn.disabled = false;
          return;
        }
        var slots = currentDay ? currentDay.videos.map(function (v) { return v.slot; }) : [];
        pollJob(res.body.job_id, slots, function (job) {
          uploadAllBtn.disabled = false;
          allStatus.textContent = job.state === "done" ? "✅ خلص الكل." : "⚠ خلص بس فيه أخطاء — شوف كل كارت.";
        });
      })
      .catch(function (e) {
        allStatus.textContent = "❌ " + e.message;
        uploadAllBtn.disabled = false;
      });
  }

  function loadDay() {
    var date = dateInput.value;
    if (!date) return;
    cardsEl.innerHTML = "<p>جارٍ التحميل…</p>";
    fetch("/api/day?date=" + encodeURIComponent(date))
      .then(function (r) { return r.json(); })
      .then(function (day) {
        if (day.error) {
          cardsEl.innerHTML = '<p class="err">' + esc(day.error) + "</p>";
          return;
        }
        renderDay(day);
      })
      .catch(function (e) {
        cardsEl.innerHTML = '<p class="err">❌ ' + esc(e.message) + "</p>";
      });
  }

  loadBtn.addEventListener("click", loadDay);
  dateInput.addEventListener("change", loadDay);
  uploadAllBtn.addEventListener("click", uploadAll);

  // PWA: register the service worker (shell caching only, never API).
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    });
  }

  loadDay();
})();
