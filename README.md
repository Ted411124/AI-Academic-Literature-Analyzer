# AI 學術文獻分析與雙語心智圖生成系統

## AI Academic Literature Analyzer & Bilingual Mind Map Generator

[![Python Version](https://img.shields.io/badge/Python-3.13%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Local Model](https://img.shields.io/badge/Ollama-qwen3.5%3A4b-purple.svg)](https://ollama.com/)
[![Target Cost](https://img.shields.io/badge/Target%20Cost-NT%240-orange.svg)]()

> 一套專為學術文獻閱讀與研究整理設計的輔助分析系統。以 **原文封閉式分析（Closed-Domain Grounded Analysis）** 為核心原則，要求 AI 僅根據使用者上傳的 PDF 擷取、整理、摘要及比較研究內容，不自行補充外部知識。分析結果全面整合 **PDF 實體頁碼、逐字原文引句與來源依據驗證機制**，並以原文語言及繁體中文呈現雙語報告與階層式互動心智圖。

**目前版本：v2.0 正式版（已完成本機 Ollama 即時分析、離線示範展示模式、雙語報告、Markmap 階層式心智圖與 PDF/PNG 匯出功能）。**

---

## 專案簡介 (Introduction)

閱讀外文學術文獻往往需要大量時間。尤其當研究者手上有多篇外文論文，卻必須在有限時間內判斷哪些文獻真正符合報告主題時，逐頁閱讀可能造成相當大的負擔。

一般通用型 AI 工具雖然能快速摘要，但也可能出現過度推論、補充原文未提及的資訊，以及遺失原文出處等問題。

本系統透過 PDF 文字擷取、結構化分析、雙層防幻覺來源驗證與雙語呈現，協助使用者更有效率地理解學術文獻。

### 核心設計理念

1. **原文封閉式分析**：AI 僅根據上傳的 PDF 執行內容擷取、摘要、整理、翻譯及主題相關性比較，不自行補充外部背景知識。原文未提及的資訊標示為 `【原文未提及】`，無法辨識的內容則標示為 `【無法辨識】`。
2. **實體頁碼追溯**：以 PDF 實際檔案頁碼（1、2、3……）作為來源定位依據，不將期刊印刷頁碼與 PDF 實體頁碼混淆。
3. **雙層來源依據與引註驗證機制**：每項重要論點皆對應原文引句及 PDF 實體頁碼，並透過後端驗證器 `analysis_validator.py` 逐字比對。若模型輸出未通過驗證，系統將攔截並回傳錯誤，避免無根據內容寫入報告。
4. **動態雙語適配**：
   - 英文論文：英文原文＋繁體中文。
   - 日文論文：日文＋繁體中文。
   - 簡體中文論文：簡體中文＋繁體中文。
   - 繁體中文論文：僅呈現繁體中文，避免重複欄位。
5. **確定性推論與專有名詞忠實原則**：本機推論參數鎖定 `temperature: 0.0` 與 `seed: 42` 降低輸出波動，並加入動態詞彙表與專有名詞標準音譯規則，降低地名與族群名稱誤譯風險。
6. **結構化報告與心智圖**：將全文概述、章節大綱、研究背景、研究目的、研究方法、核心論點、研究發現、研究結論及重要引句整理成雙語報告與三層階層式心智圖。
7. **零費用本機運行（NT$0）**：採用本機 Ollama（`qwen3.5:4b`）推論，無需綁定信用卡或支付 API 費用，同時內建靜態示範展示模式（Demo Mode）支援離線展示。

---

## 系統功能狀態 (System Status)

### 已完成 (Completed)

- [x] **正式需求規格書**：建立 `PROJECT_SPEC.md`。
- [x] **FastAPI 核心架構**：後端主程式 `app/main.py`、組態 `app/config.py` 與 Pydantic 嚴格資料模型 `app/models/schemas.py`。
- [x] **PDF 文字擷取與清理引擎**：使用 PyMuPDF（fitz）擷取數位原生 PDF，支援 1-based 實體頁碼、格式檢查、拒絕無文字掃描檔、`document_id` 隔離與 TTL 暫存清理。
- [x] **PDF 基本資料辨識與確認流程**：從前兩頁最多 8,000 字元辨識標題、作者、年份與語言，支援使用者確認、修改或略過。
- [x] **本機 Ollama 即時分析引擎**：整合 `qwen3.5:4b`（`app/services/ollama_service.py`），支援長文分段萃取、逐字引句復原、動態詞彙表與雙語報告組裝。
- [x] **雙層防幻覺驗證與原子存檔**：保存前透過 `analysis_validator.py` 核對每一筆 `EvidenceRef` 與實體頁碼，並以原子寫入（`.tmp` + `os.replace`）防止檔案損毀。
- [x] **完整雙語報告與 Markmap 心智圖**：網頁端完整呈現雙語對照報告、黃底原文證據框與可互動三層雙語心智圖。
- [x] **PDF 與 PNG 匯出**：支援瀏覽器「另存為 PDF」（向量可搜尋文字）與心智圖 PNG 圖片匯出下載。
- [x] **離線示範展示模式（Demo Mode）**：內建預先審核完成的靜態示範報告 `demo_report.json`，前端與匯出檔案均明確標示為「示範展示模式」，不消耗 AI 運算資源。
- [x] **自動化測試套件**：共 199 項 pytest 測試（198 passed, 1 expected xfail baseline）。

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
| `GET` | `/api/demo/report` | 載入預審靜態示範報告（不呼叫 AI） | 已實作 |
| `GET` | `/api/reports/{report_id}` | 取得已驗證保存的分析報告 | 已實作 |

---

## 本機啟動與手機瀏覽操作指南（上台前直接照做）

### 一鍵同時啟動全部服務（只貼這一段）

1. 先關掉電腦上所有舊的 PowerShell 視窗（避免連接埠衝突）。
2. 打開**一個**新的 Windows PowerShell 視窗，整段複製貼上以下指令並按 `Enter`（會自動同時開好本機 AI 模型、網頁伺服器與手機公開網址）：

```powershell
Start-Process powershell -ArgumentList '-NoExit','-Command','ollama serve'
Start-Process powershell -ArgumentList '-NoExit','-Command','cd "C:\Users\User\OneDrive\Desktop\AI學術文獻分析與雙語心智圖生成系統"; uvicorn app.main:app --host 0.0.0.0 --port 8000'
Start-Process powershell -ArgumentList '-NoExit','-Command','cloudflared tunnel --url [http://127.0.0.1:8000](http://127.0.0.1:8000)'
