# chm2md

[English](README.md) | **繁體中文**

[![授權條款：MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![平台：Windows](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

將 CATIA V5 Automation 說明檔（`.chm`）轉換成 Markdown，讓人、AI 助理與搜尋工具都能讀取。

> **您必須自備說明檔。** 本儲存庫只包含轉換程式，不包含 Dassault Systèmes 的文件。
> 請參閱[授權與著作權](#授權與著作權)。

## 目錄

- [為什麼需要這個專案](#為什麼需要這個專案)
- [功能特色](#功能特色)
- [系統需求](#系統需求)
- [安裝](#安裝)
- [使用方式](#使用方式)
- [輸出內容](#輸出內容)
- [支援的版本](#支援的版本)
- [疑難排解](#疑難排解)
- [開發](#開發)
- [參與貢獻](#參與貢獻)
- [授權與著作權](#授權與著作權)

## 為什麼需要這個專案

CATIA V5 Automation 參考文件是以編譯過的 HTML Help 格式提供，AI 助理與現代搜尋工具都無法讀取。
一般的轉換工具會遺失重要資訊：連結與繼承關係是由 JavaScript 產生的，物件關係圖則是用許多小圖片拼成的。

chm2md 了解這份說明檔的結構，因此從方法名稱就能查到它的語法、參數與範例，物件之間的關係也會以文字保留下來。

## 功能特色

- **API 參考：** 每個物件、集合或列舉各一頁，包含語法、參數、範例與繼承關係。
- **成員索引：** `members.tsv` 列出所有屬性與方法，方便以確切名稱查詢。
- **文字化的物件關係圖：** 將圖片拼成的關係圖轉成含連結的巢狀清單。
- **指南與範例：** 技術文章、使用案例、圖片，以及可直接執行的範例巨集。
- **適合用於 RAG：** 每個 Markdown 頁面開頭都有中繼資料，每個 API 成員都有自己的標題。
- **結果可重現：** 同一個檔案轉換兩次，輸出完全相同。

chm2md 不是通用的 CHM 轉換工具，也不包含向量嵌入（embedding）、向量資料庫或聊天機器人。

## 系統需求

- Windows，因為解壓縮時會使用系統內建的 `hh.exe`
- Python 3.11 或更新版本
- CATIA V5 Automation 說明檔 `V5Automation.chm`，取自您自己安裝的 CATIA V5

## 安裝

```powershell
git clone https://github.com/rsa80610/chm_to_markdown_CATIA_automation.git
cd chm_to_markdown_CATIA_automation
python -m venv .venv
.venv\Scripts\python -m pip install .
```

## 使用方式

```powershell
.venv\Scripts\python -m chm2md V5Automation-V5-6R2025.chm -o output
```

| 參數 | 說明 |
|---|---|
| `chm` | 要轉換的說明檔 |
| `-o`、`--output` | 要建立的輸出資料夾，必須是空的或尚未存在 |

轉換大約需要一分鐘。完成後請開啟 `output/INDEX.md`，裡面說明了如何查詢資料。

請如上例，在檔名中標明版本。輸出內容的版本標示取自檔名；只有已驗證的檔案例外，程式會依內容辨識它。

## 輸出內容

```text
output/
├── INDEX.md                        查詢說明；列出所有型別、指南與範例
├── members.tsv                     每個屬性或方法一列
├── api/<Framework>/<Object>.md     API 參考
├── guides/<Section>/<Page>.md      文章、使用案例、物件關係圖、設定與版本新增內容
└── samples/<Section>/              範例巨集
```

轉換後的文件內容維持英文原文，不會翻譯。API 頁面如下所示（虛構範例）：

````markdown
---
object: Box
kind: object
framework: DemoInterfaces
inherits: [Shape, AnyObject]
release: V5-6R2025
source: generated/interfaces/DemoInterfaces/interface_Box_1.htm
---

# Box (Object)

## Methods

### SetSize

```vb
Sub SetSize(double iLength)
```

Sets the size of the box.

**Parameters:**
- `iLength`: The length in millimetres.
````

參數維持說明檔中的順序：先型別，後名稱。

## 支援的版本

| 版本 | 狀態 | 結果 |
|---|---|---|
| V5-6R2025 | ✅ 已驗證 | 可轉換：1,505 個 API 型別、10,363 個成員、516 篇指南。已納入自動化測試 |
| V5-6R2022 | 🟡 可用，但會顯示警告 | 可轉換：1,501 個 API 型別、10,350 個成員、510 篇指南。已單次執行相同的內容檢查並全數通過 |
| V5-6R2017 | ❌ 不支援 | 顯示錯誤並停止，不會寫出任何檔案。API 頁面採用較舊的結構 |
| V5R19 | ❌ 不支援 | 顯示錯誤並停止，不會寫出任何檔案。API 頁面採用較舊的結構 |
| 其他版本 | ⚪ 尚未嘗試 | 頁面結構相符時可轉換並顯示警告，否則顯示錯誤並停止 |

只有測試所用的那一份 V5-6R2025 檔案，轉換時不會出現「untested release」（未經測試的版本）警告。

V5-6R2025 的文件可能提到舊版 CATIA 沒有的成員。與上述較舊的說明檔相比，它也少了約 57 個成員與 2 個物件型別。

## 疑難排解

程式訊息以英文顯示。

| 訊息 | 處理方式 |
|---|---|
| `output folder is not empty` | 輸出資料夾不是空的。請改用其他資料夾，或自行移除舊的輸出；chm2md 不會覆寫任何檔案 |
| `is an untested release` | 此版本未經測試。轉換會繼續進行，但使用前請先檢查結果 |
| `has an unsupported page layout` | 不支援此頁面結構。請改用較新版本的說明檔 |
| `hh.exe not found` | 找不到 `hh.exe`。請在 Windows 上執行 chm2md |
| `no text known for diagram picture` | 關係圖中有 chm2md 不認得的圖片。請建立 issue 並附上該訊息 |

## 開發

```powershell
.venv\Scripts\python -m pip install -e .[test]
.venv\Scripts\python -m pytest -n 4
```

使用虛構頁面的測試在任何環境都能執行。使用真實說明檔的測試需要幾分鐘，找不到檔案時會自動略過。
若要執行這些測試，請將 `V5Automation-<release>.chm` 放在儲存庫的上一層資料夾，或將環境變數
`CATIA_CHM_DIR` 設為存放這些檔案的資料夾。完整測試會用到 `V5R19`、`V5-6R2017`、`V5-6R2022`
與 `V5-6R2025`。

| 模組 | 用途 |
|---|---|
| `extract.py` | 解開 CHM 並檢查版本 |
| `api_parser.py` | 將 API 頁面讀取成 Python 物件 |
| `api_markdown.py` | 寫出 API 頁面與 `members.tsv` |
| `guides.py`、`object_tree.py` | 轉換指南、範例與物件關係圖 |
| `index.py`、`__main__.py` | 寫出 `INDEX.md` 並提供命令列介面 |

設計理由請參閱[設計文件](docs/superpowers/specs/2026-12-24-chm-to-markdown-design.md)（英文）。

## 參與貢獻

歡迎回報問題與提交 pull request。若是較大的變更，請先建立 issue 討論。

**回報問題：** 請提供 CATIA 版本、執行的指令、完整的錯誤訊息，以及有問題的頁面名稱。請勿附上說明檔或轉換後的頁面。

**提交 pull request：**

1. Fork 本儲存庫並建立分支。
2. 新增一個在您修改之前會失敗的測試。
3. 完成修改並執行測試。
4. 在 pull request 中說明修改內容，以及使用真實說明檔的測試是已執行還是被略過。

修改 README 時，請同時更新 `README.md` 與 `README.zh-TW.md`；若只能更新其中一份，請在 pull request 中註明。

**切勿提交 Dassault Systèmes 的內容**，包括說明檔、轉換後的輸出，或從中複製的文字。測試頁面必須是虛構的。

提交貢獻即表示您同意以 MIT 授權條款授權您的貢獻。

## 授權與著作權

本轉換程式以 [MIT 授權條款](LICENSE)釋出。

該授權**不**涵蓋說明檔或任何由其轉換而來的內容。這些內容的著作權仍屬 Dassault Systèmes 所有，
使用方式須依您與該公司的合約規定。未經許可，請勿公開轉換後的內容。

本專案為獨立專案，與 Dassault Systèmes 無任何關係，亦未獲其認可。CATIA 是 Dassault Systèmes 或其子公司的商標。

若本中文版與英文版有出入，以[英文版](README.md)為準。
