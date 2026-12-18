# AI 學術文獻分析與雙語心智圖生成系統

## AI Academic Literature Analyzer & Bilingual Mind Map Generator

[![Python Version](https://img.shields.io/badge/Python-3.13%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Local Model](https://img.shields.io/badge/Ollama-qwen3.5%3A4b-purple.svg)](https://ollama.com/)
[![Target Cost](https://img.shields.io/badge/Target%20Cost-NT%240-orange.svg)]()

> 一套專為學術文獻閱讀與研究整理設計的輔助分析系統。以 **原文封閉式分析（Closed-Domain Grounded Analysis）** 為核心原則，要求 AI 僅根據使用者上傳的 PDF 擷取、整理、摘要及比較研究內容，不自行補充外部知識。分析結果整合 **PDF 實體頁碼、原文引句與來源依據驗證機制**，並以原文語言及繁體中文呈現雙語報告與階層式互動心智圖。

**目前版本：v0.1.0。** 已完成本機 Ollama 即時分析、離線示範展示模式、雙語報告、Markmap 階層式心智圖與 PDF/PNG 匯出功能。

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

# 本機啟動與公開網頁操作指南

**本章節是上台報告前的實際操作手冊。每次準備展示時，只需要開啟 PowerShell，貼上一段啟動指令並按下 Enter，即可自動確認並啟動所需服務。**

本系統使用自己的 Windows 筆電執行 AI 模型與網站，再透過 Tailscale Funnel 提供固定的公開 HTTPS 網址。

## 一、系統運作方式

本系統由自己的筆電負責執行三項服務：

1. **Ollama**：執行本機 AI 模型 `qwen3.5:4b`。
2. **FastAPI**：啟動學術文獻分析系統。
3. **Tailscale Funnel**：將本機網站公開到網際網路，讓教師能透過手機或電腦瀏覽器使用。

```text
自己的 Windows 筆電
│
├── Ollama
│   └── qwen3.5:4b
│
├── FastAPI
│   └── http://127.0.0.1:8000
│
└── Tailscale Funnel
    └── https://laptop-3ljkbob2.tail22f757.ts.net/
        └── 教師可透過外部網路開啟
```

**重要：** 教師不需要安裝 Python、Ollama 或 Tailscale，也不需要加入私人 Tailscale 網路，只需要使用瀏覽器。

筆電必須保持開機、連接網際網路，而且不能進入睡眠或休眠，否則網站將無法繼續提供服務。

## 二、固定公開網址

本系統目前使用的固定公開網址：

**https://laptop-3ljkbob2.tail22f757.ts.net/**

這是透過 Tailscale Funnel 建立的 HTTPS 公開網址，不是 Cloudflare Quick Tunnel。

只要沿用目前的筆電、Tailscale 帳號及裝置設定，正常重新啟動 Funnel 時，就會繼續使用這個網址，不需要每次重新產生網址。

正式報告時，教師只需要開啟上述網址即可。

## 三、啟動前確認

每次準備展示前，請確認：

- [ ] 筆電已經開機。
- [ ] 筆電已經連接網際網路。
- [ ] 筆電已接上電源。
- [ ] Windows 沒有進入睡眠或休眠。
- [ ] Ollama 已經安裝。
- [ ] `qwen3.5:4b` 模型已經下載，或電腦可以在需要時下載。
- [ ] Tailscale 已經安裝並登入。
- [ ] Tailscale Funnel 已經完成公開授權。
- [ ] 專案資料夾及 `.venv` 虛擬環境仍然存在。

目前專案位置：

```text
C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統
```

## 四、一鍵啟動全部服務

**這是每次上台前主要需要執行的步驟。正常情況下，不需要再分別開啟 Ollama、FastAPI 或 Tailscale Funnel。**

### 步驟 1：開啟 PowerShell

1. 按下鍵盤上的 Windows 鍵。
2. 搜尋 `PowerShell`。
3. 開啟 Windows PowerShell。

### 步驟 2：複製以下完整指令

將以下整段程式碼完整複製，貼到 PowerShell，然後按下 Enter。

```powershell
# ==========================================
# AI Academic Literature Analyzer
# 一鍵啟動 Ollama、FastAPI 與 Tailscale Funnel
# ==========================================

$ErrorActionPreference = "Stop"

$projectPath = "$HOME\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"
$pythonPath = Join-Path $projectPath ".venv\Scripts\python.exe"
$publicUrl = "https://laptop-3ljkbob2.tail22f757.ts.net/"

Write-Host "`n==========================================" -ForegroundColor Cyan
Write-Host " AI 學術文獻分析與雙語心智圖生成系統" -ForegroundColor Cyan
Write-Host " 一鍵啟動程序" -ForegroundColor Cyan
Write-Host "==========================================`n" -ForegroundColor Cyan

# 1. 確認專案資料夾及 Python 虛擬環境

Write-Host "[1/4] 確認專案環境..." -ForegroundColor Yellow

if (!(Test-Path $projectPath)) {
    Write-Host "找不到專案資料夾：" -ForegroundColor Red
    Write-Host $projectPath
    return
}

if (!(Test-Path $pythonPath)) {
    Write-Host "找不到專案 Python 虛擬環境，請確認 .venv 是否存在。" -ForegroundColor Red
    return
}

Write-Host "專案環境確認完成。" -ForegroundColor Green

# 2. 確認並啟動 Ollama

Write-Host "`n[2/4] 確認 Ollama 與 AI 模型..." -ForegroundColor Yellow

if (!(Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "找不到 Ollama 指令，請確認 Ollama 已經安裝。" -ForegroundColor Red
    return
}

$ollamaReady = $false

try {
    Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null
    $ollamaReady = $true
}
catch {
    Write-Host "Ollama 尚未啟動，正在嘗試開啟..." -ForegroundColor Yellow

    Start-Process powershell.exe -ArgumentList @(
        "-NoExit",
        "-Command",
        "ollama serve"
    )

    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 2

        try {
            Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null
            $ollamaReady = $true
            break
        }
        catch {
            # 繼續等待 Ollama 啟動
        }
    }
}

if (!$ollamaReady) {
    Write-Host "Ollama 啟動失敗，請檢查 Ollama 服務。" -ForegroundColor Red
    return
}

Write-Host "Ollama 已正常運作。" -ForegroundColor Green

# 確認模型是否存在

$models = ollama list | Out-String

if ($models -notmatch "qwen3\.5:4b") {
    Write-Host "找不到 qwen3.5:4b，正在下載模型..." -ForegroundColor Yellow

    ollama pull qwen3.5:4b

    if ($LASTEXITCODE -ne 0) {
        Write-Host "模型下載失敗，請檢查網路及 Ollama 狀態。" -ForegroundColor Red
        return
    }
}

Write-Host "qwen3.5:4b 模型已準備完成。" -ForegroundColor Green

# 3. 確認並啟動 FastAPI

Write-Host "`n[3/4] 確認 FastAPI 網頁伺服器..." -ForegroundColor Yellow

$webReady = $false

try {
    $response = Invoke-WebRequest "http://127.0.0.1:8000/" -UseBasicParsing -TimeoutSec 3
    if ($response.StatusCode -eq 200) {
        $webReady = $true
    }
}
catch {
    $webReady = $false
}

if (!$webReady) {
    Write-Host "FastAPI 尚未啟動，正在開啟網站..." -ForegroundColor Yellow

    $startCommand = "Set-Location -LiteralPath '$projectPath'; & '$pythonPath' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

    Start-Process powershell.exe -ArgumentList @(
        "-NoExit",
        "-Command",
        $startCommand
    )

    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 2

        try {
            $response = Invoke-WebRequest "http://127.0.0.1:8000/" -UseBasicParsing -TimeoutSec 3

            if ($response.StatusCode -eq 200) {
                $webReady = $true
                break
            }
        }
        catch {
            # 繼續等待 FastAPI 啟動
        }
    }
}

if (!$webReady) {
    Write-Host "FastAPI 啟動失敗，請檢查網站伺服器視窗。" -ForegroundColor Red
    return
}

Write-Host "FastAPI 網頁已正常運作。" -ForegroundColor Green

# 4. 確認並啟動 Tailscale Funnel

Write-Host "`n[4/4] 確認 Tailscale Funnel..." -ForegroundColor Yellow

if (!(Get-Command tailscale -ErrorAction SilentlyContinue)) {
    Write-Host "找不到 Tailscale 指令，請確認 Tailscale 已經安裝。" -ForegroundColor Red
    return
}

tailscale status

if ($LASTEXITCODE -ne 0) {
    Write-Host "Tailscale 尚未正常連線，請確認已登入帳號。" -ForegroundColor Red
    return
}

Write-Host "`n正在啟動 Tailscale Funnel..." -ForegroundColor Yellow

tailscale funnel --bg 8000

if ($LASTEXITCODE -ne 0) {
    Write-Host "Funnel 啟動失敗，請檢查 Tailscale 設定或公開授權狀態。" -ForegroundColor Red
    return
}

# 顯示最終結果

Write-Host "`n==========================================" -ForegroundColor Green
Write-Host " 所有啟動指令已完成" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green

Write-Host "`n筆電本機網址：" -ForegroundColor Cyan
Write-Host "http://127.0.0.1:8000/" -ForegroundColor White

Write-Host "`n固定公開網址：" -ForegroundColor Cyan
Write-Host $publicUrl -ForegroundColor Green

Write-Host "`nFunnel 狀態：" -ForegroundColor Cyan
tailscale funnel status

Write-Host "`n請使用手機行動網路開啟上述公開網址，確認外部連線正常。" -ForegroundColor Yellow

Write-Host "`n注意：請保持 FastAPI 服務正常執行，勿關閉其 PowerShell 視窗。" -ForegroundColor Yellow
```

### 步驟 3：等待自動啟動完成

執行後，程式會自動處理以下工作：

| 項目 | 自動處理內容 |
|---|---|
| 專案環境 | 確認專案資料夾及 Python 虛擬環境 |
| Ollama | 確認服務是否運作，必要時嘗試啟動 |
| AI 模型 | 確認 `qwen3.5:4b` 是否存在，必要時下載 |
| FastAPI | 確認網站是否已經啟動，必要時自動開啟 |
| Tailscale | 確認裝置連線狀態 |
| Funnel | 啟動固定公開網址 |

如果某項服務原本已經正常運作，程式會優先使用現有服務，不需要重複啟動。

如果模型尚未下載，程式會嘗試下載 `qwen3.5:4b`。第一次下載可能需要等待較長時間。

**注意：**

- 一鍵啟動程序會另外開啟 FastAPI 的 PowerShell 視窗。
- 如果 Ollama 原本沒有運作，也可能另外開啟 Ollama 的 PowerShell 視窗。
- 請不要關閉正在執行 FastAPI 的視窗。
- Tailscale Funnel 使用背景模式啟動，不需要一直停留在原本的 PowerShell 視窗。

### 步驟 4：確認啟動結果

啟動完成後，應該會看到固定公開網址：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/
```

筆電本機網址：

```text
http://127.0.0.1:8000/
```

接著使用筆電瀏覽器開啟本機網址，確認首頁正常顯示。

## 五、確認公開網站正常

### 步驟 1：確認公開首頁

在手機或其他裝置的瀏覽器輸入：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/
```

確認系統首頁正常顯示。

### 步驟 2：確認公開後端

開啟：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/api/health
```

確認能取得正常 JSON 回應。

### 步驟 3：確認公開 AI 狀態

開啟：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/api/ollama/status
```

確認 Ollama 與模型狀態正常。

### 步驟 4：用手機測試外部連線

1. 拿出手機。
2. 關閉手機 Wi-Fi。
3. 使用行動網路。
4. 開啟 Chrome、Safari 或其他瀏覽器。
5. 輸入固定公開網址。
6. 確認系統首頁正常顯示。

如果手機可以正常開啟，就代表公開網站已經能從外部網路連線。

## 六、正式報告時如何展示

建議按照以下順序：

1. 使用筆電開啟系統首頁。
2. 介紹 PDF 上傳規格及原文封閉式分析原則。
3. 載入預先準備好的示範報告。
4. 展示雙語報告、原文引句及實體頁碼。
5. 展示互動式雙語心智圖。
6. 展示 PDF 與 PNG 匯出。
7. 使用手機開啟固定公開網址，展示外部網路也能使用。

### 示範模式與即時分析

| 項目 | 示範展示模式 | 即時 AI 分析 |
|---|---|---|
| 使用資料 | 預先準備的 `demo_report.json` | 使用者上傳的 PDF |
| 是否呼叫 AI | 否 | 是 |
| 是否需要 AI 推論 | 不需要 | 需要 Ollama |
| 主要用途 | 快速展示系統成果 | 展示實際分析能力 |

**提醒：** 示範模式使用預先準備的資料，不代表剛剛即時分析了一篇論文。若要展示 AI 即時分析能力，請使用即時分析功能。

## 七、常見問題與故障排除

### 1. Ollama 無法執行

確認 Ollama 已安裝並啟動，再執行：

```powershell
ollama list
```

如果仍然無法執行，先排除 Ollama 啟動問題。

### 2. 找不到 Qwen 模型

執行：

```powershell
ollama list
```

如果真的沒有 `qwen3.5:4b`，才執行：

```powershell
ollama pull qwen3.5:4b
```

等待下載完成後，再次確認模型清單。

### 3. FastAPI 無法啟動

確認專案位置：

```powershell
cd "C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"
```

確認虛擬環境：

```powershell
Test-Path ".\.venv\Scripts\python.exe"
```

如果結果為 `True`，再執行：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

如果出現錯誤，請保留錯誤訊息，不要自行刪除或修改專案檔案。

### 4. 出現 8000 埠已被使用

如果出現：

```text
Address already in use
```

代表 8000 埠可能已有網站服務正在執行。

先不要重複啟動第二個網站伺服器。

輸入：

```powershell
Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing
```

如果取得 HTTP 200，代表原本的網站可能已經正常運作。

### 5. Tailscale Funnel 無法啟動

確認 Tailscale：

```powershell
tailscale status
```

查看 Funnel 狀態：

```powershell
tailscale funnel status
```

如果 Funnel 尚未啟動，再執行：

```powershell
tailscale funnel --bg 8000
```

如果要求授權，請依照畫面提供的網址完成授權。

### 6. 筆電可以開啟，手機卻無法開啟

依序確認：

1. 筆電是否仍連接網際網路。
2. FastAPI 是否仍在執行。
3. Tailscale 是否仍然連線。
4. Funnel 是否仍然啟動。
5. 是否使用正確的固定公開網址。

在筆電 PowerShell 執行：

```powershell
curl.exe -i https://laptop-3ljkbob2.tail22f757.ts.net/
```

如果顯示：

```text
HTTP/1.1 200 OK
```

代表公開網址目前可以正常回應。

### 7. 網站可以開啟，但 AI 分析失敗

開啟：

```text
http://127.0.0.1:8000/api/ollama/status
```

確認 Ollama 與模型是否正常。

示範模式正常不代表即時 AI 分析一定正常，兩項功能需要分別確認。

## 八、展示結束後如何關閉服務

### 步驟 1：停止公開網址

在 PowerShell 輸入：

```powershell
tailscale funnel --https=443 off
```

停止公開 Funnel 服務。

### 步驟 2：停止 FastAPI

找到執行 Uvicorn 的 PowerShell 視窗，按下：

```text
Ctrl + C
```

等待網站服務停止。

### 步驟 3：停止 Ollama

如果 Ollama 是本次另外開啟的前景程序，可以在該視窗按下：

```text
Ctrl + C
```

如果 Ollama 原本就在 Windows 背景執行，不需要強制關閉。

### 步驟 4：關閉 PowerShell

確認不再需要執行的服務已經停止後，就可以關閉相關視窗。

## 九、關於一鍵啟動與服務視窗

一鍵啟動指令會自動確認並啟動 Ollama、FastAPI 與 Tailscale Funnel，但三項服務的執行方式並不完全相同：

- Tailscale Funnel 使用 `--bg` 啟動後，會在背景運作。
- FastAPI 會在另外開啟的 PowerShell 視窗中執行。
- Ollama 如果原本已由 Windows 背景服務執行，就會直接使用；如果沒有，啟動程序會嘗試另外開啟 Ollama 服務。

因此，**一鍵啟動不代表可以直接關閉所有 PowerShell 視窗**。展示期間請保持 FastAPI 服務正常運作。

## 十、上台報告前最後檢查清單

### 筆電與網路

- [ ] 筆電已接上電源。
- [ ] 筆電已連接穩定網路。
- [ ] 筆電不會自動進入睡眠或休眠。
- [ ] Tailscale 已登入並連線。

### AI 模型

- [ ] Ollama 已經啟動。
- [ ] `qwen3.5:4b` 已經安裝。
- [ ] Ollama API 可以正常回應。

### 網站服務

- [ ] FastAPI 已經啟動。
- [ ] 本機首頁可以正常開啟。
- [ ] `/api/health` 可以正常回應。
- [ ] `/api/ollama/status` 顯示模型狀態正常。

### 公開連線

- [ ] Tailscale Funnel 已經啟動。
- [ ] 固定公開網址可以正常開啟。
- [ ] 手機關閉 Wi-Fi 後仍能開啟網站。

### 功能展示

- [ ] 示範模式可以正常載入。
- [ ] 即時 AI 分析功能可以正常使用。
- [ ] 雙語報告可以正常顯示。
- [ ] 心智圖可以正常顯示。
- [ ] PDF 匯出功能可以正常使用。
- [ ] PNG 匯出功能可以正常使用。

## 十一、重要限制與安全提醒

1. **筆電必須保持開機**：AI 模型與網站都在自己的筆電執行，筆電關機、睡眠或休眠時，網站無法繼續提供服務。
2. **網路必須保持連線**：筆電失去網際網路連線時，公開網址就無法正常使用。
3. **AI 模型需要運算資源**：即時分析會使用筆電的 CPU、GPU 與記憶體。
4. **固定網址仍有使用條件**：目前網址已完成設定及外網測試，但裝置、帳號或 Tailscale 設定變更時，需要重新確認。
5. **公開服務需要注意安全**：不要上傳個人隱私、機密文件或未經授權的資料。
6. **零 API 費用不代表沒有硬體及網路限制**：系統不需要購買 AI API 額度，但仍需要筆電、電力及網際網路。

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
| 公開網頁連線 | Tailscale Funnel |

---

## 專案目標

本專案希望透過本機 AI 模型、PDF 原文追溯與雙語結構化整理，降低學術文獻閱讀與研究整理的時間成本。

系統的核心並不是單純追求摘要速度，而是讓使用者能夠回到原始文獻，確認每一項重要論點的來源，並透過雙語報告及心智圖更有效率地掌握研究內容。

**AI Academic Literature Analyzer & Bilingual Mind Map Generator**
