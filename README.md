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

- [ ] 評估符合零預算需求之雲端部署方案。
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

**本章節是上台報告前的實際操作手冊。請按照順序操作，即可讓自己的筆電啟動 AI 模型、網站及公開連線。**

本指南依照目前已設定完成的 Windows 筆電環境撰寫。

## 一、先了解網站如何運作

本系統不是架設在雲端主機上，而是由自己的筆電負責執行。

啟動時會使用三項服務：

1. **Ollama**：在筆電上執行 `qwen3.5:4b` AI 模型。
2. **FastAPI**：啟動學術文獻分析系統網頁。
3. **Tailscale Funnel**：將筆電上的網站公開到網際網路，讓教師能透過自己的手機或電腦瀏覽器開啟。

三者的關係如下：

```text
自己的 Windows 筆電
│
├── Ollama
│   └── qwen3.5:4b
│       └── 負責 AI 文獻分析
│
├── FastAPI
│   └── http://127.0.0.1:8000
│       └── 負責執行網站
│
└── Tailscale Funnel
    └── 公開 HTTPS 網址
        └── 讓教師從外部網路開啟網站
```

**重要：** 網站雖然有公開網址，但真正負責分析 PDF 的 AI 模型仍然在自己的筆電上執行。因此，筆電必須保持開機、連接網路，而且不能進入睡眠或休眠狀態。

教師不需要安裝 Python、Ollama 或 Tailscale，也不需要加入自己的 Tailscale 網路，只需要使用瀏覽器。

---

## 二、正式啟動前的準備

每次準備展示前，請先確認：

- 筆電已經開機。
- 筆電已經連接網際網路。
- 筆電已接上電源，避免展示過程中電量不足。
- Windows 沒有進入睡眠或休眠。
- Ollama 已經安裝。
- `qwen3.5:4b` 模型已經下載。
- Tailscale 已經安裝並登入。
- Tailscale Funnel 已經完成公開授權。
- 專案資料夾及 `.venv` 虛擬環境仍然存在。

本指南不需要重新安裝專案，也不需要重新下載 AI 模型。

### 目前專案位置

```text
C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統
```

### 目前固定公開網址

```text
https://laptop-3ljkbob2.tail22f757.ts.net/
```

這是目前已經成功建立並經過手機行動網路測試的 Tailscale Funnel 網址。

Tailscale Funnel 使用固定的裝置名稱及 tailnet 網域。若日後更換裝置、帳號或 Tailscale 設定，網址仍可能需要重新確認。

---

## 三、第一步：啟動 Ollama AI 模型

Ollama 負責執行本機 AI 模型。沒有正常運作的 Ollama，即時 AI 文獻分析就無法執行。

### 步驟 1：開啟 Ollama

1. 按下 Windows 鍵。
2. 在搜尋欄輸入 `Ollama`。
3. 如果 Ollama 尚未執行，請從開始功能表開啟 Ollama。
4. 等待 Ollama 啟動。

如果 Ollama 已經在 Windows 背景執行，就不需要重複開啟。

### 步驟 2：確認 AI 模型

1. 按下 Windows 鍵。
2. 搜尋 `PowerShell`。
3. 開啟 Windows PowerShell。
4. 複製以下指令：

```powershell
ollama list
```

5. 按下 Enter。

請確認畫面中有：

```text
qwen3.5:4b
```

如果有看到，代表模型已經安裝。

如果沒有看到，先不要繼續啟動網站，必須先確認模型是否存在及安裝狀態。

### 步驟 3：確認 Ollama 可以正常回應

在 PowerShell 輸入：

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

如果能夠取得模型清單，代表 Ollama API 已經可以回應。

也可以使用瀏覽器開啟：

```text
http://127.0.0.1:11434
```

但這個網址是本機 AI 服務，不是給教師使用的網站首頁。

**完成標準：** `ollama list` 能看到 `qwen3.5:4b`，而且 Ollama API 可以正常回應。

---

## 四、第二步：啟動 FastAPI 網站

接下來要啟動真正的網站服務。

### 步驟 1：開啟另一個 PowerShell 視窗

請保留剛才的視窗，再開啟一個新的 Windows PowerShell。

### 步驟 2：進入專案資料夾

複製以下指令：

```powershell
cd "C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"
```

按下 Enter。

### 步驟 3：啟動網站

複製以下指令：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

按下 Enter。

### 步驟 4：確認網站已經啟動

如果成功，PowerShell 會顯示類似以下訊息：

```text
Uvicorn running on http://127.0.0.1:8000
```

這代表 FastAPI 網站已經開始運作。

**注意：** 這個 PowerShell 視窗必須保持開啟。不要按下 `Ctrl + C`，也不要直接關閉視窗，否則網站服務可能停止。

### 步驟 5：在筆電測試網站

開啟筆電上的 Chrome，輸入：

```text
http://127.0.0.1:8000/
```

如果看到 AI 學術文獻分析與雙語心智圖生成系統首頁，就代表 FastAPI 已經正常啟動。

也可以開啟：

```text
http://127.0.0.1:8000/docs
```

查看 FastAPI API 文件。

---

## 五、第三步：啟動 Tailscale Funnel 公開網址

FastAPI 目前只在自己的筆電上提供網站服務。

接下來要透過 Tailscale Funnel，讓外部網路也能連線。

### 步驟 1：開啟第三個 PowerShell 視窗

保留 Ollama 與 FastAPI 的服務，再開啟一個新的 Windows PowerShell。

### 步驟 2：確認 Tailscale 已經登入

輸入：

```powershell
tailscale status
```

按下 Enter。

如果能看到自己的筆電裝置資訊，且裝置處於 Connected 狀態，代表 Tailscale 已正常連線。

### 步驟 3：啟動公開網址

輸入：

```powershell
tailscale funnel --bg 8000
```

按下 Enter。

如果成功，應該會看到類似以下訊息：

```text
Available on the internet:

https://laptop-3ljkbob2.tail22f757.ts.net/
|-- proxy http://127.0.0.1:8000

Funnel started and running in the background.
```

這代表 Tailscale Funnel 已經把公開 HTTPS 網址連接到筆電上的 FastAPI 網站。

**注意：** 目前已完成 Funnel 公開授權，因此正常情況下不需要再次授權。如果出現要求授權的網址，請先完成 Tailscale 網頁上的授權程序。

---

## 六、第四步：確認公開網站可以使用

完成前三個步驟後，請依照以下順序確認。

### 步驟 1：確認 FastAPI

在筆電瀏覽器開啟：

```text
http://127.0.0.1:8000/
```

確認首頁正常顯示。

### 步驟 2：確認後端健康狀態

開啟：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/api/health
```

如果能看到正常的 JSON 回應，代表公開網址可以連接 FastAPI。

### 步驟 3：確認 Ollama 模型狀態

開啟：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/api/ollama/status
```

確認本機 AI 模型狀態正常。

### 步驟 4：確認手機能夠連線

1. 拿出手機。
2. 關閉手機 Wi-Fi。
3. 使用手機行動網路。
4. 開啟手機瀏覽器。
5. 輸入：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/
```

6. 確認系統首頁正常顯示。

如果手機可以正常開啟首頁，就代表公開網站已經能從外部網路連線。

---

## 七、第五步：上台報告時如何展示

網站正常啟動後，可以依照以下順序展示。

### 1. 展示系統首頁

向教師介紹：

- 系統的主要用途。
- 支援的 PDF 文件規格。
- 原文封閉式分析原則。
- PDF 實體頁碼與來源依據驗證機制。

### 2. 展示示範展示模式

選擇網頁上的示範論文載入功能。

示範模式會讀取預先準備好的 `demo_report.json`，不需要呼叫 Ollama 進行即時推論。

適合用來快速展示：

- 雙語學術分析報告。
- 原文引句與頁碼。
- 階層式心智圖。
- PDF 匯出。
- PNG 匯出。

### 3. 展示即時 AI 分析

如果要展示真正的 AI 文獻分析：

1. 選擇符合規格的數位原生 PDF。
2. 上傳 PDF。
3. 等待系統擷取原文。
4. 確認或略過文章基本資料。
5. 選擇一般文獻分析或主題導向分析。
6. 按下開始 AI 文獻分析。
7. 等待 Qwen 3.5 4B 完成分析。
8. 查看雙語報告與互動式心智圖。

即時分析會使用筆電的運算資源，因此處理時間會受到 PDF 頁數、文字量及電腦效能影響。

### 4. 展示手機遠端操作

可以使用手機開啟相同的公開網址，展示系統不只可以在筆電使用，也能透過外部網路瀏覽。

---

## 八、常見問題與故障排除

### 情況 1：`ollama list` 無法執行

可能原因：

- Ollama 尚未安裝。
- Ollama 尚未啟動。
- Windows 找不到 Ollama 指令。

處理方式：

1. 確認 Ollama 已經安裝。
2. 從 Windows 開始功能表開啟 Ollama。
3. 重新開啟 PowerShell。
4. 再執行：

```powershell
ollama list
```

如果仍然無法執行，先確認 Ollama 是否正常安裝，不要繼續啟動網站。

### 情況 2：找不到 `qwen3.5:4b`

在 PowerShell 輸入：

```powershell
ollama list
```

確認模型是否存在。

如果模型確實不存在，才需要重新下載：

```powershell
ollama pull qwen3.5:4b
```

模型下載完成後，再次執行 `ollama list` 確認。

這個下載步驟需要網路，也可能花費較長時間，因此建議在正式報告前先確認模型已經存在。

### 情況 3：FastAPI 無法啟動

先確認目前 PowerShell 的位置是否正確。

輸入：

```powershell
cd "C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"
```

接著確認：

```powershell
Test-Path ".\.venv\Scripts\python.exe"
```

如果結果是：

```text
True
```

代表虛擬環境中的 Python 執行檔存在。

接著重新執行：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

如果出現錯誤，請先保留錯誤訊息，不要自行刪除或修改專案檔案。

### 情況 4：出現 8000 埠已被使用

如果出現類似：

```text
Address already in use
```

代表 8000 埠可能已經有另一個 FastAPI 服務正在運作。

先不要重複啟動第二個網站伺服器。

可以在 PowerShell 輸入：

```powershell
Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing
```

如果能取得 HTTP 200 回應，代表原本的網站可能已經在運作。

### 情況 5：Tailscale Funnel 無法啟動

先輸入：

```powershell
tailscale status
```

確認 Tailscale 是否已連線。

接著輸入：

```powershell
tailscale funnel status
```

確認 Funnel 設定。

如果顯示沒有 Serve 設定，或公開連線尚未啟動，再執行：

```powershell
tailscale funnel --bg 8000
```

如果要求授權，請依照畫面提供的 Tailscale 網頁完成授權。

### 情況 6：筆電能開啟網站，但手機無法開啟

依序確認：

1. 筆電是否仍然連接網際網路。
2. FastAPI 是否仍在執行。
3. Tailscale 是否仍然連線。
4. Funnel 是否仍然開啟。
5. 公開網址是否正確。

也可以在筆電 PowerShell 執行：

```powershell
curl.exe -i https://laptop-3ljkbob2.tail22f757.ts.net/
```

如果出現：

```text
HTTP/1.1 200 OK
```

代表公開網址目前可以正常回應。

### 情況 7：網站可以開啟，但 AI 分析失敗

請先確認：

```text
http://127.0.0.1:8000/api/ollama/status
```

如果 Ollama 或模型沒有正常運作，請先排除本機 AI 服務問題。

如果示範模式正常，但即時分析失敗，不能因此認定整個網站都正常；即時分析仍需要另外確認 Ollama、模型及分析流程。

---

## 九、展示結束後如何關閉服務

展示結束後，可以依照以下順序停止服務。

### 1. 停止公開網址

在執行 Tailscale Funnel 的 PowerShell 輸入：

```powershell
tailscale funnel --https=443 off
```

這會停止目前的 Funnel 公開服務。

### 2. 停止 FastAPI

找到執行 Uvicorn 的 PowerShell 視窗。

按下：

```text
Ctrl + C
```

等待網站服務停止。

### 3. 停止 Ollama

如果 Ollama 是由本次展示另外開啟的 PowerShell 前景程序，可以在該視窗按下：

```text
Ctrl + C
```

如果 Ollama 原本是由 Windows 背景服務執行，就不需要為了結束展示而強制關閉它。

### 4. 關閉 PowerShell

確認不再需要執行的服務已經停止後，就可以關閉相關 PowerShell 視窗。

---

## 十、關於關閉所有 PowerShell 視窗

這是正式展示前非常重要的一項注意事項。

**Tailscale Funnel 使用 `--bg` 啟動後，可以在背景繼續運作；但 FastAPI 如果是在 PowerShell 前景執行，關閉該視窗通常就會停止網站。**

因此：

- 不要把「關閉所有 PowerShell 視窗」當成網站已經停止或仍然運作的判斷方式。
- 不要在展示期間關閉執行 Uvicorn 的視窗。
- 不要在展示期間關閉或停止 Ollama 服務。
- 筆電進入睡眠、休眠或關機後，網站就無法繼續提供服務。

目前這份指南採用逐項啟動的方式，尚未將所有服務整合成單一啟動檔。

未來若要做到每次開機只需雙擊一個檔案，就必須另外建立並測試 Windows 啟動腳本，確認 Ollama、FastAPI 與 Tailscale 都能依序正常啟動。

---

## 十一、上台報告前最後檢查清單

建議正式報告前至少提前 10～15 分鐘完成以下檢查。

### 電腦與網路

- [ ] 筆電已接上電源。
- [ ] 筆電已連接穩定的網際網路。
- [ ] 筆電不會自動進入睡眠或休眠。
- [ ] Tailscale 已經登入並連線。

### AI 模型

- [ ] Ollama 已經正常啟動。
- [ ] `qwen3.5:4b` 已經安裝。
- [ ] Ollama API 可以正常回應。

### 網站服務

- [ ] FastAPI 已經啟動。
- [ ] `http://127.0.0.1:8000/` 可以正常開啟。
- [ ] `/api/health` 可以正常回應。
- [ ] `/api/ollama/status` 顯示模型狀態正常。

### 公開連線

- [ ] Tailscale Funnel 已經啟動。
- [ ] 固定公開網址可以正常開啟。
- [ ] 手機關閉 Wi-Fi 後仍能開啟公開網址。

### 功能展示

- [ ] 示範展示模式可以正常載入。
- [ ] 即時 AI 分析功能可以正常使用。
- [ ] 雙語報告可以正常顯示。
- [ ] 心智圖可以正常顯示。
- [ ] PDF 匯出功能可以正常使用。
- [ ] PNG 匯出功能可以正常使用。

---

## 十二、重要限制與安全提醒

1. **筆電必須保持開機**：本系統的 AI 模型與網站都在自己的筆電上執行。筆電關機、睡眠或休眠時，外部使用者就無法正常使用網站。

2. **網路必須保持連線**：筆電失去網際網路連線時，公開網址就無法正常提供服務。

3. **本機 AI 模型需要運算資源**：即時分析會使用筆電的 CPU、GPU、記憶體等資源，分析速度可能因文件大小與電腦負載而有所不同。

4. **公開網址不代表永久保證可用**：Tailscale Funnel 提供公開 HTTPS 連線，但服務仍可能受到網路、帳號、裝置狀態及服務政策影響。

5. **注意公開服務安全**：公開網址可能讓其他人連線，因此不應上傳個人隱私、機密文件或未經授權的資料。正式長期使用前，仍應檢查上傳、報告存取及 API 的權限保護。

6. **零 API 費用不代表沒有硬體及網路限制**：本系統使用本機模型，不需要購買 AI API 額度，但仍需要自己的筆電、電力及網際網路。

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
