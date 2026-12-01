(() => {
  "use strict";

  const HISTORY_STORAGE_KEY = "featchbox_recent_downloads";
  const MAX_HISTORY_ITEMS = 15;

  // Global Header Elements (present on all pages via base.html)
  const megaTriggerWrap = document.getElementById("mega-trigger-wrap");
  const toolsMegaBtn = document.getElementById("tools-mega-btn");
  const megaMenuPanel = document.getElementById("mega-menu-panel");
  const megaBackdrop = document.getElementById("mega-backdrop");
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const mobileDrawer = document.getElementById("mobile-drawer");
  const headerStatusBtn = document.getElementById("header-status-btn");
  const headerHistoryCount = document.getElementById("header-history-count");

  function loadHistory() {
    try {
      const raw = localStorage.getItem(HISTORY_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      return [];
    }
  }

  function updateHeaderHistoryBadge() {
    if (headerHistoryCount) {
      headerHistoryCount.textContent = String(loadHistory().length);
    }
  }

  // Full-Width Hover Mega Menu (with 180ms hover-intent grace timer)
  if (toolsMegaBtn && megaMenuPanel && megaBackdrop) {
    let closeTimer = null;

    const openMegaMenu = () => {
      if (closeTimer) {
        clearTimeout(closeTimer);
        closeTimer = null;
      }
      megaMenuPanel.classList.remove("hidden");
      megaBackdrop.classList.remove("hidden");
      toolsMegaBtn.setAttribute("aria-expanded", "true");
    };

    const closeMegaMenu = () => {
      megaMenuPanel.classList.add("hidden");
      megaBackdrop.classList.add("hidden");
      toolsMegaBtn.setAttribute("aria-expanded", "false");
    };

    const scheduleClose = () => {
      if (closeTimer) clearTimeout(closeTimer);
      closeTimer = setTimeout(closeMegaMenu, 180);
    };

    if (megaTriggerWrap) {
      megaTriggerWrap.addEventListener("mouseenter", () => {
        if (window.innerWidth >= 900) openMegaMenu();
      });
      megaTriggerWrap.addEventListener("mouseleave", () => {
        if (window.innerWidth >= 900) scheduleClose();
      });
    }

    megaMenuPanel.addEventListener("mouseenter", () => {
      if (closeTimer) {
        clearTimeout(closeTimer);
        closeTimer = null;
      }
    });
    megaMenuPanel.addEventListener("mouseleave", () => {
      if (window.innerWidth >= 900) scheduleClose();
    });

    toolsMegaBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpen = toolsMegaBtn.getAttribute("aria-expanded") === "true";
      if (isOpen) closeMegaMenu();
      else openMegaMenu();
    });

    megaBackdrop.addEventListener("click", closeMegaMenu);

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeMegaMenu();
        if (mobileDrawer && !mobileDrawer.classList.contains("hidden")) {
          mobileDrawer.classList.add("hidden");
          if (mobileMenuBtn) mobileMenuBtn.setAttribute("aria-expanded", "false");
        }
      }
    });
  }

  // Mobile Hamburger Drawer
  if (mobileMenuBtn && mobileDrawer) {
    mobileMenuBtn.addEventListener("click", () => {
      const isHidden = mobileDrawer.classList.toggle("hidden");
      mobileMenuBtn.setAttribute("aria-expanded", isHidden ? "false" : "true");
    });

    mobileDrawer.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        mobileDrawer.classList.add("hidden");
        mobileMenuBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  updateHeaderHistoryBadge();

  function syncInputActions(input) {
    if (!input) return;
    const group = input.closest(".input-group");
    if (!group) return;
    const paste = group.querySelector(".paste-btn");
    const clear = group.querySelector(".clear-pill-btn");
    const hasValue = input.value.trim().length > 0;
    if (paste) paste.hidden = hasValue;
    if (clear) clear.hidden = !hasValue;
  }

  // Bind Paste <-> Clear swap for all non-main-downloader tool input bars
  document.querySelectorAll(".input-group").forEach((group) => {
    if (group.id === "url-input-group") return;
    const input = group.querySelector(".url-input");
    const paste = group.querySelector(".paste-btn");
    const clear = group.querySelector(".clear-pill-btn");
    if (!input) return;

    syncInputActions(input);
    input.addEventListener("input", () => syncInputActions(input));
    input.addEventListener("paste", () => {
      setTimeout(() => syncInputActions(input), 10);
    });

    if (paste) {
      paste.addEventListener("click", async () => {
        try {
          const text = await navigator.clipboard.readText();
          if (text) {
            input.value = text.trim();
            syncInputActions(input);
          }
        } catch (_err) {}
        input.focus();
      });
    }

    if (clear) {
      clear.addEventListener("click", () => {
        input.value = "";
        syncInputActions(input);
        input.focus();
      });
    }
  });

  // Exit early on sub-pages that do not host the main downloader form
  const downloaderRoot = document.getElementById("downloader-root");
  const fetchForm = document.getElementById("fetch-form");
  if (!downloaderRoot || !fetchForm) {
    if (headerStatusBtn) {
      headerStatusBtn.addEventListener("click", () => {
        window.location.href = "/#history-section";
      });
    }
    return;
  }

  // Main Downloader DOM Elements
  const urlInput = document.getElementById("youtube-url");
  const pasteBtn = document.getElementById("paste-btn");
  const fetchBtn = document.getElementById("fetch-btn");
  const detectedBadge = document.getElementById("detected-badge");
  const detectedBadgeText = document.getElementById("detected-badge-text");
  const platformItems = document.querySelectorAll(".platform-item");
  const platformHint = document.getElementById("platform-hint");

  const stateError = document.getElementById("state-error");
  const errorMessage = document.getElementById("error-message");
  const errorDismissBtn = document.getElementById("error-dismiss-btn");
  const stateFetching = document.getElementById("state-fetching");

  const previewSection = document.getElementById("preview-section");
  const previewThumbnail = document.getElementById("preview-thumbnail");
  const thumbPlayOverlay = document.getElementById("thumb-play-overlay");
  const previewDurationBadge = document.getElementById("preview-duration-badge");
  const previewPlatformBadge = document.getElementById("preview-platform-badge");
  const previewTitle = document.getElementById("preview-title");
  const previewUploader = document.getElementById("preview-uploader");
  const previewViews = document.getElementById("preview-views");
  const previewDate = document.getElementById("preview-date");
  const previewTags = document.getElementById("preview-tags");
  const copyTitleBtn = document.getElementById("copy-title-btn");
  const downloadThumbBtn = document.getElementById("download-thumb-btn");

  const videoAudioControls = document.getElementById("video-audio-controls");
  const imageDownloadControls = document.getElementById("image-download-controls");
  const downloadImageBtn = document.getElementById("download-image-btn");

  const groupAudio = document.getElementById("group-audio");
  const groupMp4 = document.getElementById("group-mp4");
  const switchAudio = document.getElementById("switch-audio");
  const switchMp4 = document.getElementById("switch-mp4");
  const audioOptionsArea = document.getElementById("audio-options-area");
  const audioFmtPills = document.querySelectorAll(".audio-fmt-pill");
  const audioBitratePills = document.getElementById("audio-bitrate-pills");
  const mp4PillsContainer = document.getElementById("mp4-pills");

  const chaptersBox = document.getElementById("chapters-box");
  const chaptersList = document.getElementById("chapters-list");

  const trimToggleBtn = document.getElementById("trim-toggle-btn");
  const trimPanel = document.getElementById("trim-panel");
  const trimStartInput = document.getElementById("trim-start");
  const trimEndInput = document.getElementById("trim-end");

  const progressSection = document.getElementById("progress-section");
  const progressStatusText = document.getElementById("progress-status-text");
  const progressPercentText = document.getElementById("progress-percent-text");
  const progressBar = document.getElementById("progress-bar");

  const startConvertBtn = document.getElementById("start-convert-btn");
  const downloadFileBtn = document.getElementById("download-file-btn");
  const secondaryConvertBtn = document.getElementById("secondary-convert-btn");

  const descriptionBox = document.getElementById("description-box");
  const toggleDescBtn = document.getElementById("toggle-desc-btn");
  const descriptionText = document.getElementById("description-text");
  const copyDescBtn = document.getElementById("copy-desc-btn");

  const historySection = document.getElementById("history-section");
  const historyFeed = document.getElementById("history-feed");
  const historyEmptyFilter = document.getElementById("history-empty-filter");
  const clearHistoryBtn = document.getElementById("clear-history-btn");
  const filterPills = document.querySelectorAll(".filter-pill");

  // State
  const initialDefaultFormat = downloaderRoot.dataset.defaultFormat || "mp3";
  let currentVideoInfo = null;
  let activeFormat = initialDefaultFormat === "mp4" ? "mp4" : initialDefaultFormat;
  let activeAudioFormat = ["mp3", "m4a", "wav"].includes(initialDefaultFormat)
    ? initialDefaultFormat
    : "mp3";
  let selectedAudioQuality = "192";
  let selectedMp4Quality = "720";
  let activeEventSource = null;
  let activeHistoryFilter = "all";
  let pendingLoadConfig = null;

  function detectPlatformClientSide(rawUrl) {
    const text = (rawUrl || "").trim();
    if (!text) return null;
    const lower = text.toLowerCase();
    if (/youtube\.com\/shorts\//.test(lower)) return { platform: "shorts", label: "YouTube Shorts Detected" };
    if (/(youtube\.com|youtu\.be|music\.youtube\.com)/.test(lower)) return { platform: "youtube", label: "YouTube Detected" };
    if (/(instagram\.com|instagr\.am)\/(reel|reels)\//.test(lower)) return { platform: "instagram", label: "Instagram Reel Detected" };
    if (/(instagram\.com|instagr\.am)/.test(lower)) return { platform: "instagram", label: "Instagram Detected" };
    if (/(facebook\.com|fb\.watch|fb\.com)/.test(lower)) return { platform: "facebook", label: "Facebook Detected" };
    if (/(pinterest\.|pin\.it)/.test(lower)) return { platform: "pinterest", label: "Pinterest Pin Detected" };
    if (/tiktok\.com/.test(lower)) return { platform: "tiktok", label: "TikTok Detected" };
    if (/(x\.com|twitter\.com|t\.co)/.test(lower)) return { platform: "twitter", label: "X (Twitter) Detected" };
    if (/(reddit\.com|redd\.it|v\.redd\.it)/.test(lower)) return { platform: "reddit", label: "Reddit Detected" };
    if (/soundcloud\.com/.test(lower)) return { platform: "soundcloud", label: "SoundCloud Detected" };
    if (/vimeo\.com/.test(lower)) return { platform: "vimeo", label: "Vimeo Detected" };
    if (/^https?:\/\/.+\..+/.test(lower)) return { platform: "generic", label: "Media Link Detected" };
    return null;
  }

  function updatePlatformDetectionUI(rawUrl) {
    const detected = detectPlatformClientSide(rawUrl);
    platformItems.forEach((item) => {
      item.classList.toggle("active", Boolean(detected && item.dataset.platform === detected.platform));
    });
    if (detected) {
      detectedBadgeText.textContent = detected.label;
      detectedBadge.classList.remove("hidden");
    } else {
      detectedBadge.classList.add("hidden");
    }
  }

  function formatViewCount(views) {
    if (views === null || views === undefined) return "Public Media";
    if (views >= 1_000_000_000) return `${(views / 1_000_000_000).toFixed(1)}B views`;
    if (views >= 1_000_000) return `${(views / 1_000_000).toFixed(1)}M views`;
    if (views >= 1_000) return `${(views / 1_000).toFixed(1)}K views`;
    return `${views} views`;
  }

  function formatDateHeader(timestamp) {
    try {
      return new Date(timestamp).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch (_err) {
      return "Recent";
    }
  }

  function showError(message) {
    errorMessage.textContent = message;
    stateError.classList.remove("hidden");
  }

  function hideError() {
    stateError.classList.add("hidden");
  }

  function closeProgressStream() {
    if (activeEventSource) {
      activeEventSource.close();
      activeEventSource = null;
    }
  }

  function resetConversionUI() {
    closeProgressStream();
    progressSection.classList.add("hidden");
    downloadFileBtn.classList.add("hidden");
    startConvertBtn.classList.remove("hidden");
    progressBar.style.width = "0%";
    progressPercentText.textContent = "0%";
    progressStatusText.textContent = "Starting...";
  }

  function setBusy(isBusy) {
    fetchBtn.disabled = isBusy;
    pasteBtn.disabled = isBusy;
    urlInput.disabled = isBusy;
    startConvertBtn.disabled = isBusy;
    secondaryConvertBtn.disabled = isBusy;
    switchAudio.disabled = isBusy;
    switchMp4.disabled = isBusy;
    trimStartInput.disabled = isBusy;
    trimEndInput.disabled = isBusy;
  }

  function updateActionButtonLabels() {
    if (activeFormat === "mp4") {
      startConvertBtn.textContent = `Download MP4 (${selectedMp4Quality}p)`;
      secondaryConvertBtn.textContent = `Convert to ${activeAudioFormat.toUpperCase()}`;
    } else {
      const qSuffix = activeAudioFormat === "wav" ? "Lossless" : `${selectedAudioQuality}kbps`;
      startConvertBtn.textContent = `Download ${activeAudioFormat.toUpperCase()} (${qSuffix})`;
      secondaryConvertBtn.textContent = `Convert to MP4 (${selectedMp4Quality}p)`;
    }
  }

  function setFormatMode(format) {
    const isMp4 = format === "mp4";
    if (!isMp4 && ["mp3", "m4a", "wav"].includes(format)) {
      activeAudioFormat = format;
    }
    activeFormat = isMp4 ? "mp4" : activeAudioFormat;

    switchAudio.checked = !isMp4;
    switchMp4.checked = isMp4;

    groupAudio.classList.toggle("active", !isMp4);
    groupMp4.classList.toggle("active", isMp4);

    audioOptionsArea.classList.toggle("hidden", isMp4);
    mp4PillsContainer.classList.toggle("hidden", !isMp4);

    audioFmtPills.forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.audioFmt === activeAudioFormat);
    });
    audioBitratePills.classList.toggle("hidden", activeAudioFormat === "wav");

    updateActionButtonLabels();
  }

  function renderQualityPills(container, options, selectedValue, onSelect) {
    container.textContent = "";
    options.forEach((opt) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip";
      if (opt.value === selectedValue) {
        btn.classList.add("selected");
      }
      btn.textContent = opt.label;
      btn.addEventListener("click", () => {
        container.querySelectorAll(".chip").forEach((el) => el.classList.remove("selected"));
        btn.classList.add("selected");
        onSelect(opt.value);
        updateActionButtonLabels();
      });
      container.appendChild(btn);
    });
  }

  function renderLinkifiedDescription(container, text) {
    container.textContent = "";
    if (!text) return;
    const urlRegex = /(https?:\/\/[^\s<>"']+)/g;
    let lastIndex = 0;
    let match;
    while ((match = urlRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        container.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const link = document.createElement("a");
      link.href = match[1];
      link.textContent = match[1];
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      container.appendChild(link);
      lastIndex = urlRegex.lastIndex;
    }
    if (lastIndex < text.length) {
      container.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  async function copyToClipboard(text, buttonEl, defaultLabel) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
    } catch (_err) {
      const temp = document.createElement("textarea");
      temp.value = text;
      temp.style.position = "fixed";
      temp.style.opacity = "0";
      document.body.appendChild(temp);
      temp.select();
      document.execCommand("copy");
      document.body.removeChild(temp);
    }
    buttonEl.textContent = "Copied!";
    setTimeout(() => { buttonEl.textContent = defaultLabel; }, 1400);
  }

  function renderChapters(chapters) {
    chaptersList.textContent = "";
    if (!Array.isArray(chapters) || chapters.length === 0) {
      chaptersBox.classList.add("hidden");
      return;
    }

    chapters.forEach((ch) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip";
      chip.textContent = `${ch.start_label} ${ch.title}`;
      chip.addEventListener("click", () => {
        chaptersList.querySelectorAll(".chip").forEach((el) => el.classList.remove("selected"));
        chip.classList.add("selected");
        trimStartInput.value = ch.start_label;
        trimEndInput.value = ch.end_label;
        trimPanel.classList.remove("hidden");
        trimToggleBtn.setAttribute("aria-expanded", "true");
      });
      chaptersList.appendChild(chip);
    });
    chaptersBox.classList.remove("hidden");
  }

  function renderVideoPreview(info) {
    currentVideoInfo = info;
    resetConversionUI();

    if (info.platform_label) {
      detectedBadgeText.textContent = `${info.platform_label} Detected`;
      detectedBadge.classList.remove("hidden");
      previewPlatformBadge.textContent = info.platform_label;
    }
    platformItems.forEach((item) => {
      item.classList.toggle("active", item.dataset.platform === info.platform);
    });

    previewTitle.textContent = info.title;
    previewUploader.textContent = info.uploader;
    previewDurationBadge.textContent = info.duration || "0:00";
    previewViews.textContent = formatViewCount(info.view_count);
    previewDate.textContent = info.upload_date !== "Unknown" ? info.upload_date : info.platform_label;

    if (info.thumbnail) {
      previewThumbnail.src = info.thumbnail;
    } else {
      previewThumbnail.removeAttribute("src");
    }

    previewTags.textContent = "";
    const tags = Array.isArray(info.tags) ? info.tags.slice(0, 4) : [];
    if (tags.length > 0) {
      tags.forEach((tag) => {
        const span = document.createElement("span");
        span.className = "chip";
        span.textContent = `#${tag}`;
        span.addEventListener("click", () => copyToClipboard(tag, span, `#${tag}`));
        previewTags.appendChild(span);
      });
      previewTags.classList.remove("hidden");
    } else {
      previewTags.classList.add("hidden");
    }

    if (info.description) {
      renderLinkifiedDescription(descriptionText, info.description);
      descriptionText.classList.add("collapsed");
      toggleDescBtn.setAttribute("aria-expanded", "false");
      toggleDescBtn.querySelector("span").textContent = "Description (Show Full)";
      descriptionBox.classList.remove("hidden");
    } else {
      descriptionBox.classList.add("hidden");
    }

    if (info.media_type === "image" && info.image_url) {
      thumbPlayOverlay.classList.add("hidden");
      previewDurationBadge.classList.add("hidden");
      downloadThumbBtn.classList.add("hidden");
      videoAudioControls.classList.add("hidden");
      imageDownloadControls.classList.remove("hidden");
      if (info.image_width && info.image_height) {
        previewViews.textContent = `${info.image_width} × ${info.image_height}`;
      }
      downloadImageBtn.href = `/api/download-image?url=${encodeURIComponent(info.image_url)}&title=${encodeURIComponent(info.title)}`;
    } else {
      thumbPlayOverlay.classList.toggle("hidden", info.media_type === "audio");
      previewDurationBadge.classList.remove("hidden");
      imageDownloadControls.classList.add("hidden");
      videoAudioControls.classList.remove("hidden");

      if (info.thumbnail) {
        downloadThumbBtn.href = `/api/download-image?url=${encodeURIComponent(info.thumbnail)}&title=${encodeURIComponent(info.title)}_thumbnail`;
        downloadThumbBtn.classList.remove("hidden");
      } else {
        downloadThumbBtn.classList.add("hidden");
      }

      const audioOpts = info.mp3_options || [];
      const mp4Opts = info.mp4_options || [];
      const hasVideo = mp4Opts.length > 0 && info.media_type !== "audio";

      groupMp4.classList.toggle("hidden", !hasVideo);
      secondaryConvertBtn.classList.toggle("hidden", !hasVideo);

      if (pendingLoadConfig) {
        if (["mp3", "m4a", "wav"].includes(pendingLoadConfig.format)) {
          selectedAudioQuality = pendingLoadConfig.quality || "192";
          setFormatMode(pendingLoadConfig.format);
        } else if (hasVideo && pendingLoadConfig.format === "mp4") {
          selectedMp4Quality = pendingLoadConfig.quality || "720";
          setFormatMode("mp4");
        } else {
          setFormatMode("mp3");
        }
        pendingLoadConfig = null;
      } else {
        selectedAudioQuality = audioOpts.some((o) => o.value === "192") ? "192" : (audioOpts[0]?.value || "192");
        selectedMp4Quality = mp4Opts.some((o) => o.value === "720") ? "720" : (mp4Opts[0]?.value || "720");
        setFormatMode(hasVideo ? activeFormat : activeAudioFormat);
      }

      renderQualityPills(audioBitratePills, audioOpts, selectedAudioQuality, (val) => {
        selectedAudioQuality = val;
      });
      if (hasVideo) {
        renderQualityPills(mp4PillsContainer, mp4Opts, selectedMp4Quality, (val) => {
          selectedMp4Quality = val;
        });
      }
      renderChapters(info.chapters || []);
      updateActionButtonLabels();
    }

    previewSection.classList.remove("hidden");
  }

  async function fetchVideoDetails(rawUrl) {
    hideError();
    resetConversionUI();
    previewSection.classList.add("hidden");
    stateFetching.classList.remove("hidden");
    setBusy(true);

    try {
      const response = await fetch("/api/info", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: rawUrl }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(payload.detail || "Could not fetch media information.");
        return;
      }
      renderVideoPreview(payload);
    } catch (_err) {
      showError("Network error. Please ensure the server is running and try again.");
    } finally {
      stateFetching.classList.add("hidden");
      setBusy(false);
    }
  }

  async function startConversion(formatOverride = null) {
    if (!currentVideoInfo) return;
    if (formatOverride) setFormatMode(formatOverride);

    const chosenFormat = activeFormat;
    const chosenQuality = chosenFormat === "mp4" ? selectedMp4Quality : selectedAudioQuality;
    const startTime = trimStartInput.value.trim() || null;
    const endTime = trimEndInput.value.trim() || null;

    hideError();
    resetConversionUI();
    setBusy(true);
    progressSection.classList.remove("hidden");

    try {
      const response = await fetch("/api/convert", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: currentVideoInfo.url,
          format: chosenFormat,
          quality: chosenQuality,
          start_time: startTime,
          end_time: endTime,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        progressSection.classList.add("hidden");
        showError(payload.detail || "Unable to start conversion.");
        setBusy(false);
        return;
      }
      listenToProgress(payload.task_id, chosenFormat, chosenQuality);
    } catch (_err) {
      progressSection.classList.add("hidden");
      showError("Network error while starting conversion.");
      setBusy(false);
    }
  }

  function listenToProgress(taskId, chosenFormat, chosenQuality) {
    closeProgressStream();
    const source = new EventSource(`/api/progress/${encodeURIComponent(taskId)}`);
    activeEventSource = source;

    source.onmessage = (event) => {
      let data;
      try { data = JSON.parse(event.data); } catch (_err) { return; }

      const pct = Math.max(0, Math.min(100, Math.round(data.progress || 0)));
      progressBar.style.width = `${pct}%`;
      progressPercentText.textContent = `${pct}%`;
      if (data.message) progressStatusText.textContent = `${pct}% - ${data.message}`;

      if (data.status === "ready") {
        closeProgressStream();
        setBusy(false);
        startConvertBtn.classList.add("hidden");
        downloadFileBtn.href = data.download_url;
        downloadFileBtn.classList.remove("hidden");
        progressStatusText.textContent = "Saved to your device's Downloads folder.";

        const autoLink = document.createElement("a");
        autoLink.href = data.download_url;
        autoLink.setAttribute("download", "");
        autoLink.style.display = "none";
        document.body.appendChild(autoLink);
        autoLink.click();
        document.body.removeChild(autoLink);

        saveHistoryItem({
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          url: currentVideoInfo.url,
          short_code: currentVideoInfo.short_code || "WEB",
          title: data.title || currentVideoInfo.title,
          thumbnail: data.thumbnail || currentVideoInfo.thumbnail,
          format: data.format || chosenFormat,
          quality: data.quality || chosenQuality,
          status: "complete",
          timestamp: Date.now(),
        });
      } else if (data.status === "error") {
        closeProgressStream();
        setBusy(false);
        progressSection.classList.add("hidden");
        showError(data.error || "Conversion failed.");

        saveHistoryItem({
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          url: currentVideoInfo.url,
          short_code: currentVideoInfo.short_code || "WEB",
          title: currentVideoInfo.title,
          thumbnail: currentVideoInfo.thumbnail,
          format: chosenFormat,
          quality: chosenQuality,
          status: "failed",
          timestamp: Date.now(),
        });
      }
    };

    source.onerror = () => {
      closeProgressStream();
      setBusy(false);
      progressSection.classList.add("hidden");
      showError("Lost connection to progress stream. Please try again.");
    };
  }

  // Event Listeners: Smart URL Extraction, Auto-Submit on Paste & Clear Button
  const urlInputGroup = document.getElementById("url-input-group");
  const clearUrlBtn = document.getElementById("clear-url-btn");
  const inputInlineError = document.getElementById("input-inline-error");
  let pasteDebounceTimer = null;

  function extractCleanUrl(rawText) {
    const match = (rawText || "").match(/https?:\/\/[^\s<>"'\)\]]+/i);
    if (!match) return null;
    return match[0].replace(/[.,!?;:]+$/, "");
  }

  function syncClearButton() {
    syncInputActions(urlInput);
  }

  function showInlineValidation(msg) {
    if (urlInputGroup) urlInputGroup.classList.add("input-error");
    if (inputInlineError) {
      inputInlineError.textContent = msg;
      inputInlineError.classList.remove("hidden");
    }
    setTimeout(() => {
      if (urlInputGroup) urlInputGroup.classList.remove("input-error");
    }, 2200);
  }

  function clearInlineValidation() {
    if (urlInputGroup) urlInputGroup.classList.remove("input-error");
    if (inputInlineError) inputInlineError.classList.add("hidden");
  }

  function handleSmartPastedText(rawText) {
    const cleanUrl = extractCleanUrl(rawText);
    if (!cleanUrl) {
      showInlineValidation("Please paste a valid public media link.");
      return;
    }
    clearInlineValidation();
    urlInput.value = cleanUrl;
    syncClearButton();
    updatePlatformDetectionUI(cleanUrl);

    if (pasteDebounceTimer) clearTimeout(pasteDebounceTimer);
    pasteDebounceTimer = setTimeout(() => {
      fetchVideoDetails(cleanUrl);
    }, 150);
  }

  urlInput.addEventListener("input", () => {
    clearInlineValidation();
    syncClearButton();
    updatePlatformDetectionUI(urlInput.value);
  });

  urlInput.addEventListener("paste", (event) => {
    const pasted = event.clipboardData ? event.clipboardData.getData("text") : "";
    if (!pasted) return;
    event.preventDefault();
    handleSmartPastedText(pasted);
  });

  if (clearUrlBtn) {
    clearUrlBtn.addEventListener("click", () => {
      urlInput.value = "";
      syncInputActions(urlInput);
      clearInlineValidation();
      hideError();
      updatePlatformDetectionUI("");
      resetConversionUI();
      previewSection.classList.add("hidden");
      currentVideoInfo = null;
      urlInput.focus();
    });
  }

  pasteBtn.addEventListener("click", async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        handleSmartPastedText(text);
      } else {
        showInlineValidation("Clipboard is empty. Please copy a media link first.");
      }
    } catch (_err) {
      urlInput.focus();
      showInlineValidation("Clipboard access denied. Please paste manually into the box.");
    }
  });

  fetchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const rawUrl = urlInput.value.trim();
    const cleanUrl = extractCleanUrl(rawUrl) || rawUrl;
    if (!cleanUrl || !/^https?:\/\/.+\..+/i.test(cleanUrl)) {
      showInlineValidation("Please paste a valid public media link.");
      urlInput.focus();
      return;
    }
    clearInlineValidation();
    urlInput.value = cleanUrl;
    syncClearButton();
    fetchVideoDetails(cleanUrl);
  });

  // Mobile vs. Desktop "How to Download" Tabs
  const howtoTabs = document.querySelectorAll(".howto-tab");
  const howtoPanelMobile = document.getElementById("howto-panel-mobile");
  const howtoPanelDesktop = document.getElementById("howto-panel-desktop");

  howtoTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      const mode = tab.dataset.howto;
      howtoTabs.forEach((t) => {
        const isSelected = t === tab;
        t.classList.toggle("active", isSelected);
        t.setAttribute("aria-selected", isSelected ? "true" : "false");
      });
      if (howtoPanelMobile && howtoPanelDesktop) {
        howtoPanelMobile.classList.toggle("hidden", mode !== "mobile");
        howtoPanelDesktop.classList.toggle("hidden", mode !== "desktop");
      }
    });
  });

  syncClearButton();

  errorDismissBtn.addEventListener("click", hideError);

  downloadImageBtn.addEventListener("click", () => {
    if (!currentVideoInfo) return;
    saveHistoryItem({
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      url: currentVideoInfo.url,
      short_code: currentVideoInfo.short_code || "IMG",
      title: currentVideoInfo.title,
      thumbnail: currentVideoInfo.thumbnail,
      format: "img",
      quality: "HD",
      status: "complete",
      timestamp: Date.now(),
    });
  });

  switchAudio.addEventListener("change", () => setFormatMode(switchAudio.checked ? activeAudioFormat : "mp4"));
  switchMp4.addEventListener("change", () => setFormatMode(switchMp4.checked ? "mp4" : activeAudioFormat));

  audioFmtPills.forEach((pill) => {
    pill.addEventListener("click", () => setFormatMode(pill.dataset.audioFmt));
  });

  startConvertBtn.addEventListener("click", () => startConversion());
  secondaryConvertBtn.addEventListener("click", () => {
    startConversion(activeFormat === "mp4" ? activeAudioFormat : "mp4");
  });

  copyTitleBtn.addEventListener("click", () => {
    if (currentVideoInfo) copyToClipboard(currentVideoInfo.title, copyTitleBtn, "Copy Title");
  });
  copyDescBtn.addEventListener("click", () => {
    if (currentVideoInfo) copyToClipboard(currentVideoInfo.description, copyDescBtn, "Copy Description");
  });
  toggleDescBtn.addEventListener("click", () => {
    const isCollapsed = descriptionText.classList.toggle("collapsed");
    toggleDescBtn.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
    toggleDescBtn.querySelector("span").textContent = isCollapsed ? "Description (Show Full)" : "Description (Hide)";
  });
  trimToggleBtn.addEventListener("click", () => {
    const isHidden = trimPanel.classList.toggle("hidden");
    trimToggleBtn.setAttribute("aria-expanded", isHidden ? "false" : "true");
  });

  // History
  function persistHistory(items) {
    try { localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(items)); } catch (_err) {}
    updateHeaderHistoryBadge();
  }

  function saveHistoryItem(item) {
    const updated = [item, ...loadHistory()].slice(0, MAX_HISTORY_ITEMS);
    persistHistory(updated);
    renderHistory();
  }

  function removeHistoryItem(itemId) {
    persistHistory(loadHistory().filter((item) => item.id !== itemId));
    renderHistory();
  }

  function renderHistory() {
    const allItems = loadHistory();
    updateHeaderHistoryBadge();
    historyFeed.textContent = "";

    if (allItems.length === 0) {
      historySection.classList.add("hidden");
      return;
    }

    historySection.classList.remove("hidden");
    const filtered = allItems.filter((item) =>
      activeHistoryFilter === "all" ? true : (item.status || "complete") === activeHistoryFilter
    );

    if (filtered.length === 0) {
      historyEmptyFilter.classList.remove("hidden");
      return;
    }
    historyEmptyFilter.classList.add("hidden");

    const groups = new Map();
    filtered.forEach((item) => {
      const label = formatDateHeader(item.timestamp);
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(item);
    });

    groups.forEach((items, dateLabel) => {
      const groupEl = document.createElement("div");
      const dateEl = document.createElement("p");
      dateEl.className = "history-date-label";
      dateEl.textContent = dateLabel;
      groupEl.appendChild(dateEl);

      items.forEach((item) => {
        const card = document.createElement("div");
        card.className = "history-item-card";

        const left = document.createElement("div");
        left.className = "history-item-left";
        if (item.thumbnail) {
          const thumb = document.createElement("img");
          thumb.className = "history-thumb";
          thumb.src = item.thumbnail;
          thumb.alt = "";
          thumb.loading = "lazy";
          left.appendChild(thumb);
        }

        const meta = document.createElement("div");
        meta.className = "history-meta";
        const titleP = document.createElement("p");
        titleP.className = "history-item-title";
        titleP.textContent = item.title || "FeatchBox Media";

        const subP = document.createElement("p");
        subP.className = "history-item-sub";
        const check = document.createElement("span");
        const isFailed = item.status === "failed";
        check.className = isFailed ? "status-check failed" : "status-check";
        check.textContent = isFailed ? "!" : "✓";

        const platformTag = document.createElement("span");
        platformTag.className = "history-platform-tag";
        platformTag.textContent = item.short_code || "YT";

        const fmt = (item.format || "mp3").toUpperCase();
        const qualText = fmt === "IMG" ? "HD Image" : fmt === "MP4" ? `${item.quality || "720"}p MP4` : fmt === "WAV" ? "Lossless WAV" : `${item.quality || "192"}kbps ${fmt}`;
        subP.appendChild(check);
        subP.appendChild(platformTag);
        subP.appendChild(document.createTextNode(`${qualText}${isFailed ? " • Failed" : ""}`));

        meta.appendChild(titleP);
        meta.appendChild(subP);
        left.appendChild(meta);

        const actions = document.createElement("div");
        actions.className = "history-item-actions";

        const reloadBtn = document.createElement("button");
        reloadBtn.type = "button";
        reloadBtn.className = "circle-action-btn";
        reloadBtn.title = "Load Again";
        reloadBtn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v11"/><path d="M7.5 11.5L12 16l4.5-4.5"/><path d="M5 19.5h14"/></svg>`;
        reloadBtn.addEventListener("click", () => {
          urlInput.value = item.url;
          updatePlatformDetectionUI(item.url);
          pendingLoadConfig = { format: item.format, quality: item.quality };
          window.scrollTo({ top: 0, behavior: "smooth" });
          fetchVideoDetails(item.url);
        });

        const menuBtn = document.createElement("button");
        menuBtn.type = "button";
        menuBtn.className = "circle-action-btn";
        menuBtn.title = "More options";
        menuBtn.innerHTML = `<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/></svg>`;

        const menu = document.createElement("div");
        menu.className = "context-menu hidden";

        const optReload = document.createElement("button");
        optReload.type = "button";
        optReload.className = "context-menu-item";
        optReload.textContent = "Load Again";
        optReload.addEventListener("click", () => { menu.classList.add("hidden"); reloadBtn.click(); });

        const optShare = document.createElement("button");
        optShare.type = "button";
        optShare.className = "context-menu-item";
        optShare.textContent = "Copy Video Link";
        optShare.addEventListener("click", () => {
          copyToClipboard(item.url, optShare, "Copy Video Link");
          setTimeout(() => menu.classList.add("hidden"), 600);
        });

        const optDelete = document.createElement("button");
        optDelete.type = "button";
        optDelete.className = "context-menu-item danger";
        optDelete.textContent = "Remove";
        optDelete.addEventListener("click", () => removeHistoryItem(item.id));

        menu.appendChild(optReload);
        menu.appendChild(optShare);
        menu.appendChild(optDelete);

        menuBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          document.querySelectorAll(".context-menu").forEach((m) => {
            if (m !== menu) m.classList.add("hidden");
          });
          menu.classList.toggle("hidden");
        });

        actions.appendChild(reloadBtn);
        actions.appendChild(menuBtn);
        card.appendChild(left);
        card.appendChild(actions);
        card.appendChild(menu);
        groupEl.appendChild(card);
      });
      historyFeed.appendChild(groupEl);
    });
  }

  document.addEventListener("click", () => {
    document.querySelectorAll(".context-menu").forEach((m) => m.classList.add("hidden"));
  });

  filterPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      activeHistoryFilter = pill.dataset.filter;
      filterPills.forEach((p) => {
        const isActive = p === pill;
        p.classList.toggle("active", isActive);
        p.setAttribute("aria-selected", isActive ? "true" : "false");
      });
      renderHistory();
    });
  });

  clearHistoryBtn.addEventListener("click", () => {
    try { localStorage.removeItem(HISTORY_STORAGE_KEY); } catch (_err) {}
    renderHistory();
  });

  if (headerStatusBtn) {
    headerStatusBtn.addEventListener("click", () => {
      if (!historySection.classList.contains("hidden")) {
        historySection.scrollIntoView({ behavior: "smooth" });
      } else {
        urlInput.focus();
      }
    });
  }

  renderHistory();

  // Android PWA Share Target (?url=... or ?text=...) auto-fill & fetch
  const params = new URLSearchParams(window.location.search);
  const sharedRaw = params.get("url") || params.get("text") || "";
  const urlMatch = sharedRaw.match(/https?:\/\/[^\s]+/i);
  if (urlMatch) {
    urlInput.value = urlMatch[0];
    syncInputActions(urlInput);
    updatePlatformDetectionUI(urlInput.value);
    fetchVideoDetails(urlInput.value);
  }
})();
