# 本機啟動與公開網頁操作指南

**本章節是上台報告前的實際操作手冊。請按照順序操作，即可讓自己的筆電啟動 AI 模型、網站及公開連線。**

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

<badge color="success">目前已完成設定及外網測試</badge>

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
- [ ] `qwen3.5:4b` 模型已經下載。
- [ ] Tailscale 已經安裝並登入。
- [ ] Tailscale Funnel 已經完成公開授權。
- [ ] 專案資料夾及 `.venv` 虛擬環境仍然存在。

目前專案位置：

```text
C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統
```

## 四、第一步：啟動 Ollama AI 模型

Ollama 負責執行本機 AI 模型。沒有正常運作的 Ollama，即時 AI 文獻分析就無法執行。

### 步驟 1：開啟 Ollama

1. 按下 Windows 鍵。
2. 搜尋 `Ollama`。
3. 如果 Ollama 尚未執行，從開始功能表開啟 Ollama。
4. 等待 Ollama 啟動。

如果 Ollama 已經在 Windows 背景執行，就不需要重複開啟。

### 步驟 2：確認模型存在

1. 按下 Windows 鍵。
2. 搜尋 `PowerShell`。
3. 開啟 Windows PowerShell。
4. 輸入：

```powershell
ollama list
```

5. 按下 Enter。

確認清單中有：

```text
qwen3.5:4b
```

如果有看到，代表模型已經安裝。

### 步驟 3：確認 Ollama 正常運作

輸入：

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

如果能取得模型清單，代表 Ollama API 可以正常回應。

**完成標準：** 找得到 `qwen3.5:4b`，而且 Ollama API 可以正常回應。

## 五、第二步：啟動 FastAPI 網站

### 步驟 1：開啟另一個 PowerShell 視窗

保留剛才的視窗，再開啟一個新的 Windows PowerShell。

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

### 步驟 4：確認網站啟動成功

如果成功，PowerShell 會顯示類似：

```text
Uvicorn running on http://127.0.0.1:8000
```

這代表網站已經開始運作。

**注意：** 這個 PowerShell 視窗必須保持開啟，不要按下 `Ctrl + C`，也不要直接關閉。

### 步驟 5：測試本機網站

在筆電瀏覽器輸入：

```text
http://127.0.0.1:8000/
```

如果看到系統首頁，就代表 FastAPI 已正常啟動。

## 六、第三步：啟動 Tailscale Funnel 公開網址

### 步驟 1：開啟第三個 PowerShell 視窗

保留 Ollama 與 FastAPI 的服務，再開啟一個新的 Windows PowerShell。

### 步驟 2：確認 Tailscale 已連線

輸入：

```powershell
tailscale status
```

按下 Enter。

確認自己的筆電裝置處於 Connected 狀態。

### 步驟 3：啟動公開網址

輸入：

```powershell
tailscale funnel --bg 8000
```

按下 Enter。

成功時，應該會看到：

```text
Available on the internet:

https://laptop-3ljkbob2.tail22f757.ts.net/
|-- proxy http://127.0.0.1:8000

Funnel started and running in the background.
```

這代表公開 HTTPS 網址已經連接到筆電上的 FastAPI 網站。

**注意：** 目前已經完成公開授權，正常情況下不需要再次授權。如果出現授權要求，請依照畫面提供的網址完成授權。

## 七、第四步：確認公開網站正常

### 步驟 1：確認本機網站

開啟：

```text
http://127.0.0.1:8000/
```

確認首頁正常顯示。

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

### 步驟 4：用手機測試

1. 拿出手機。
2. 關閉手機 Wi-Fi。
3. 使用行動網路。
4. 開啟 Chrome、Safari 或其他瀏覽器。
5. 輸入：

```text
https://laptop-3ljkbob2.tail22f757.ts.net/
```

6. 確認系統首頁正常顯示。

如果手機可以正常開啟，就代表公開網站已經能從外部網路連線。

## 八、正式報告時如何展示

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

## 九、常見問題與故障排除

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

## 十、展示結束後如何關閉服務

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

## 十一、關於關閉所有 PowerShell 視窗

這點非常重要：

- Tailscale Funnel 使用 `--bg` 啟動後，會在背景運作，不依賴原本的 PowerShell 視窗。
- FastAPI 如果是在 PowerShell 前景執行，關閉該視窗通常會讓網站停止。
- Ollama 如果由 Windows 背景服務執行，通常不受 PowerShell 視窗關閉影響。
- 如果 Ollama 是在 PowerShell 前景執行，關閉該視窗也可能停止 Ollama。

因此，**目前請不要直接關閉所有 PowerShell 視窗**。

未來若要做到開機後只需雙擊一個啟動檔，就必須另外建立並測試 Windows 啟動腳本，確認三項服務都能依序正常啟動。

## 十二、上台報告前最後檢查清單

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

## 十三、重要限制與安全提醒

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
