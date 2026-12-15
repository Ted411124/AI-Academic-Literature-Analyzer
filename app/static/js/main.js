/**
 * AI 學術文獻分析與雙語心智圖生成系統 - 主前端邏輯 (main.js)
 * 負責健康檢查、PDF 上傳與頁碼擷取、基本資料審閱、Ollama 分析進度追蹤、
 * 雙語學術報告呈現、互動式 SVG 心智圖排版與 PDF / PNG 匯出。
 */

const AppState = {
  currentDocumentId: null,
  currentFilename: null,
  totalPages: 0,
  totalCharacters: 0,
  metadataReview: null,
  analysisMode: null,
  topic: "",
  analysisSubmitting: false,
  currentReport: null,
  displayReport: null,
  isDemoReport: false,
};

document.addEventListener("DOMContentLoaded", () => {
  initHealthCheck();
  initUploadInteractions();
  initMetadataReviewActions();
  initModeSelection();
  initAnalysisRequest();
  initTabs();
  initDemoAction();
  initPDFExport();
  initPNGExport();
});

/**
 * 1. 服務與本機 Ollama 健康檢查
 */
async function initHealthCheck() {
  const statusPill = document.getElementById("health-status");
  const statusText = document.getElementById("health-status-text");
  const ollamaPill = document.getElementById("ollama-status");
  const ollamaText = document.getElementById("ollama-status-text");

  try {
    const res = await fetch("/api/health");
    if (res.ok) {
      const data = await res.json();
      if (statusText) {
        statusText.textContent = `後端服務正常 (v${data.version})`;
      }
    } else {
      throw new Error(`HTTP ${res.status}`);
    }
  } catch (_err) {
    if (statusPill && statusText) {
      statusPill.style.backgroundColor = "#fef2f2";
      statusPill.style.color = "#dc2626";
      statusPill.style.borderColor = "#fecaca";
      statusText.textContent = "無法連線至後端服務";
    }
  }

  if (!ollamaPill || !ollamaText) return;
  try {
    const res = await fetch("/api/ollama/status");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    ollamaPill.classList.remove("health-status-neutral");
    if (data.available && data.model_installed) {
      ollamaText.textContent = `本機 AI 就緒 (${data.model})`;
    } else {
      ollamaPill.classList.add("health-status-warn");
      ollamaText.textContent = data.message || `本機 AI 未就緒 (${data.model || "qwen3.5:4b"})`;
    }
  } catch (_err) {
    ollamaPill.classList.remove("health-status-neutral");
    ollamaPill.classList.add("health-status-warn");
    ollamaText.textContent = "無法確認本機 Ollama 狀態";
  }
}

/**
 * 2. 檔案上傳與實體頁碼文字擷取互動
 */
function initUploadInteractions() {
  const dropzone = document.getElementById("upload-dropzone");
  const fileInput = document.getElementById("pdf-file-input");
  const uploadTitle = document.getElementById("upload-file-title");
  const actionRow = document.getElementById("upload-action-row");
  const selectedBadge = document.getElementById("selected-file-badge");
  const btnUpload = document.getElementById("btn-upload-file");
  const loadingIndicator = document.getElementById("upload-loading-indicator");
  const errorAlert = document.getElementById("upload-error-alert");
  const errorMessage = document.getElementById("error-message");
  const successCard = document.getElementById("upload-success-card");

  let selectedFile = null;

  if (!dropzone || !fileInput) return;

  dropzone.addEventListener("click", () => fileInput.click());

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      fileInput.files = e.dataTransfer.files;
      handleFileSelected(fileInput.files[0]);
    }
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files.length > 0) {
      handleFileSelected(fileInput.files[0]);
    }
  });

  function handleFileSelected(file) {
    AppState.currentDocumentId = null;
    AppState.metadataReview = null;
    AppState.currentReport = null;
    AppState.displayReport = null;
    AppState.isDemoReport = false;
    clearAnalysisViews();
    updateAnalysisButton();
    resetAnalysisIndicators();
    hideError();
    if (successCard) successCard.style.display = "none";

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showError("非 PDF 檔案格式", "本系統僅支援學術論文之 .pdf 文件格式，請重新選擇。");
      fileInput.value = "";
      selectedFile = null;
      if (actionRow) actionRow.style.display = "none";
      return;
    }

    selectedFile = file;
    const sizeMb = (file.size / 1024 / 1024).toFixed(2);

    if (uploadTitle) {
      uploadTitle.textContent = `已選取：${file.name} (${sizeMb} MB)`;
    }

    if (actionRow && selectedBadge) {
      selectedBadge.textContent = `📄 待上傳：${file.name} (${sizeMb} MB)`;
      actionRow.style.display = "flex";
    }
  }

  if (btnUpload) {
    btnUpload.addEventListener("click", async () => {
      if (!selectedFile) {
        showError("未選擇檔案", "請先點選上傳區選取 PDF 文件。");
        return;
      }
      await uploadPDF(selectedFile);
    });
  }

  async function uploadPDF(file) {
    hideError();
    if (successCard) successCard.style.display = "none";
    if (loadingIndicator) loadingIndicator.style.display = "flex";
    if (btnUpload) btnUpload.disabled = true;

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || data.detail || `上傳處理失敗 (HTTP ${response.status})`);
      }

      AppState.currentDocumentId = data.document_id;
      AppState.currentFilename = data.original_filename;
      AppState.totalPages = data.total_pages;
      AppState.totalCharacters = data.total_characters;

      renderSuccessResult(data);

      const metaPages = document.getElementById("meta-pages");
      renderMetadataReview(data.metadata_review || null);
      updateAnalysisButton();
      if (metaPages) {
        metaPages.value = `${data.total_pages} 頁 (實體頁碼 1 ~ ${data.total_pages})`;
      }

      const step1Ind = document.getElementById("step-ind-1");
      if (step1Ind) {
        step1Ind.classList.add("active");
        step1Ind.textContent = `✅ 1. 物理頁碼解析 (共 ${data.total_pages} 頁)`;
      }
    } catch (err) {
      showError("PDF 文字擷取失敗", err.message);
    } finally {
      if (loadingIndicator) loadingIndicator.style.display = "none";
      if (btnUpload) btnUpload.disabled = false;
    }
  }

  function showError(title, msg) {
    const errorTitle = document.getElementById("error-title");
    if (errorTitle) errorTitle.textContent = title;
    if (errorMessage) errorMessage.textContent = msg;
    if (errorAlert) errorAlert.style.display = "flex";
  }

  function hideError() {
    if (errorAlert) errorAlert.style.display = "none";
  }

  function renderSuccessResult(data) {
    const resDocId = document.getElementById("res-doc-id");
    const resFilename = document.getElementById("res-filename");
    const resTotalPages = document.getElementById("res-total-pages");
    const resTotalChars = document.getElementById("res-total-chars");
    const resExcerpt = document.getElementById("res-excerpt");

    if (resDocId) resDocId.textContent = `ID: ${data.document_id.slice(0, 8)}...`;
    if (resFilename) resFilename.textContent = data.original_filename;
    if (resTotalPages) resTotalPages.textContent = `${data.total_pages} 頁 (物理頁碼 1 ~ ${data.total_pages})`;
    if (resTotalChars) resTotalChars.textContent = `${data.total_characters.toLocaleString()} 字元`;
    if (resExcerpt) resExcerpt.textContent = data.preview_excerpt || "(第 1 頁無前導文字)";

    if (successCard) successCard.style.display = "block";
  }
}

function initMetadataReviewActions() {
  const confirmButton = document.getElementById("btn-confirm-metadata");
  const skipButton = document.getElementById("btn-skip-metadata");
  if (confirmButton) {
    confirmButton.addEventListener("click", () => submitMetadataReview("confirmed"));
  }
  if (skipButton) {
    skipButton.addEventListener("click", () => submitMetadataReview("skipped"));
  }
}

function metadataFieldValue(field) {
  return field && field.value !== null && field.value !== undefined ? field.value : null;
}

function renderMetadataReview(review) {
  AppState.metadataReview = review;
  const status = document.getElementById("metadata-review-status");
  const fields = [
    ["title", "meta-title", "meta-title-evidence"],
    ["authors", "meta-authors", "meta-authors-evidence"],
    ["publication_year", "meta-year", "meta-year-evidence"],
    ["detected_language", "meta-language", "meta-language-evidence"],
  ];
  for (const [key, inputId, evidenceId] of fields) {
    const field = review && review[key];
    const input = document.getElementById(inputId);
    const evidence = document.getElementById(evidenceId);
    const value = metadataFieldValue(field);
    if (input) {
      input.value = Array.isArray(value) ? value.join("; ") : (value || "");
    }
    if (evidence) {
      const ref = field && field.evidence;
      const sourceLabels = { pdf_detected: "資料來源：PDF 偵測", user_provided: "資料來源：使用者提供" };
      const sourceText = field && field.source ? sourceLabels[field.source] || "" : "資料來源：無法辨識";
      evidence.hidden = !field || (!ref && !field.source);
      evidence.textContent = ref
        ? `${sourceText}；PDF 原文 [p. ${ref.page_number}]：${ref.original_quote}`
        : sourceText;
    }
  }
  const statusLabels = {
    pending_confirmation: "待確認：以下為本機規則產生的候選，請核對原文證據（確認或略過後即可開始 AI 分析）。",
    confirmed: "基本資料已確認，請於步驟三選擇分析模式。",
    skipped: "已略過基本資料確認（系統仍保留辨識結果），請於步驟三選擇分析模式。",
  };
  if (status) {
    status.textContent = review
      ? (statusLabels[review.status] || "基本資料無法辨識；可自行輸入或略過。")
      : "基本資料無法辨識；可自行輸入或略過。";
  }
  const pending = review && review.status === "pending_confirmation";
  for (const id of ["btn-confirm-metadata", "btn-skip-metadata"]) {
    const button = document.getElementById(id);
    if (button) button.disabled = !pending;
  }
  updateAnalysisButton();
}

async function submitMetadataReview(decision) {
  if (!AppState.currentDocumentId) return;
  const status = document.getElementById("metadata-review-status");
  const confirmButton = document.getElementById("btn-confirm-metadata");
  const skipButton = document.getElementById("btn-skip-metadata");
  if (confirmButton) confirmButton.disabled = true;
  if (skipButton) skipButton.disabled = true;

  const payload = { decision };
  if (decision === "confirmed") {
    const authorsText = document.getElementById("meta-authors")?.value || "";
    payload.title = document.getElementById("meta-title")?.value.trim() || null;
    payload.authors = authorsText.split(/[;\n]+/).map((name) => name.trim()).filter(Boolean);
    payload.publication_year = document.getElementById("meta-year")?.value.trim() || null;
    payload.detected_language = document.getElementById("meta-language")?.value || null;
  }

  try {
    const response = await fetch(`/api/documents/${encodeURIComponent(AppState.currentDocumentId)}/metadata`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || data.message || "基本資料審閱狀態保存失敗");
    renderMetadataReview(data);
  } catch (error) {
    if (status) status.textContent = `基本資料未能保存：${error.message}。您仍可繼續後續流程。`;
    if (confirmButton) confirmButton.disabled = false;
    if (skipButton) skipButton.disabled = false;
  }
}

/**
 * 3. 分析模式切換 (模式 A vs 模式 B)
 */
function initModeSelection() {
  const modeA = document.getElementById("mode-a-card");
  const modeB = document.getElementById("mode-b-card");
  const topicContainer = document.getElementById("topic-input-container");

  if (!modeA || !modeB) return;

  modeA.addEventListener("click", () => {
    modeA.classList.add("selected");
    modeB.classList.remove("selected");
    AppState.analysisMode = "general";
    AppState.topic = "";
    if (topicContainer) topicContainer.classList.remove("active");
    updateAnalysisButton();
  });

  modeB.addEventListener("click", () => {
    modeB.classList.add("selected");
    modeA.classList.remove("selected");
    AppState.analysisMode = "topic";
    if (topicContainer) {
      topicContainer.classList.add("active");
      const topicInput = document.getElementById("user-topic-input");
      if (topicInput) topicInput.focus();
    }
    updateAnalysisButton();
  });
}

function updateAnalysisButton() {
  const button = document.getElementById("btn-start-analyze");
  const topicInput = document.getElementById("user-topic-input");
  const status = document.getElementById("analysis-request-status");
  if (!button) return;
  AppState.topic = topicInput ? topicInput.value.trim() : AppState.topic.trim();
  const reviewStatus = AppState.metadataReview && AppState.metadataReview.status;
  const metadataHandled = reviewStatus === "confirmed" || reviewStatus === "skipped";
  const modeValid = AppState.analysisMode === "general"
    || (AppState.analysisMode === "topic" && AppState.topic.length > 0);
  button.disabled = !AppState.currentDocumentId || !metadataHandled || !modeValid || AppState.analysisSubmitting;

  if (status && !AppState.analysisSubmitting && !AppState.currentReport) {
    if (!AppState.currentDocumentId) {
      status.textContent = "請先於步驟一上傳學術 PDF。";
    } else if (!metadataHandled) {
      status.textContent = "請先於步驟二點擊「確認基本資料」或「略過，繼續」。";
    } else if (!AppState.analysisMode) {
      status.textContent = "請於步驟三選擇分析模式（一般分析或主題導向分析）。";
    } else if (AppState.analysisMode === "topic" && !AppState.topic) {
      status.textContent = "請輸入欲比對的研究報告主題。";
    } else {
      status.textContent = "前置準備完成，點擊上方按鈕即可開始本機 AI 分析。";
    }
  }
}

function resetAnalysisIndicators() {
  const step1 = document.getElementById("step-ind-1");
  const step2 = document.getElementById("step-ind-2");
  const step3 = document.getElementById("step-ind-3");
  const step4 = document.getElementById("step-ind-4");
  if (step1) {
    step1.classList.remove("active");
    step1.textContent = "1. 物理頁碼解析";
  }
  if (step2) {
    step2.classList.remove("active");
    step2.textContent = "2. 語系與章節萃取";
  }
  if (step3) {
    step3.classList.remove("active");
    step3.textContent = "3. 封閉式論點校驗";
  }
  if (step4) {
    step4.classList.remove("active");
    step4.textContent = "4. 雙語心智圖合成";
  }
}

function initAnalysisRequest() {
  const button = document.getElementById("btn-start-analyze");
  const topicInput = document.getElementById("user-topic-input");
  if (topicInput) topicInput.addEventListener("input", updateAnalysisButton);
  if (button) button.addEventListener("click", submitAnalysisRequest);
  updateAnalysisButton();
}

function showAnalysisError(title, message) {
  const alertBox = document.getElementById("analysis-error-alert");
  const alertTitle = document.getElementById("analysis-error-title");
  const alertMsg = document.getElementById("analysis-error-message");
  if (alertTitle) alertTitle.textContent = title;
  if (alertMsg) alertMsg.textContent = message;
  if (alertBox) alertBox.style.display = "flex";
}

function hideAnalysisError() {
  const alertBox = document.getElementById("analysis-error-alert");
  if (alertBox) alertBox.style.display = "none";
}

async function submitAnalysisRequest() {
  const button = document.getElementById("btn-start-analyze");
  const status = document.getElementById("analysis-request-status");
  const loadingPanel = document.getElementById("analysis-loading-panel");
  const progressText = document.getElementById("analysis-progress-text");
  const elapsedBadge = document.getElementById("analysis-elapsed-time");
  const progressBar = document.getElementById("analysis-progress-bar");
  const step2 = document.getElementById("step-ind-2");
  const step3 = document.getElementById("step-ind-3");
  const step4 = document.getElementById("step-ind-4");

  updateAnalysisButton();
  if (!button || button.disabled) return;

  hideAnalysisError();
  const payload = {
    document_id: AppState.currentDocumentId,
    analysis_mode: AppState.analysisMode,
    topic: AppState.analysisMode === "topic" ? AppState.topic.trim() : null,
  };

  AppState.analysisSubmitting = true;
  updateAnalysisButton();
  if (status) status.textContent = "";
  if (loadingPanel) loadingPanel.style.display = "block";
  if (progressText) progressText.textContent = "正在啟動本機 Qwen 3.5 4B 分析管線…";
  if (progressBar) progressBar.style.width = "8%";
  if (step2) {
    step2.classList.add("active");
    step2.textContent = "⏳ 2. 語系與章節萃取";
  }
  if (step3) {
    step3.classList.remove("active");
    step3.textContent = "3. 封閉式論點校驗";
  }
  if (step4) {
    step4.classList.remove("active");
    step4.textContent = "4. 雙語心智圖合成";
  }

  const startedAt = Date.now();
  const formatElapsed = (ms) => {
    const totalSec = Math.floor(ms / 1000);
    const min = String(Math.floor(totalSec / 60)).padStart(2, "0");
    const sec = String(totalSec % 60).padStart(2, "0");
    return `已處理 ${min}:${sec}`;
  };
  if (elapsedBadge) elapsedBadge.textContent = "已處理 00:00";

  const timerId = window.setInterval(() => {
    if (elapsedBadge) elapsedBadge.textContent = formatElapsed(Date.now() - startedAt);
  }, 1000);

  const pollId = window.setInterval(async () => {
    if (!AppState.currentDocumentId) return;
    try {
      const pRes = await fetch(`/api/analysis/${encodeURIComponent(AppState.currentDocumentId)}/progress`);
      if (!pRes.ok) return;
      const prog = await pRes.json();
      if (!prog.active) return;

      if (progressText && prog.message) {
        progressText.textContent = prog.message;
      }
      if (progressBar) {
        let pct = 15;
        if (prog.stage === "extracting" && prog.current && prog.total) {
          pct = Math.min(72, Math.round(12 + (prog.current / prog.total) * 60));
        } else if (prog.stage === "supplemental") {
          pct = 76;
        } else if (prog.stage === "outline") {
          pct = 82;
          if (step2) {
            step2.classList.add("active");
            step2.textContent = "✅ 2. 語系與章節萃取";
          }
          if (step3) {
            step3.classList.add("active");
            step3.textContent = "⏳ 3. 封閉式論點校驗";
          }
        } else if (prog.stage === "synthesizing" || prog.stage === "topic") {
          pct = prog.stage === "topic" ? 94 : 88;
          if (step3) {
            step3.classList.add("active");
            step3.textContent = "✅ 3. 封閉式論點校驗";
          }
          if (step4) {
            step4.classList.add("active");
            step4.textContent = "⏳ 4. 雙語心智圖合成";
          }
        }
        progressBar.style.width = `${pct}%`;
      }
    } catch (_err) {
      // Ignore transient polling failures while main request runs.
    }
  }, 1200);

  try {
    const response = await fetch("/api/analysis", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json().catch(() => ({}));

    if (response.status === 501) {
      const msg = data.message || "分析服務尚未啟用；請求已驗證，但尚未開始分析或產生報告。";
      if (status) status.textContent = msg;
      showAnalysisError("分析服務尚未啟用", msg);
      return;
    }

    if (!response.ok) {
      const fallbackMessages = {
        404: "文件不存在或已過期，請重新上傳 PDF。",
        409: data.message || data.detail || "請先完成基本資料確認或略過，再送出分析請求。",
        422: "分析請求參數格式有誤（請確認分析模式與主題欄位），請檢查後重試。",
        500: "本機 AI 分析過程發生錯誤，請確認 Ollama 是否啟動並重試。",
        502: "分析結果未通過原文引句與格式驗證，系統已安全攔截未合格報告，請重試。",
      };
      const serverMsg = data.message || (typeof data.detail === "string" ? data.detail : "");
      const displayMsg = serverMsg || fallbackMessages[response.status] || `分析處理失敗（HTTP ${response.status}），請稍後重試。`;
      const errorTitle = response.status === 422 ? "分析請求資料驗證失敗" : "文獻分析未能完成";
      if (status) status.textContent = displayMsg;
      showAnalysisError(errorTitle, displayMsg);
      return;
    }

    if (!data.report_id) {
      showAnalysisError("報告編號遺失", "分析已完成，但後端沒有回傳報告編號。");
      return;
    }

    if (progressText) progressText.textContent = "分析與原文驗收通過，正在載入報告與雙語心智圖…";
    if (progressBar) progressBar.style.width = "98%";

    const reportResponse = await fetch(
      `/api/reports/${encodeURIComponent(data.report_id)}`
    );
    const reportData = await reportResponse.json().catch(() => ({}));

    if (!reportResponse.ok) {
      showAnalysisError("報告載入失敗", "分析已完成，但讀取報告失敗，請稍後重試。");
      return;
    }

    AppState.currentReport = reportData;
    AppState.displayReport = reportData;
    AppState.isDemoReport = false;
    renderAnalysisReport(reportData);
    renderInteractiveMindMap(reportData);

    if (progressBar) progressBar.style.width = "100%";
    if (step2) {
      step2.classList.add("active");
      step2.textContent = "✅ 2. 語系與章節萃取";
    }
    if (step3) {
      step3.classList.add("active");
      step3.textContent = "✅ 3. 封閉式論點校驗";
    }
    if (step4) {
      step4.classList.add("active");
      step4.textContent = "✅ 4. 雙語心智圖合成";
    }

    if (status) {
      status.textContent = `✅ 分析完成（${formatElapsed(Date.now() - startedAt)}），報告與雙語心智圖已於下方呈現！`;
    }
    document.getElementById("step-5-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (_error) {
    const netMsg = "無法連線至分析服務，請確認本機 FastAPI 與 Ollama 服務是否正常運作。";
    if (status) status.textContent = netMsg;
    showAnalysisError("連線失敗", netMsg);
  } finally {
    window.clearInterval(timerId);
    window.clearInterval(pollId);
    if (loadingPanel) loadingPanel.style.display = "none";
    AppState.analysisSubmitting = false;
    updateAnalysisButton();
  }
}

/**
 * 4. 結果分頁切換 (雙語報告 vs 互動心智圖)
 */
function initTabs() {
  const tabReport = document.getElementById("tab-report-btn");
  const tabMindmap = document.getElementById("tab-mindmap-btn");
  const viewReport = document.getElementById("view-report");
  const viewMindmap = document.getElementById("view-mindmap");

  if (!tabReport || !tabMindmap) return;

  tabReport.addEventListener("click", () => {
    tabReport.classList.add("active");
    tabMindmap.classList.remove("active");
    if (viewReport) viewReport.style.display = "block";
    if (viewMindmap) viewMindmap.style.display = "none";
  });

  tabMindmap.addEventListener("click", () => {
    tabMindmap.classList.add("active");
    tabReport.classList.remove("active");
    if (viewReport) viewReport.style.display = "none";
    if (viewMindmap) viewMindmap.style.display = "block";
    const report = getDisplayedReport();
    if (report) {
      renderInteractiveMindMap(report);
    }
  });
}

/**
 * 5. 示範展示模式按鈕 (Demo Mode)
 */
function initDemoAction() {
  const btnDemo = document.getElementById("btn-load-demo");
  if (!btnDemo) return;

  btnDemo.addEventListener("click", async (e) => {
    e.stopPropagation();
    const status = document.getElementById("demo-load-status");
    if (btnDemo.disabled) return;

    btnDemo.disabled = true;
    if (status) status.textContent = "正在載入離線示範報告…";
    try {
      const response = await fetch("/api/demo/report");
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || "示範報告目前無法載入。");
      }

      AppState.displayReport = data;
      AppState.isDemoReport = true;
      renderAnalysisReport(data, { demo: true });
      renderInteractiveMindMap(data);

      const reportTab = document.getElementById("tab-report-btn");
      const mindmapTab = document.getElementById("tab-mindmap-btn");
      const reportView = document.getElementById("view-report");
      const mindmapView = document.getElementById("view-mindmap");
      reportTab?.classList.add("active");
      mindmapTab?.classList.remove("active");
      if (reportView) reportView.style.display = "block";
      if (mindmapView) mindmapView.style.display = "none";

      if (status) status.textContent = "示範報告已載入；不會變更目前上傳文件或分析模式。";
      document.getElementById("step-5-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      if (status) status.textContent = `示範報告載入失敗：${error.message}`;
    } finally {
      btnDemo.disabled = false;
    }
  });
}

function getDisplayedReport() {
  return AppState.displayReport || AppState.currentReport;
}

function clearAnalysisViews() {
  const report = document.getElementById("view-report");
  const mindmap = document.getElementById("view-mindmap");
  if (report) {
    report.replaceChildren();
    report.classList.remove("has-content");
    const placeholder = document.createElement("div");
    placeholder.className = "placeholder-text";
    placeholder.textContent = "請上傳並分析 PDF，或載入已審核的離線示範報告。";
    report.appendChild(placeholder);
  }
  if (mindmap) {
    mindmap.replaceChildren();
    mindmap.classList.remove("has-content");
    const placeholder = document.createElement("div");
    placeholder.className = "placeholder-text";
    placeholder.textContent = "分析結果或示範心智圖會顯示於此。";
    mindmap.appendChild(placeholder);
  }
}

/**
 * 6. 雙語學術報告渲染
 */
function renderAnalysisReport(report, options = {}) {
  const container = document.getElementById("view-report");
  if (!container || !report) return;

  container.replaceChildren();
  container.classList.add("has-content");

  if (options.demo) {
    const banner = document.createElement("div");
    banner.className = "demo-report-banner";
    const message = document.createElement("strong");
    message.textContent = "【示範展示模式】此為預先分析完成之示範資料，未消耗任何 AI 額度";
    banner.appendChild(message);
    if (AppState.currentReport) {
      const returnButton = document.createElement("button");
      returnButton.type = "button";
      returnButton.className = "btn-demo-return";
      returnButton.textContent = "返回本次分析報告";
      returnButton.addEventListener("click", () => {
        AppState.displayReport = AppState.currentReport;
        AppState.isDemoReport = false;
        renderAnalysisReport(AppState.currentReport);
        renderInteractiveMindMap(AppState.currentReport);
      });
      banner.appendChild(returnButton);
    }
    container.appendChild(banner);
  }

  const make = (tag, text, className) => {
    const element = document.createElement(tag);
    if (text !== undefined && text !== null) {
      element.textContent = String(text);
    }
    if (className) element.className = className;
    return element;
  };

  const section = (title) => {
    const block = make("section", null, "report-section");
    const heading = make("h3", title, "report-section-title");
    block.appendChild(heading);
    container.appendChild(block);
    return block;
  };

  const paragraph = (parent, text, className) => {
    if (text === undefined || text === null || text === "") return;
    const p = make("p", text, className);
    p.style.cssText = "margin:4px 0;line-height:1.72;white-space:pre-wrap;overflow-wrap:anywhere;";
    parent.appendChild(p);
  };

  const bilingual = (parent, original, traditional) => {
    if (original && traditional && original !== traditional) {
      const grid = make("div", null, "bilingual-grid");

      const originalBlock = make("div", null, "report-original-box");
      originalBlock.appendChild(make("span", "Original Language / 原文整理", "lang-box-tag"));
      paragraph(originalBlock, original);
      grid.appendChild(originalBlock);

      const translatedBlock = make("div", null, "report-traditional-box");
      translatedBlock.appendChild(make("span", "繁體中文整理 (Traditional Chinese)", "lang-box-tag"));
      paragraph(translatedBlock, traditional);
      grid.appendChild(translatedBlock);

      parent.appendChild(grid);
      return;
    }

    if (traditional || original) {
      const singleBlock = make("div", null, "report-traditional-box");
      paragraph(singleBlock, traditional || original);
      parent.appendChild(singleBlock);
    }
  };

  const evidence = (parent, items) => {
    if (!Array.isArray(items) || items.length === 0) return;
    const wrapper = make("div", null, "report-evidence-box");
    wrapper.appendChild(make("strong", "PDF 原文依據 / Verbatim Evidence"));

    items.forEach((item) => {
      const quote = make("blockquote", null, "report-evidence-quote");
      paragraph(quote, item.original_quote);
      quote.appendChild(make("span", `PDF 實體第 ${item.page_number} 頁`, "evidence-page-badge"));
      wrapper.appendChild(quote);
    });

    parent.appendChild(wrapper);
  };

  const statement = (parent, item) => {
    if (!item) return;

    const statusLabels = {
      supported: "✅ Supported by PDF / 有原文依據",
      not_mentioned: "ℹ️ Not mentioned / 原文未提及",
      unrecognizable: "⚠️ Unrecognizable / 無法辨識",
      pending_confirmation: "⏳ Pending confirmation / 待確認",
      user_provided: "📝 User provided / 使用者提供",
    };

    const card = make("article", null, "report-statement");
    card.appendChild(make("span", statusLabels[item.status] || item.status, "report-status-pill"));
    bilingual(card, item.summary_original, item.summary_tw);
    evidence(card, item.evidence);
    parent.appendChild(card);
  };

  const metadata = report.metadata || {};
  const titleVal = metadata.title?.value || "【無法辨識論文標題】";
  const authorsVal = Array.isArray(metadata.authors?.value) && metadata.authors.value.length
    ? metadata.authors.value.join(", ")
    : "無法辨識";
  const yearVal = metadata.publication_year?.value || "無法辨識";
  const langMap = {
    en: "英文 (English)",
    ja: "日文 (Japanese)",
    "zh-CN": "簡體中文（已轉繁中）",
    "zh-TW": "繁體中文",
  };
  const langCode = metadata.detected_language?.value;
  const langLabel = langMap[langCode] || langCode || "無法辨識";

  const hero = make("header", null, "report-hero");
  hero.appendChild(make("div", "AI 學術文獻分析與雙語心智圖生成系統 — 正式分析報告", "report-hero-kicker"));
  hero.appendChild(make("h2", titleVal, "report-hero-title"));
  const chips = make("div", null, "report-meta-chips");
  chips.appendChild(make("span", `作者：${authorsVal}`, "report-meta-chip"));
  chips.appendChild(make("span", `年份：${yearVal}`, "report-meta-chip"));
  chips.appendChild(make("span", `原文語言：${langLabel}`, "report-meta-chip"));
  chips.appendChild(make("span", `實體總頁數：${report.total_pages} 頁`, "report-meta-chip"));
  chips.appendChild(
    make("span", `分析模式：${report.mode === "topic" ? "主題導向分析" : "一般文獻分析"}`, "report-meta-chip")
  );
  if (report.topic) {
    chips.appendChild(make("span", `研究主題：${report.topic}`, "report-meta-chip"));
  }
  hero.appendChild(chips);
  container.appendChild(hero);

  // 1. 基本資料明細
  const metaSection = section("一、論文基本資料與來源依據 (Paper Metadata)");
  const metaGrid = make("div", null, "report-meta-grid");
  const sourceTextMap = {
    pdf_recognition: "PDF 原文自動辨識",
    user_provided: "使用者手動確認/修正",
    unrecognizable: "無法辨識",
    not_mentioned: "原文未提及",
    pending_confirmation: "待確認",
  };
  const metadataRows = [
    ["Title / 論文標題", metadata.title],
    ["Authors / 作者群", metadata.authors],
    ["Publication Year / 出版年份", metadata.publication_year],
    ["Language / 原文語言", metadata.detected_language],
  ];
  metadataRows.forEach(([label, field]) => {
    const card = make("div", null, "report-meta-card");
    card.appendChild(make("div", label, "report-meta-label"));
    if (field) {
      const value = Array.isArray(field.value) ? field.value.join(", ") : field.value;
      card.appendChild(make("div", value || "無法辨識", "report-meta-value"));
      card.appendChild(make("div", `來源：${sourceTextMap[field.source] || field.source || "未知"}`, "report-meta-source"));
      if (field.evidence) evidence(card, [field.evidence]);
    }
    metaGrid.appendChild(card);
  });
  metaSection.appendChild(metaGrid);

  // 2. 文章大綱
  const outlineSection = section("二、文章大綱與章節頁碼 (Article Outline)");
  if (Array.isArray(report.outline)) {
    report.outline.forEach((item, idx) => {
      const card = make("article", null, "outline-card");
      const content = make("div");
      content.style.flex = "1";
      const displayTitle = item.title_tw
        ? `${idx + 1}. ${item.title_tw}（${item.title}）`
        : `${idx + 1}. ${item.title}`;
      const heading = make("h4", displayTitle);
      heading.style.cssText = "margin:0 0 6px;color:#1e3a8a;font-size:.98rem;";
      content.appendChild(heading);
      if (item.summary) {
        const summaryLabel = make("div", "章節內容摘要", "outline-summary-label");
        content.appendChild(summaryLabel);
        statement(content, item.summary);
      }
      if (Array.isArray(item.subtopics) && item.subtopics.length) {
        content.appendChild(make("div", "章節次級項目", "outline-subtopics-label"));
        const subtopics = make("div", null, "outline-subtopics");
        item.subtopics.forEach((subtopic) => statement(subtopics, subtopic));
        content.appendChild(subtopics);
      }
      evidence(content, item.evidence);
      card.appendChild(content);
      const pageRange = item.start_page === item.end_page
        ? `PDF p. ${item.start_page}`
        : `PDF pp. ${item.start_page}–${item.end_page}`;
      card.appendChild(make("span", pageRange, "outline-page-pill"));
      outlineSection.appendChild(card);
    });
  }

  // 3. 六大核心構面
  const analysisSection = section("三、學術架構核心分析 (Core Academic Analysis)");
  const analysisItems = [
    ["1. 研究背景 (Research Background)", report.research_background],
    ["2. 研究目的 (Research Objectives)", report.research_objectives],
    ["3. 研究方法 (Methodology)", report.methodology],
    ["4. 研究發現 (Research Findings)", report.research_findings],
    ["5. 核心論點 (Core Arguments)", report.core_arguments],
    ["6. 研究結論 (Conclusion)", report.conclusion],
  ];
  analysisItems.forEach(([label, item]) => {
    analysisSection.appendChild(make("h4", label, "report-subsection-title"));
    statement(analysisSection, item);
  });

  // 4. 重要研究重點
  const findingsSection = section("四、重要研究重點與原文引註 (Key Findings)");
  if (Array.isArray(report.key_points)) {
    report.key_points.forEach((item, index) => {
      const card = make("article", null, "report-statement");
      const titleText = item.topic_tw && item.topic_tw !== item.topic
        ? `${index + 1}. ${item.topic_tw}`
        : `${index + 1}. ${item.topic}`;
      const heading = make("h4", titleText);
      heading.style.cssText = "margin:0 0 6px;color:#1e3a8a;font-size:.98rem;";
      card.appendChild(heading);
      if (item.topic_tw && item.topic_tw !== item.topic) {
        const sub = make("p", `原文標題：${item.topic}`);
        sub.style.cssText = "font-size:.82rem;color:#64748b;margin:0 0 8px;";
        card.appendChild(sub);
      }
      statement(card, item.statement);
      findingsSection.appendChild(card);
    });
  }

  // 5. 研究限制
  const limitationsSection = section("五、研究限制 (Research Limitations)");
  const limitations = report.research_limitations || {};
  if (limitations.status === "not_mentioned") {
    const note = make("div", null, "report-statement");
    note.appendChild(make("span", "ℹ️ 原文未明確載明研究限制", "report-status-pill"));
    paragraph(note, limitations.summary_tw || "【原文未提及】");
    limitationsSection.appendChild(note);
  } else if (Array.isArray(limitations.items)) {
    limitations.items.forEach((item) => statement(limitationsSection, item.statement));
  }

  // 6. 主題相關性
  if (report.topic_relevance) {
    const relevanceSection = section("六、研究主題相關性評估 (Topic Relevance)");
    const levelLabels = {
      highly_relevant: "高度相關 (Highly Relevant)",
      partially_relevant: "部分相關 (Partially Relevant)",
      low_relevance: "低度相關 (Low Relevance)",
    };
    const levelBadge = make(
      "div",
      `相關性評定：${levelLabels[report.topic_relevance.level] || report.topic_relevance.level}`,
      "report-meta-chip"
    );
    levelBadge.style.marginBottom = "12px";
    relevanceSection.appendChild(levelBadge);

    [
      ["判斷理由 (Reasons)", report.topic_relevance.reasons],
      ["相關章節 (Related Sections)", report.topic_relevance.related_sections],
      ["建議優先研讀段落 (Recommended Reading)", report.topic_relevance.recommended_reading],
    ].forEach(([label, items]) => {
      relevanceSection.appendChild(make("h4", label, "report-subsection-title"));
      if (Array.isArray(items)) items.forEach((item) => statement(relevanceSection, item));
    });
  }

  // 7. 報告內嵌雙語心智圖總覽（支援直接列入 PDF 報告列印）
  if (report.mind_map && report.mind_map.root) {
    const mmSection = section(
      report.topic_relevance ? "七、雙語文獻心智圖總覽 (Mind Map Overview)" : "六、雙語文獻心智圖總覽 (Mind Map Overview)"
    );
    mmSection.classList.add("mindmap-report-section");
    const mmWrap = make("div", null, "mindmap-print-container");
    const staticSvg = buildMindMapSvgElement(report.mind_map.root, {
      interactive: false,
      collapsed: new Set(),
    });
    mmWrap.appendChild(staticSvg.svg);
    mmSection.appendChild(mmWrap);
  }

  const footerText = options.demo
    ? "離線示範報告 | 已由使用者預先審核的靜態資料載入"
    : `Document ID: ${report.document_id} | 由本機 Ollama (${report.mode}) 生成並通過原文頁碼驗證`;
  const footer = make("p", footerText);
  footer.style.cssText = "margin:20px 0 4px;color:#64748b;font-size:.78rem;";
  container.appendChild(footer);
}

/**
 * 7. 心智圖文字量測與向量 SVG 建構（支援自動換行、動態欄寬與無重疊排版）
 */
const _measureCanvas = document.createElement("canvas");
const _measureCtx = _measureCanvas.getContext("2d");

function measureSvgTextWidth(text, fontSize, fontWeight = 500) {
  if (!_measureCtx) return String(text).length * fontSize * 0.72;
  _measureCtx.font = `${fontWeight} ${fontSize}px "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", "Segoe UI", Arial, sans-serif`;
  return _measureCtx.measureText(String(text)).width;
}

function wrapMindMapText(text, maxPixelWidth, fontSize, fontWeight = 500) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return [];

  const lines = [];
  let current = "";
  let idx = 0;

  while (idx < clean.length) {
    const ch = clean[idx];
    const isAsciiWordStart = /[A-Za-z0-9]/.test(ch);

    if (isAsciiWordStart) {
      let end = idx;
      while (end < clean.length && /[A-Za-z0-9\-_'’/]/.test(clean[end])) {
        end++;
      }
      const token = clean.slice(idx, end);
      const candidate = current ? `${current}${token}` : token;
      if (!current || measureSvgTextWidth(candidate, fontSize, fontWeight) <= maxPixelWidth) {
        current = candidate;
        idx = end;
        continue;
      }
      if (current.trim()) {
        lines.push(current.trim());
        current = "";
      }
      // If a single long token exceeds maxPixelWidth, break it cleanly.
      if (measureSvgTextWidth(token, fontSize, fontWeight) > maxPixelWidth) {
        for (const tChar of token) {
          if (current && measureSvgTextWidth(current + tChar, fontSize, fontWeight) > maxPixelWidth) {
            lines.push(current);
            current = tChar;
          } else {
            current += tChar;
          }
        }
        idx = end;
      } else {
        current = token;
        idx = end;
      }
      continue;
    }

    const candidate = current + ch;
    if (current && measureSvgTextWidth(candidate, fontSize, fontWeight) > maxPixelWidth) {
      lines.push(current.trim());
      current = ch === " " ? "" : ch;
    } else {
      current = candidate;
    }
    idx++;
  }

  if (current.trim()) {
    lines.push(current.trim());
  }
  return lines;
}

function buildMindMapSvgElement(root, options = {}) {
  const interactive = Boolean(options.interactive);
  const collapsed = options.collapsed instanceof Set ? options.collapsed : new Set();
  const onToggleNode = typeof options.onToggleNode === "function" ? options.onToggleNode : null;

  const svgNS = "http://www.w3.org/2000/svg";
  const fontFamily = '"Microsoft JhengHei", "PingFang TC", "Noto Sans TC", "Segoe UI", Arial, sans-serif';

  const makeSvg = (tag, attrs = {}) => {
    const element = document.createElementNS(svgNS, tag);
    Object.entries(attrs).forEach(([key, value]) => {
      element.setAttribute(key, String(value));
    });
    return element;
  };

  const categoryColors = {
    paper_title: { accent: "#1e3a8a", bg: "#1e3a8a", border: "#1e3a8a", titleColor: "#ffffff", origColor: "#dbeafe", pageColor: "#fde68a" },
    research_background: { accent: "#2563eb", bg: "#ffffff", border: "#bfdbfe", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    research_objectives: { accent: "#059669", bg: "#ffffff", border: "#a7f3d0", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    methodology: { accent: "#7c3aed", bg: "#ffffff", border: "#ddd6fe", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    core_arguments: { accent: "#d97706", bg: "#ffffff", border: "#fde68a", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    research_findings: { accent: "#0891b2", bg: "#ffffff", border: "#a5f3fc", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    conclusion: { accent: "#be123c", bg: "#ffffff", border: "#fecdd3", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
    topic_relevance: { accent: "#0f766e", bg: "#ffffff", border: "#99f6e4", titleColor: "#0f172a", origColor: "#475569", pageColor: "#b45309" },
  };

  const visibleChildren = (node) =>
    collapsed.has(node) ? [] : (Array.isArray(node.children) ? node.children : []);

  const prepareNodeBox = (node, depth) => {
    const titleText = node.label_tw || node.label_original || node.category || "未命名節點";
    const hasDistinctOrig = Boolean(node.label_original && node.label_original !== titleText);

    const titleFontSize = depth === 0 ? 15 : (depth === 1 ? 13.5 : 12.5);
    const titleFontWeight = depth === 0 ? 700 : 600;
    const titleLineHeight = Math.round(titleFontSize * 1.48);
    const maxTextWidth = depth === 0 ? 310 : (depth === 1 ? 380 : 350);

    const titleLines = wrapMindMapText(titleText, maxTextWidth, titleFontSize, titleFontWeight);
    const origFontSize = 11.5;
    const origLineHeight = 16;
    const origLines = hasDistinctOrig
      ? wrapMindMapText(node.label_original, maxTextWidth, origFontSize, 400)
      : [];

    const pages = Array.isArray(node.evidence)
      ? [...new Set(node.evidence.map((item) => item.page_number).filter((p) => Number.isInteger(p)))]
      : [];
    const pageText = pages.length ? `PDF p. ${pages.join(", ")}` : "";
    const pageFontSize = 11;
    const pageLineHeight = 15;
    const pageLines = pageText
      ? wrapMindMapText(pageText, maxTextWidth, pageFontSize, 600)
      : [];

    let maxLinePx = 0;
    titleLines.forEach((line) => {
      maxLinePx = Math.max(maxLinePx, measureSvgTextWidth(line, titleFontSize, titleFontWeight));
    });
    origLines.forEach((line) => {
      maxLinePx = Math.max(maxLinePx, measureSvgTextWidth(line, origFontSize, 400));
    });
    pageLines.forEach((line) => {
      maxLinePx = Math.max(maxLinePx, measureSvgTextWidth(line, pageFontSize, 600));
    });

    const padLeft = 18;
    const padRight = 18;
    const padTop = 16;
    const padBottom = 16;
    const cardWidth = Math.max(190, Math.min(maxTextWidth + padLeft + padRight + 8, Math.ceil(maxLinePx) + padLeft + padRight + 8));

    const blockGap = 16;
    let contentHeight = titleLines.length * titleLineHeight;
    if (origLines.length) {
      contentHeight += blockGap + origLines.length * origLineHeight;
    }
    if (pageLines.length) {
      contentHeight += blockGap + pageLines.length * pageLineHeight;
    }
    const cardHeight = padTop + contentHeight + padBottom;

    return {
      node,
      depth,
      titleLines,
      titleFontSize,
      titleFontWeight,
      titleLineHeight,
      origLines,
      origFontSize,
      origLineHeight,
      blockGap,
      pageText,
      pageLines,
      pageFontSize,
      pageLineHeight,
      width: cardWidth,
      height: cardHeight,
      padLeft,
      padTop,
    };
  };

  // First pass: measure boxes and collect max width per depth.
  const maxWidthByDepth = new Map();
  const buildTreeMeta = (node, depth) => {
    const box = prepareNodeBox(node, depth);
    maxWidthByDepth.set(depth, Math.max(maxWidthByDepth.get(depth) || 0, box.width));
    box.childRecords = visibleChildren(node).map((child) => buildTreeMeta(child, depth + 1));
    return box;
  };

  const rootBox = buildTreeMeta(root, 0);

  // Compute dynamic column X offsets with generous gap so edges and collapse buttons never collide.
  const columnGap = 176;
  const xByDepth = new Map();
  let runningX = 36;
  const maxDepth = Math.max(...maxWidthByDepth.keys());
  for (let d = 0; d <= maxDepth; d++) {
    xByDepth.set(d, runningX);
    runningX += (maxWidthByDepth.get(d) || 240) + columnGap;
  }

  // Second pass: vertical subtree layout using exact card heights.
  const nodes = [];
  const edges = [];
  const verticalGap = 52;
  let nextY = 36;

  const assignPositions = (box) => {
    box.x = xByDepth.get(box.depth) || 36;
    if (!box.childRecords.length) {
      box.y = nextY;
      nextY += box.height + verticalGap;
    } else {
      const startY = nextY;
      box.childRecords.forEach((child) => assignPositions(child));
      const firstChild = box.childRecords[0];
      const lastChild = box.childRecords[box.childRecords.length - 1];
      const childrenCenterY =
        ((firstChild.y + firstChild.height / 2) + (lastChild.y + lastChild.height / 2)) / 2;
      box.y = Math.max(startY, childrenCenterY - box.height / 2);
      const bottomAfterBox = box.y + box.height + verticalGap;
      if (bottomAfterBox > nextY) {
        nextY = bottomAfterBox;
      }
      box.childRecords.forEach((child) => edges.push([box, child]));
    }
    nodes.push(box);
  };

  assignPositions(rootBox);

  const totalWidth = Math.max(780, ...nodes.map((n) => n.x + n.width)) + 56;
  const totalHeight = Math.max(460, ...nodes.map((n) => n.y + n.height)) + 44;

  const svg = makeSvg("svg", {
    xmlns: svgNS,
    viewBox: `0 0 ${totalWidth} ${totalHeight}`,
    width: totalWidth,
    height: totalHeight,
    preserveAspectRatio: "xMidYMid meet",
    role: "img",
    "aria-label": "雙語學術文獻心智圖",
  });
  svg.style.fontFamily = fontFamily;

  const viewport = makeSvg("g", { class: "mindmap-viewport" });
  svg.appendChild(viewport);

  // Draw edges cleanly from parent right-middle to child left-middle.
  edges.forEach(([parent, child]) => {
    // Parent edges leave the expand/collapse control before travelling to a child.
    const startX = parent.x + parent.width + 12;
    const startY = parent.y + parent.height / 2;
    const endX = child.x;
    const endY = child.y + child.height / 2;
    const midX = (startX + endX) / 2;
    const theme = categoryColors[child.node.category] || categoryColors.research_background;

    const path = makeSvg("path", {
      d: `M ${startX} ${startY} C ${midX} ${startY}, ${midX} ${endY}, ${endX} ${endY}`,
      fill: "none",
      stroke: theme.accent,
      "stroke-opacity": 0.48,
      "stroke-width": 2.2,
    });
    viewport.appendChild(path);
  });

  // Draw node cards
  nodes.forEach((box) => {
    const node = box.node;
    const theme = categoryColors[node.category] || categoryColors.research_background;
    const allChildren = Array.isArray(node.children) ? node.children : [];
    const hasChildren = allChildren.length > 0;
    const isCollapsed = collapsed.has(node);

    const group = makeSvg("g", {
      transform: `translate(${box.x},${box.y})`,
    });
    if (interactive && hasChildren) {
      group.setAttribute("role", "button");
      group.setAttribute("tabindex", "0");
      group.style.cursor = "pointer";
    }

    const rect = makeSvg("rect", {
      x: 0,
      y: 0,
      width: box.width,
      height: box.height,
      rx: 10,
      ry: 10,
      fill: theme.bg,
      stroke: theme.border,
      "stroke-width": box.depth === 0 ? 2 : 1.4,
    });
    group.appendChild(rect);

    if (box.depth > 0) {
      const accentBar = makeSvg("rect", {
        x: 0,
        y: 0,
        width: 5,
        height: box.height,
        rx: 3,
        ry: 3,
        fill: theme.accent,
      });
      group.appendChild(accentBar);
    }

    let cursorY = box.padTop + box.titleFontSize;
    box.titleLines.forEach((line) => {
      const t = makeSvg("text", {
        x: box.padLeft,
        y: cursorY,
        fill: theme.titleColor,
        "font-size": box.titleFontSize,
        "font-weight": box.titleFontWeight,
        "font-family": fontFamily,
      });
      t.textContent = line;
      group.appendChild(t);
      cursorY += box.titleLineHeight;
    });

    if (box.origLines.length) {
      cursorY += box.blockGap;
      box.origLines.forEach((line) => {
        const t = makeSvg("text", {
          x: box.padLeft,
          y: cursorY,
          fill: theme.origColor,
          "font-size": box.origFontSize,
          "font-weight": 400,
          "font-family": fontFamily,
        });
        t.textContent = line;
        group.appendChild(t);
        cursorY += box.origLineHeight;
      });
    }

    if (box.pageLines.length) {
      cursorY += box.blockGap;
      box.pageLines.forEach((line) => {
        const pText = makeSvg("text", {
          x: box.padLeft,
          y: cursorY,
          fill: theme.pageColor,
          "font-size": box.pageFontSize,
          "font-weight": 600,
          "font-family": fontFamily,
        });
        pText.textContent = line;
        group.appendChild(pText);
        cursorY += box.pageLineHeight;
      });
    }

    if (hasChildren) {
      const cx = box.width;
      const cy = box.height / 2;
      const toggleCircle = makeSvg("circle", {
        cx,
        cy,
        r: 10,
        fill: theme.accent,
        stroke: "#ffffff",
        "stroke-width": 2,
      });
      const toggleLabel = makeSvg("text", {
        x: cx,
        y: cy + 4,
        "text-anchor": "middle",
        fill: "#ffffff",
        "font-size": 12,
        "font-weight": 700,
        "font-family": fontFamily,
      });
      toggleLabel.textContent = isCollapsed ? "+" : "−";
      group.appendChild(toggleCircle);
      group.appendChild(toggleLabel);

      if (interactive && onToggleNode) {
        const handleToggle = () => onToggleNode(node);
        group.addEventListener("click", handleToggle);
        group.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            handleToggle();
          }
        });
      }
    }

    viewport.appendChild(group);
  });

  return { svg, viewport, width: totalWidth, height: totalHeight };
}

function renderInteractiveMindMap(report) {
  const container = document.getElementById("view-mindmap");
  const root = report && report.mind_map && report.mind_map.root;
  if (!container || !root) return;

  container.replaceChildren();
  container.classList.add("has-content");

  const collapsed = new Set();

  const toolbar = document.createElement("div");
  toolbar.className = "mindmap-toolbar";

  const hint = document.createElement("span");
  hint.textContent = "操作方式：滾輪縮放、按住拖曳平移、點擊右側節點圓鈕展開或收合子節點。";
  hint.style.cssText = "font-size:.84rem;color:#64748b;";

  const actions = document.createElement("div");
  actions.className = "mindmap-toolbar-actions";

  const makeToolBtn = (label) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "mindmap-tool-btn";
    btn.textContent = label;
    return btn;
  };

  const fitButton = makeToolBtn("適應視窗");
  const resetButton = makeToolBtn("100% 原寸");
  const expandAllButton = makeToolBtn("展開全部");
  const collapseDetailsButton = makeToolBtn("僅看主分支");
  const zoomBadge = document.createElement("span");
  zoomBadge.style.cssText = "font-size:.78rem;color:#475569;font-weight:600;min-width:48px;text-align:right;";

  actions.append(fitButton, resetButton, expandAllButton, collapseDetailsButton, zoomBadge);
  toolbar.append(hint, actions);
  container.appendChild(toolbar);

  const canvasWrap = document.createElement("div");
  canvasWrap.style.cssText = "width:100%;height:680px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;position:relative;";
  container.appendChild(canvasWrap);

  let scale = 1;
  let translateX = 16;
  let translateY = 16;
  let pointerStart = null;
  let dragged = false;
  let currentSvg = null;
  let currentViewport = null;
  let layoutWidth = 900;
  let layoutHeight = 650;

  const applyTransform = () => {
    if (currentViewport) {
      currentViewport.setAttribute(
        "transform",
        `translate(${translateX},${translateY}) scale(${scale})`
      );
    }
    zoomBadge.textContent = `${Math.round(scale * 100)}%`;
  };

  const fitToContainer = () => {
    const rect = canvasWrap.getBoundingClientRect();
    const viewW = rect.width > 120 ? rect.width : 960;
    const viewH = rect.height > 120 ? rect.height : 680;
    scale = Math.min(1, (viewW - 24) / layoutWidth, (viewH - 24) / layoutHeight);
    scale = Math.max(0.25, scale);
    translateX = Math.max(12, (viewW - layoutWidth * scale) / 2);
    translateY = Math.max(12, (viewH - layoutHeight * scale) / 2);
    applyTransform();
  };

  const redraw = (autoFit = false) => {
    canvasWrap.replaceChildren();
    const built = buildMindMapSvgElement(root, {
      interactive: true,
      collapsed,
      onToggleNode: (node) => {
        if (dragged) return;
        if (collapsed.has(node)) collapsed.delete(node);
        else collapsed.add(node);
        redraw(false);
      },
    });
    currentSvg = built.svg;
    currentViewport = built.viewport;
    layoutWidth = built.width;
    layoutHeight = built.height;

    // Interactive SVG fills canvasWrap while preserving full layout dimensions on attributes for PNG export.
    currentSvg.style.cssText = "display:block;width:100%;height:100%;cursor:grab;touch-action:none;";
    currentSvg.removeAttribute("viewBox");
    canvasWrap.appendChild(currentSvg);

    currentSvg.addEventListener("pointerdown", (event) => {
      pointerStart = {
        x: event.clientX,
        y: event.clientY,
        tx: translateX,
        ty: translateY,
      };
      dragged = false;
      currentSvg.style.cursor = "grabbing";
      currentSvg.setPointerCapture(event.pointerId);
    });

    currentSvg.addEventListener("pointermove", (event) => {
      if (!pointerStart) return;
      const dx = event.clientX - pointerStart.x;
      const dy = event.clientY - pointerStart.y;
      if (Math.abs(dx) + Math.abs(dy) > 5) dragged = true;
      translateX = pointerStart.tx + dx;
      translateY = pointerStart.ty + dy;
      applyTransform();
    });

    const stopDragging = () => {
      pointerStart = null;
      if (currentSvg) currentSvg.style.cursor = "grab";
    };

    currentSvg.addEventListener("pointerup", stopDragging);
    currentSvg.addEventListener("pointercancel", stopDragging);
    currentSvg.addEventListener("lostpointercapture", stopDragging);

    currentSvg.addEventListener("wheel", (event) => {
      event.preventDefault();
      const factor = event.deltaY < 0 ? 1.12 : 0.89;
      scale = Math.min(2.8, Math.max(0.25, scale * factor));
      applyTransform();
    }, { passive: false });

    if (autoFit) {
      fitToContainer();
    } else {
      applyTransform();
    }
  };

  fitButton.addEventListener("click", fitToContainer);
  resetButton.addEventListener("click", () => {
    scale = 1;
    translateX = 16;
    translateY = 16;
    applyTransform();
  });
  expandAllButton.addEventListener("click", () => {
    collapsed.clear();
    redraw(true);
  });
  collapseDetailsButton.addEventListener("click", () => {
    collapsed.clear();
    if (Array.isArray(root.children)) {
      root.children.forEach((child) => {
        if (Array.isArray(child.children) && child.children.length > 0) {
          collapsed.add(child);
        }
      });
    }
    redraw(true);
  });

  redraw(true);
}

/**
 * 8. PDF 分析報告下載（列印樣式）
 */
function initPDFExport() {
  const button = document.getElementById("btn-export-pdf");
  if (!button) return;

  button.addEventListener("click", async () => {
    if (!getDisplayedReport()) {
      alert("請先完成論文分析或載入示範報告，再下載 PDF 報告。");
      return;
    }

    const report = document.getElementById("view-report");
    if (!report || !report.textContent.trim()) {
      alert("目前沒有可供下載的報告內容。");
      return;
    }

    const reportTab = document.getElementById("tab-report-btn");
    const mindmapTab = document.getElementById("tab-mindmap-btn");
    const mindmapView = document.getElementById("view-mindmap");

    if (reportTab) reportTab.classList.add("active");
    if (mindmapTab) mindmapTab.classList.remove("active");
    if (mindmapView) mindmapView.style.display = "none";
    report.style.display = "block";

    let printImage = null;
    let printImageUrl = null;
    let sourceSvg = null;
    const cleanup = () => {
      document.body.classList.remove("printing-report");
      if (sourceSvg) sourceSvg.classList.remove("mindmap-print-source-hidden");
      if (printImage) printImage.remove();
      if (printImageUrl) URL.revokeObjectURL(printImageUrl);
      printImage = null;
      printImageUrl = null;
      sourceSvg = null;
    };

    try {
      sourceSvg = report.querySelector(".mindmap-print-container svg");
      if (sourceSvg) {
        const sourceViewport = sourceSvg.querySelector(".mindmap-viewport");
        const printSvg = sourceSvg.cloneNode(true);
        const printViewport = printSvg.querySelector(".mindmap-viewport");
        if (printViewport) printViewport.removeAttribute("transform");

        // Use the browser's actual SVG paint bounds so the print image's viewBox
        // cannot crop labels that extend beyond the estimated layout dimensions.
        if (sourceViewport && typeof sourceViewport.getBBox === "function") {
          const bounds = sourceViewport.getBBox();
          if ([bounds.x, bounds.y, bounds.width, bounds.height].every(Number.isFinite) &&
              bounds.width > 0 && bounds.height > 0) {
            const padding = 16;
            const viewX = bounds.x - padding;
            const viewY = bounds.y - padding;
            const viewWidth = Math.ceil(bounds.width + padding * 2);
            const viewHeight = Math.ceil(bounds.height + padding * 2);
            printSvg.setAttribute("viewBox", `${viewX} ${viewY} ${viewWidth} ${viewHeight}`);
            printSvg.setAttribute("width", String(viewWidth));
            printSvg.setAttribute("height", String(viewHeight));
            printSvg.setAttribute("preserveAspectRatio", "xMidYMid meet");
          }
        }

        const svgBlob = new Blob(
          [new XMLSerializer().serializeToString(printSvg)],
          { type: "image/svg+xml;charset=utf-8" }
        );
        printImageUrl = URL.createObjectURL(svgBlob);
        printImage = document.createElement("img");
        printImage.className = "mindmap-print-image";
        printImage.alt = "雙語文獻心智圖總覽";
        printImage.src = printImageUrl;
        await printImage.decode();
        sourceSvg.classList.add("mindmap-print-source-hidden");
        sourceSvg.after(printImage);
      }

      document.body.classList.add("printing-report");
      window.addEventListener("afterprint", cleanup, { once: true });
      window.print();
    } catch (error) {
      cleanup();
      console.error("Mind map print preparation failed:", error);
      alert("無法準備完整心智圖列印內容，請重新嘗試匯出 PDF。");
    }
  });
}

/**
 * 9. PNG 心智圖高解析度匯出
 */
function initPNGExport() {
  const button = document.getElementById("btn-export-png");
  if (!button) return;

  button.addEventListener("click", async () => {
    const report = getDisplayedReport();
    const root = report && report.mind_map && report.mind_map.root;
    if (!report || !root) {
      alert("請先完成論文分析或載入示範心智圖，再下載 PNG。");
      return;
    }

    let svgUrl = null;
    let pngUrl = null;

    try {
      // Build a fresh full-tree SVG with zero pan/zoom distortion so PNG always captures the entire mind map cleanly.
      const built = buildMindMapSvgElement(root, {
        interactive: false,
        collapsed: new Set(),
      });
      const svgClone = built.svg;
      const width = built.width;
      const height = built.height;

      const background = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      background.setAttribute("x", "0");
      background.setAttribute("y", "0");
      background.setAttribute("width", String(width));
      background.setAttribute("height", String(height));
      background.setAttribute("fill", "#ffffff");
      svgClone.insertBefore(background, svgClone.firstChild);

      const serializer = new XMLSerializer();
      const svgText = serializer.serializeToString(svgClone);
      const svgBlob = new Blob([svgText], { type: "image/svg+xml;charset=utf-8" });
      svgUrl = URL.createObjectURL(svgBlob);

      const image = new Image();
      await new Promise((resolve, reject) => {
        image.onload = resolve;
        image.onerror = () => reject(new Error("無法將心智圖 SVG 轉換成圖片。"));
        image.src = svgUrl;
      });

      const resolution = width * 2 > 12000 || height * 2 > 12000 ? 1.5 : 2;
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(width * resolution);
      canvas.height = Math.round(height * resolution);

      const context = canvas.getContext("2d");
      if (!context) {
        throw new Error("無法建立 PNG 繪圖畫布。");
      }

      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.scale(resolution, resolution);
      context.drawImage(image, 0, 0, width, height);

      const pngBlob = await new Promise((resolve, reject) => {
        canvas.toBlob((blob) => {
          if (blob) resolve(blob);
          else reject(new Error("PNG 圖片產生失敗。"));
        }, "image/png");
      });

      pngUrl = URL.createObjectURL(pngBlob);

      const link = document.createElement("a");
      link.href = pngUrl;
      link.download = "academic-literature-mindmap.png";
      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => URL.revokeObjectURL(pngUrl), 1000);
      pngUrl = null;
    } catch (error) {
      console.error("PNG export failed:", error);
      alert("PNG 匯出失敗：" + (error.message || "未知錯誤"));
    } finally {
      if (svgUrl) URL.revokeObjectURL(svgUrl);
      if (pngUrl) URL.revokeObjectURL(pngUrl);
    }
  });
}
