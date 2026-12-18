# AI 學術文獻分析與雙語心智圖生成系統

## AI Academic Literature Analyzer & Bilingual Mind Map Generator

[![Python Version](https://img.shields.io/badge/Python-3.13%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Local Model](https://img.shields.io/badge/Ollama-qwen3.5%3A4b-purple.svg)](https://ollama.com/)
[![Target Cost](https://img.shields.io/badge/Target%20Cost-NT%240-orange.svg)]()

> 一套專為學術文獻閱讀與研究整理設計的輔助分析系統。以 **原文封閉式分析（Closed-Domain Grounded Analysis）** 為核心原則，要求 AI 僅根據使用者上傳的 PDF 擷取、整理、摘要及比較研究內容，不自行補充外部知識。分析結果整合 **PDF 實體頁碼、原文引句與來源依據驗證機制**，並以原文語言及繁體中文呈現雙語報告與階層式互動心智圖。

**目前版本：v2.0 正式版。** 已完成本機 Ollama 即時分析、離線示範展示模式、雙語報告、Markmap 階層式心智圖與 PDF/PNG 匯出功能。

---

## 專案簡介 (Introduction)

閱讀外文學術文獻往往需要大量時間。尤其當研究者手上有多篇外文論文，卻必須在有限時間內判斷哪些文獻真正符合報告主題時，逐頁閱讀可能造成相當大的負擔。

一般通用型 AI 工具雖然能快速摘要，但也可能出現過度推論、補充原文未提及的資訊，以及遺失原文出處等問題。

本系統透過 PDF 文字擷取、結構化分析、來源依據驗證與雙語呈現，協助使用者更有效率地理解學術文獻。

### 核心設計理念

1. **原文封閉式分析**：AI 僅根據上傳的 PDF 執行內容擷取、摘要、整理、翻譯及主題相關性比較，不自行補充外部背景知識。原文未提及的資訊標示為 `【原文未提及】`，無法辨識的內容則標示為 `【無法辨識】`。

2. **實體頁碼追溯**：以 PDF 實際檔案頁碼（1、2、3……）作為來源定位依據，不將期刊印刷頁碼與 PDF 實體頁碼混淆。

3. **來源依據與引註驗證機制**：重要論點會對應原文引句及 PDF 實體頁碼，並透過後端驗證器 `analysis_validator.py` 核對來源依據。未通過驗證的內容會被攔截，避免未經驗證的資料直接寫入報告。

4. **動態雙語適配**：
   - 英文論文：英文原文＋繁體中文。
   - 日文論文：日文＋繁體中文。
   - 簡體中文論文：簡體中文＋繁體中文。
   - 繁體中文論文：僅呈現繁體中文，避免重複欄位。

5. **降低輸出波動與專有名詞忠實原則**：本機推論採用 `temperature: 0.0` 與 `seed: 42` 等設定，降低輸出波動，並加入動態詞彙表與專有名詞處理規則，降低地名與族群名稱誤譯的風險。

6. **結構化報告與心智圖**：將全文概述、章節大綱、研究背景、研究目的、研究方法、核心論點、研究發現、研究結論及重要引句整理成雙語報告與三層階層式心智圖。

7. **零 API 費用的本機運行**：採用本機 Ollama（`qwen3.5:4b`）進行 AI 推論，不需要購買 API 額度或綁定信用卡。同時內建靜態示範展示模式（Demo Mode），支援不使用 AI 模型的展示。

---

## 系統功能狀態 (System Status)

### 已完成 (Completed)

- [x] **正式需求規格書**：建立 `PROJECT_SPEC.md`。
- [x] **FastAPI 核心架構**：後端主程式 `app/main.py`、組態 `app/config.py` 與 Pydantic 資料模型 `app/models/schemas.py`。
- [x] **PDF 文字擷取與清理引擎**：使用 PyMuPDF（fitz）擷取數位原生 PDF，支援 1-based 實體頁碼、格式檢查、拒絕無文字掃描檔、`document_id` 隔離與 TTL 暫存清理。
- [x] **PDF 基本資料辨識與確認流程**：從前兩頁最多 8,000 字元辨識標題、作者、年份與語言，支援使用者確認、修改或略過。
- [x] **本機 Ollama 即時分析引擎**：整合 `qwen3.5:4b`（`app/services/ollama_service.py`），支援長文分段萃取、逐字引句復原、動態詞彙表與雙語報告組裝。
- [x] **來源依據驗證與原子存檔**：保存前透過 `analysis_validator.py` 核對 `EvidenceRef` 與實體頁碼，並以原子寫入（`.tmp` + `os.replace`）降低檔案寫入中斷造成的損毀風險。
- [x] **完整雙語報告與 Markmap 心智圖**：網頁端呈現雙語對照報告、原文證據框與可互動三層雙語心智圖。
- [x] **PDF 與 PNG 匯出**：支援瀏覽器「另存為 PDF」及心智圖 PNG 圖片匯出下載。
- [x] **離線示範展示模式（Demo Mode）**：內建預先審核完成的靜態示範報告 `demo_report.json`，前端與匯出檔案均標示為「示範展示模式」，不消耗 AI 推論資源。
- [x] **自動化測試套件**：共 199 項 pytest 測試（198 passed、1 expected xfail）。

### 未來規劃 (Future Work)

- [ ] 評估符合零預算需求之雲端部署方案（如 Hugging Face Spaces 等）。
- [ ] 進一步優化雙欄排版 PDF 的閱讀順序解析。

---

## PDF 上傳與文字擷取規格 (PDF Processing Specs)

| 項目 | 規格 |
|---|---|
| 支援文件 | 數位原生、具有可選取文字的學術論文 PDF |
| 不支援文件 | 純圖片掃描檔、影印照片 PDF（第一版不含 OCR） |
| 單一 PDF 大小 | 預設最多 10 MB（可透過 `MAX_FILE_SIZE_MB` 調整） |
| 單一 PDF 頁數 | 最多 50 頁（可透過 `MAX_PAGES` 調整） |
| 支援語言 | 英文、日文、繁體中文、簡體中文 |

---

## 動態雙語呈現規則 (Bilingual Output)

| PDF 原始語言 | 輸出方式 |
|---|---|
| 英文 | 英文＋繁體中文 |
| 日文 | 日文＋繁體中文 |
| 簡體中文 | 簡體中文＋繁體中文 |
| 繁體中文 | 繁體中文單一呈現 |

---

## API 路由清單 (API Endpoints)

| 方法 | 路由端點 | 功能說明 | 狀態 |
|---|---|---|---|
| `GET` | `/` | 系統首頁（Web 操作介面） | 已實作 |
| `GET` | `/api/health` | 服務健康檢查 | 已實作 |
| `GET` | `/api/info` | 系統規格及限制資訊 | 已實作 |
| `GET` | `/api/ollama/status` | 檢查本機 Ollama 服務與模型就緒狀態 | 已實作 |
| `POST` | `/api/documents/upload` | 上傳 PDF 並逐頁擷取文字 | 已實作 |
| `GET` | `/api/documents/{document_id}` | 查詢文件基本處理資訊 | 已實作 |
| `GET` | `/api/documents/{document_id}/pages` | 取得逐頁原文及實體頁碼 | 已實作 |
| `POST` | `/api/analysis` | 執行本機 Ollama 文獻分析並驗證回傳報告 | 已實作 |
| `GET` | `/api/demo/report` | 載入預先準備的靜態示範報告（不呼叫 AI） | 已實作 |
| `GET` | `/api/reports/{report_id}` | 取得已驗證保存的分析報告 | 已實作 |

---

# 本機啟動與手機瀏覽操作指南

**上台報告前，請按照以下步驟操作。**

本指南適用於已經完成專案安裝與設定的 Windows 電腦。

啟動後會同時使用三項服務：

1. **Ollama**：負責在筆電上執行本機 AI 模型。
2. **FastAPI**：負責啟動文獻分析系統網頁。
3. **Cloudflare Tunnel**：產生手機也能開啟的公開網址。

不需要另外租用伺服器，也不需要購買 API 額度。

## 一、啟動前確認

請先確認：

- 筆電已連上網路。
- 專案資料夾仍位於 `OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統`。
- 已經安裝 Python、Ollama 與 cloudflared。
- 專案的 `.venv` 虛擬環境已經建立。
- 已經安裝 `qwen3.5:4b` 模型。

**注意：** 第一次啟動前，請先確認上述環境已經安裝完成。以下指令是用來啟動服務，不是重新安裝整個專案。

## 二、一鍵啟動全部服務

### 步驟 1：開啟 PowerShell

1. 按下鍵盤上的 Windows 鍵。
2. 搜尋 `PowerShell`。
3. 開啟 Windows PowerShell。
4. 確認沒有其他舊的專案伺服器或 Cloudflare Tunnel 正在執行。

### 步驟 2：複製以下整段指令

將以下程式碼完整複製，貼到 PowerShell，然後按下 Enter。

```powershell
# 專案資料夾位置
$projectPath = "$HOME\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"

# 確認專案資料夾存在
if (!(Test-Path $projectPath)) {
    Write-Host "找不到專案資料夾，請確認專案位置。" -ForegroundColor Red
    return
}

# 確認虛擬環境存在
$pythonPath = Join-Path $projectPath ".venv\Scripts\python.exe"

if (!(Test-Path $pythonPath)) {
    Write-Host "找不到專案的 Python 虛擬環境，請先完成專案安裝。" -ForegroundColor Red
    return
}

# 確認 Ollama 是否已經啟動
Write-Host "`n[1/3] 正在確認 Ollama..." -ForegroundColor Cyan

$ollamaReady = $false

try {
    Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null
    $ollamaReady = $true
}
catch {
    Write-Host "Ollama 尚未啟動，正在開啟..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList '-NoExit', '-Command', 'ollama serve'
    Start-Sleep -Seconds 5

    try {
        Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 5 | Out-Null
        $ollamaReady = $true
    }
    catch {
        Write-Host "Ollama 啟動失敗，請檢查 Ollama 是否已正確安裝。" -ForegroundColor Red
        return
    }
}

# 確認 AI 模型是否存在
if (!$ollamaReady) {
    Write-Host "Ollama 尚未就緒。" -ForegroundColor Red
    return
}

Write-Host "Ollama 已經啟動。" -ForegroundColor Green

Write-Host "`n正在確認 qwen3.5:4b 模型..." -ForegroundColor Cyan

$models = ollama list | Out-String

if ($models -notmatch 'qwen3\.5:4b') {
    Write-Host "尚未找到模型，正在下載 qwen3.5:4b..." -ForegroundColor Yellow
    ollama pull qwen3.5:4b

    if ($LASTEXITCODE -ne 0) {
        Write-Host "模型下載失敗，請檢查網路或 Ollama 狀態。" -ForegroundColor Red
        return
    }
}

Write-Host "AI 模型已經準備完成。" -ForegroundColor Green

# 啟動 FastAPI 網頁伺服器
Write-Host "`n[2/3] 正在啟動網頁伺服器..." -ForegroundColor Cyan

Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$projectPath'; & '$pythonPath' -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

Start-Sleep -Seconds 4

# 確認 cloudflared 是否已安裝
if (!(Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "找不到 cloudflared，請確認已經安裝並加入 PATH。" -ForegroundColor Red
    return
}

# 啟動 Cloudflare Tunnel
Write-Host "`n[3/3] 正在建立手機公開網址..." -ForegroundColor Cyan

Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cloudflared tunnel --url http://127.0.0.1:8000'

Write-Host "`n====================================" -ForegroundColor Green
Write-Host "系統啟動指令已送出！" -ForegroundColor Green
Write-Host "請等待 Cloudflare 產生公開網址。" -ForegroundColor Yellow
Write-Host "====================================" -ForegroundColor Green
```

### 步驟 3：等待三個服務啟動

執行後，電腦會自動開啟數個 PowerShell 視窗。

請不要關閉這些視窗。

各視窗的用途如下：

| 服務 | 用途 |
|---|---|
| Ollama | 執行本機 AI 模型 |
| FastAPI | 執行文獻分析系統 |
| Cloudflare Tunnel | 提供手機連線網址 |

如果電腦原本已經有 Ollama 在背景執行，程式會直接使用原本的服務，不會再重複啟動。

如果電腦尚未下載 `qwen3.5:4b`，指令會先嘗試下載模型。第一次下載需要等待一段時間。

## 三、取得手機可以開啟的網址

### 步驟 1：找到 Cloudflare 視窗

請找到剛剛自動開啟、負責執行 `cloudflared` 的 PowerShell 視窗。

等待畫面出現類似以下內容：

```text
Your quick Tunnel has been created!
https://example-name.trycloudflare.com
```

其中：

`https://example-name.trycloudflare.com`

就是你的手機公開網址。

**注意：** 每次重新建立 Quick Tunnel，產生的網址可能不同，不能直接使用上一次的網址。

### 步驟 2：使用手機開啟

1. 複製 Cloudflare 顯示的完整 `https://` 網址。
2. 打開手機的 Chrome、Safari 或其他瀏覽器。
3. 將網址貼到網址列。
4. 按下 Enter 或前往。

成功後，就能直接使用手機瀏覽器開啟你的 AI 學術文獻分析系統。

不需要讓手機安裝 Python、Ollama 或其他程式。

## 四、上台展示時如何操作

系統啟動後，可以依照以下順序展示：

1. 先用筆電開啟系統首頁，確認網頁正常顯示。
2. 用手機開啟 Cloudflare 公開網址，展示手機也能連線。
3. 若要展示系統介面及預先準備的分析成果，可以選擇「示範展示模式（Demo Mode）」。
4. 若要展示真正的 AI 文獻分析，請使用即時分析功能，上傳符合規格的 PDF。
5. 等待本機 Ollama 執行分析。
6. 展示雙語報告、原文引句、PDF 實體頁碼及互動式心智圖。
7. 最後展示 PDF 與 PNG 匯出功能。

### 示範模式與即時分析的差別

| 項目 | 示範展示模式 | 即時 AI 分析 |
|---|---|---|
| 使用資料 | 預先準備的 `demo_report.json` | 使用者上傳的 PDF |
| 是否呼叫 AI | 否 | 是 |
| 是否需要 Ollama | 不需要進行 AI 推論 | 需要 |
| 是否產生分析結果 | 載入預先準備的結果 | 即時分析產生結果 |
| 主要用途 | 快速展示系統成果 | 展示實際分析功能 |

**特別提醒：** 示範展示模式呈現的是預先準備的資料，不代表剛剛即時分析了一篇論文。若要證明 AI 即時分析能力，請使用即時分析模式。

## 五、如果網頁打不開，怎麼辦？

請依照以下順序檢查：

### 情況 1：筆電本身就打不開網頁

先在筆電瀏覽器輸入：

```text
http://127.0.0.1:8000
```

如果無法開啟，請檢查 FastAPI 的 PowerShell 視窗是否出現錯誤訊息。

### 情況 2：筆電可以開啟，但手機不行

請檢查：

1. Cloudflare 的 PowerShell 視窗是否仍然開啟。
2. 網址是否為最新產生的 `trycloudflare.com` 網址。
3. 手機是否能正常連上網際網路。
4. 是否完整複製網址，沒有漏掉任何字元。

### 情況 3：AI 分析無法執行

請確認：

1. Ollama 服務仍然正常執行。
2. 已經安裝 `qwen3.5:4b`。
3. Ollama 的 PowerShell 視窗沒有出現錯誤。
4. 電腦仍有足夠的記憶體與運算資源。

也可以在筆電瀏覽器開啟：

```text
http://127.0.0.1:8000/api/ollama/status
```

查看本機 Ollama 的服務與模型狀態。

## 六、展示結束後如何關閉

展示完成後，請依照以下順序關閉：

1. 找到 Cloudflare Tunnel 的 PowerShell 視窗。
2. 按下 `Ctrl + C`，停止公開網址服務。
3. 找到 FastAPI 的 PowerShell 視窗。
4. 按下 `Ctrl + C`，停止網頁伺服器。
5. 如果是本次另外開啟的 Ollama 視窗，也可以按下 `Ctrl + C` 停止服務。

如果 Ollama 原本就在 Windows 背景執行，不需要為了結束展示而強制關閉它。

**注意：** 關閉 Cloudflare Tunnel 後，手機公開網址就無法繼續使用。

---

## 七、上台前最後檢查清單

建議在正式報告前，先完成以下確認：

- [ ] 筆電已接上電源。
- [ ] 筆電已連上穩定的網際網路。
- [ ] Ollama 可以正常啟動。
- [ ] `qwen3.5:4b` 模型已經下載完成。
- [ ] FastAPI 網頁可以透過 `http://127.0.0.1:8000` 開啟。
- [ ] Cloudflare 已成功產生 `trycloudflare.com` 公開網址。
- [ ] 手機可以正常開啟公開網址。
- [ ] 示範展示模式可以正常載入。
- [ ] 即時 AI 分析功能可以正常使用。
- [ ] PDF 與 PNG 匯出功能可以正常使用。

**最後提醒：**

正式上台前，建議至少提前 10～15 分鐘啟動所有服務，並用手機實際開啟一次公開網址。

展示期間請保持筆電開機、網路連線正常，並且不要關閉執行 Ollama、FastAPI 與 Cloudflare Tunnel 的 PowerShell 視窗。

Cloudflare Quick Tunnel 是臨時公開網址，並非永久網址，也不保證服務永遠不中斷。請勿在公開展示期間上傳含有個人隱私或機密內容的文件。

---

## 專案開發環境 (Development Environment)

| 項目 | 使用技術 |
|---|---|
| 程式語言 | Python 3.13+ |
| 後端框架 | FastAPI |
| 資料驗證 | Pydantic |
| PDF 解析 | PyMuPDF |
| 本機 AI 推論 | Ollama |
| AI 模型 | qwen3.5:4b |
| 前端心智圖 | Markmap |
| 資料格式 | JSON |
| 自動化測試 | Pytest |
| 手機遠端連線 | Cloudflare Quick Tunnel |

---

## 專案目標

本專案希望透過本機 AI 模型、PDF 原文追溯與雙語結構化整理，降低學術文獻閱讀與研究整理的時間成本。

系統的核心並不是單純追求摘要速度，而是讓使用者能夠回到原始文獻，確認每一項重要論點的來源，並透過雙語報告及心智圖更有效率地掌握研究內容。

**AI Academic Literature Analyzer & Bilingual Mind Map Generator**
