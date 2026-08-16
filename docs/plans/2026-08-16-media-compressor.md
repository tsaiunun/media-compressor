# Media Compressor 實作計畫

> **For Hermes:** 使用 subagent-driven-development skill 逐 task 實作此計畫。

**Goal:** 打造一個 Windows 10 的 PySide6 GUI 媒體壓縮工具：拖入資料夾即抓取全部檔案，圖片用 16 路 CPU 並行壓縮、影片用 ffmpeg NVENC 硬體加速並行壓縮，壓縮後原地替換檔案（可選備份）。

**Architecture:** PySide6 GUI 層 + QThread/ThreadPoolExecutor 工作層 + ffmpeg 子程序（影片）+ Pillow（圖片）。檔案掃描用副檔名分類，影片用 ffprobe 驗證。所有壓縮結果先寫到同目錄暫存檔，再用 os.replace 原子替換，避免中斷壞檔。

**Tech Stack:** Python 3.10+ / PySide6 / Pillow / ffmpeg（外部，從 PATH 抓取）/ Windows 10 / RTX 4070 Ti Super（NVENC AV1 支援）

**環境事實（已確認）：**
- 目標機器：Windows 10，RTX 4070 Ti Super（40 系列，NVENC 支援 AV1 硬編）
- 消費級 GeForce NVENC 並行 session 上限 = 8，甜點 = 3-5
- 圖片無 CUDA 方案（nvJPEG 已砍），走 16 路 CPU 並行
- ffmpeg 從 PATH 抓取，抓不到 → 彈窗讓用戶自己裝
- 本機（Linux）開發，完成後打包給 Windows 用

---

## 檔案結構

```
media_compressor/
├── main.py                     # 入口：QApplication + MainWindow
├── requirements.txt            # PySide6, Pillow
├── build_windows.ps1           # Windows 打包腳本（PyInstaller）
├── docs/plans/2026-08-16-media-compressor.md   # 本檔
├── src/
│   ├── __init__.py
│   ├── app.py                  # create_app() -> QApplication
│   ├── models.py               # FileItem / Settings / 常數（CRF 表、副檔名表）
│   ├── ffmpeg_util.py          # find_ffmpeg / probe / build_video_cmd
│   ├── scanner.py              # 遞迴掃描 + 分類
│   ├── image_worker.py         # Pillow 圖片壓縮（純函式，可單測）
│   ├── video_worker.py         # ffmpeg 影片壓縮（純函式，可單測）
│   ├── backup.py               # 備份邏輯
│   ├── replace.py              # 原子替換邏輯
│   ├── pipeline.py             # 編排：並行池、進度、失敗收集
│   ├── gui/
│   │   ├── __init__.py
│   │   ├── main_window.py      # 主視窗 + 拖放
│   │   ├── file_table.py       # 檔案清單 QTableWidget
│   │   ├── settings_panel.py   # 設定區（下拉/滑桿/開關）
│   │   └── log_view.py         # log 視窗
│   └── utils/
│       ├── __init__.py
│       └── fmt.py              # 格式偵測、大小格式化
└── tests/
    ├── test_models.py
    ├── test_ffmpeg_util.py
    ├── test_scanner.py
    ├── test_image_worker.py
    ├── test_video_worker.py
    ├── test_backup.py
    └── test_replace.py
```

**設計原則：**
- 核心邏輯（scanner / image_worker / video_worker / backup / replace）全是純函式，不依賴 PySide6，可獨立單測。
- GUI 只負責：收設定 → 丟給 pipeline → 顯示進度/log。
- 所有 ffmpeg 參數集中在 models.py 的常數表，改品質只改一個地方。

---

## 關鍵技術決策

### 1. ffmpeg 偵測
```python
import shutil
def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")
```
抓不到 → `QMessageBox.critical` 彈窗：「找不到 ffmpeg，請安裝後加入 PATH」。

### 2. 影片 NVENC 指令（constant quality）
```
ffmpeg -y -hwaccel cuda -hwaccel_output_format cuda \
  -i INPUT \
  -c:v h264_nvenc -rc vbr -cq {crf} -b:v 0 -preset p4 \
  -c:a {audio} \
  -map 0:v:0 -map 0:a? \
  -movflags +faststart \
  OUTPUT
```
- `-hwaccel cuda`：GPU 解碼，餵給 NVENC 更快
- `-rc vbr -cq {crf} -b:v 0`：NVENC 的 CRF 等效（constant quality）
- 編碼器對照：
  - NVENC H.264 → `h264_nvenc`
  - NVENC HEVC → `hevc_nvenc`
  - NVENC AV1 → `av1_nvenc`
  - x264（CPU 備援）→ `libx264`（用 `-crf` 不用 `-cq`）
  - x265（CPU 備援）→ `libx265`（用 `-crf`）
  - SVT-AV1（CPU 備援）→ `libsvtav1`（用 `-crf`）
- 注意：NVENC 用 `-cq`，CPU 編碼器用 `-crf`，build_video_cmd 要分岔

### 3. 音訊策略
- 預設 `-c:a copy`（零損失、最快）
- 若目標容器不支援來源音訊編碼 → 自動改 `-c:a aac -b:a 192k`
- 容器支援表（models.py）：
  - mp4: aac, ac3, mp3, alac
  - mov: aac, ac3, mp3, alac
  - mkv: aac, ac3, opus, vorbis, flac, mp3
- 用 ffprobe 讀來源音訊編碼再決定

### 4. 圖片壓縮（Pillow）
- 輸出 png：`img.save(out, "PNG", optimize=True)`（無損重打包）
- 輸出 jpg：`img.save(out, "JPEG", quality=q, optimize=True)`（q=1-100，預設 85）
- 保持原樣：同格式同品質重存
- 16 路 `ThreadPoolExecutor`（Pillow 壓縮會放 GIL，真正並行）
- RGBA 轉 jpg 要先 flatten 到白底（避免 alpha 變黑）

### 5. 原子替換（防壞檔）
```python
def atomic_replace(src_tmp: Path, dest: Path):
    # 同目錄暫存 → os.replace 原子操作
    os.replace(src_tmp, dest)
```
- 容器不變：暫存檔寫完 → `os.replace(tmp, 原檔)`
- 容器改變：暫存檔寫完 → `os.replace(tmp, 新副檔名檔)` → 刪原檔（或備份）
- 壓縮失敗：暫存檔直接刪，原檔不動

### 6. 備份（開關，預設 ON）
- ON：覆蓋前把原檔 copy 到 `<folder>/__backup__/<相對路徑>`
- OFF：直接覆蓋
- 備份資料夾 `__backup__` 在掃描時自動排除

### 7. 並行
- 影片：預設 3 worker（1-8 可調），每個 worker 一個 ffmpeg 子程序
- 圖片：預設 16 worker（1-32 可調），ThreadPoolExecutor
- 影片與圖片可同時跑（兩池獨立）

### 8. 失敗處理
- 單檔 try/except，失敗標記紅色、繼續下一檔
- 結束時 log 汇总：成功 N 檔 / 失敗 M 檔 / 失敗清單

---

## 品質預設表（models.py）

```python
# 影片 CRF（NVENC 用 -cq，CPU 用 -crf）
QUALITY_PRESETS = {
    "high":     {"h264": 18, "hevc": 20, "av1": 25},
    "balanced": {"h264": 23, "hevc": 24, "av1": 30},
    "smallest": {"h264": 28, "hevc": 28, "av1": 35},
}

VIDEO_EXTS = {".mp4",".mov",".mkv",".avi",".webm",".m4v",".flv",
              ".wmv",".mpg",".mpeg",".ts",".m2ts",".3gp"}
IMAGE_EXTS = {".png",".jpg",".jpeg",".webp",".bmp",".tiff",".gif",".heic"}
```

---

## Tasks

> 每個 task 2-5 分鐘。TDD：先寫失敗測試 → 跑失敗 → 實作 → 跑通過 → commit。
> 核心邏輯（Task 1-9）純函式可單測；GUI（Task 10-14）手動驗證。

### Task 1: 專案骨架 + requirements
**Files:** Create `main.py`, `requirements.txt`, `src/__init__.py`, `src/utils/__init__.py`, `src/gui/__init__.py`, `tests/__init__.py`
**Step 1:** 建資料夾結構 + 空 `__init__.py`
**Step 2:** `requirements.txt` 寫 `PySide6>=6.5`、`Pillow>=10.0`
**Step 3:** `main.py` 先放 `print("media compressor")`
**Step 4:** `python3 main.py` → 印出字串
**Step 5:** `git init` + commit `chore: scaffold`

### Task 2: models.py（常數 + 資料類別）
**Files:** Create `src/models.py`, `tests/test_models.py`
**Step 1:** 寫測試：驗證 QUALITY_PRESETS 有三組、VIDEO_EXTS/IMAGE_EXTS 含預期副檔名
**Step 2:** 跑測試 → FAIL（module 不存在）
**Step 3:** 實作：`QUALITY_PRESETS`、`VIDEO_EXTS`、`IMAGE_EXTS`、`@dataclass FileItem`（path, kind, size, status）、`@dataclass Settings`（video_codec, container, quality, image_out, image_quality, video_workers, image_workers, backup, recursive）
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: models`

### Task 3: ffmpeg_util.py（偵測 + probe + 建指令）
**Files:** Create `src/ffmpeg_util.py`, `tests/test_ffmpeg_util.py`
**Step 1:** 寫測試：
  - `build_video_cmd` NVENC h264 → 含 `h264_nvenc`、`-cq`、`-rc vbr`
  - `build_video_cmd` x264 → 含 `libx264`、`-crf`（不是 `-cq`）
  - 容器 mp4 且來源音訊 opus → 含 `-c:a aac`
  - 容器 mp4 且來源音訊 aac → 含 `-c:a copy`
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `find_ffmpeg()`、`probe(path) -> dict`（ffprobe -show_streams，回傳音訊編碼）、`build_video_cmd(input, output, codec, container, crf, audio_codec) -> list[str]`
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: ffmpeg util`

### Task 4: scanner.py（遞迴掃描 + 分類）
**Files:** Create `src/scanner.py`, `tests/test_scanner.py`
**Step 1:** 寫測試：
  - 遞迴掃到子資料夾的檔案
  - 正確分類 video/image/unknown
  - 排除 `__backup__` 資料夾
  - recursive=False 只掃第一層
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `scan_folder(root: Path, recursive: bool) -> list[FileItem]`
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: scanner`

### Task 5: image_worker.py（Pillow 壓縮）
**Files:** Create `src/image_worker.py`, `tests/test_image_worker.py`
**Step 1:** 寫測試：
  - jpg 品質 50 後檔案變小
  - png 無損重存
  - RGBA 轉 jpg 不報錯（白底 flatten）
  - 保持原樣
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `compress_image(src, dst, out_format, quality) -> None`（用 Pillow，暫存檔寫入）
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: image worker`

### Task 6: video_worker.py（ffmpeg 壓縮）
**Files:** Create `src/video_worker.py`, `tests/test_video_worker.py`
**Step 1:** 寫測試（用假 ffmpeg 或跳過實際編碼）：
  - 指令正確傳入
  - 失敗時回傳 error、暫存檔被清掉
  - 成功時暫存檔存在
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `compress_video(src, dst, settings, ffmpeg_path) -> None`（subprocess 跑 ffmpeg，capture stderr，非零退出碼 raise）
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: video worker`

### Task 7: backup.py
**Files:** Create `src/backup.py`, `tests/test_backup.py`
**Step 1:** 寫測試：備份後原檔在 `__backup__/相對路徑` 存在且內容一致
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `backup_file(src, root) -> Path`
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: backup`

### Task 8: replace.py（原子替換）
**Files:** Create `src/replace.py`, `tests/test_replace.py`
**Step 1:** 寫測試：
  - 容器不變：原檔被替換、暫存檔消失
  - 容器改變：新副檔名檔存在、原檔消失
  - 失敗：原檔不動
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `replace_inplace(tmp, dest, new_ext=None) -> Path`
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: replace`

### Task 9: pipeline.py（編排 + 並行池）
**Files:** Create `src/pipeline.py`, `tests/test_pipeline.py`
**Step 1:** 寫測試：
  - 混合 video+image 全部處理完
  - 單檔失敗不中斷
  - 進度回呼被呼叫
  - 備份開/關行為正確
**Step 2:** 跑測試 → FAIL
**Step 3:** 實作 `run_pipeline(items, settings, progress_cb, log_cb) -> Result`（ThreadPoolExecutor 分 video/image 兩池，逐檔 try/except，收集失敗）
**Step 4:** 跑測試 → PASS
**Step 5:** commit `feat: pipeline`

### Task 10: GUI 主視窗 + 拖放
**Files:** Create `src/gui/main_window.py`, `src/app.py`
**Step 1:** 實作 `MainWindow`：上方拖放區（QDropArea 接收資料夾/檔案）、中間檔案清單、側邊設定區、下方壓縮按鈕+進度條+log
**Step 2:** 拖放事件：`dragEnterEvent` 接受 folder、`dropEvent` 呼叫 scanner 填清單
**Step 3:** `app.py`：`create_app()` 建 QApplication
**Step 4:** `main.py` 接上 `MainWindow`，`python3 main.py` 能開視窗
**Step 5:** commit `feat: gui main window`

### Task 11: 設定面板
**Files:** Create `src/gui/settings_panel.py`
**Step 1:** 實作下拉：影片編碼器（NVENC h264/hevc/av1、x264、x265、SVT-AV1）、容器（mp4/mov/mkv/保持原樣）、品質預設（高/平衡/極小）
**Step 2:** 圖片輸出（png/jpg/保持原樣）+ 品質滑桿（1-100 預設 85）
**Step 3:** 並行數 spinbox（影片 1-8 預設 3、圖片 1-32 預設 16）
**Step 4:** 備份開關（預設 ON）、遞迴開關（預設 ON）
**Step 5:** 提供 `get_settings() -> Settings`
**Step 6:** commit `feat: settings panel`

### Task 12: 檔案清單 + log 視窗
**Files:** Create `src/gui/file_table.py`, `src/gui/log_view.py`
**Step 1:** `file_table.py`：QTableWidget 欄位（名稱/格式/類型/大小/狀態），狀態色碼（等待灰/處理中藍/完成綠/失敗紅）
**Step 2:** `log_view.py`：QPlainTextEdit 只讀，append 時間戳 log
**Step 3:** commit `feat: file table + log`

### Task 13: 串接（GUI ↔ pipeline）
**Files:** Modify `src/gui/main_window.py`
**Step 1:** 壓縮按鈕 → 建 QThread 跑 `run_pipeline`，progress_cb 更新進度條、log_cb 更新 log、逐檔更新表格狀態
**Step 2:** 處理中禁用按鈕、處理完彈窗汇总（成功/失敗數）
**Step 3:** ffmpeg 抓不到 → 彈錯窗
**Step 4:** 手動測試：開視窗、拖資料夾、按壓縮、看進度
**Step 5:** commit `feat: wire gui to pipeline`

### Task 14: Windows 打包 + 手動驗證
**Files:** Create `build_windows.ps1`
**Step 1:** PyInstaller 指令：`pyinstaller --windowed --onefile --name MediaCompressor main.py`
**Step 2:** 在 Windows 10 實測：
  - 拖入混合資料夾（png+jpg+mp4+mov）
  - 選 NVENC h264 / 平衡 / 備份 ON
  - 按壓縮，確認檔案被替換、備份在 `__backup__`
  - 選 NVENC av1 確認 4070 Ti Super 能跑
  - 選 x264 確認 CPU 備援能跑
  - 斷掉一個壞檔，確認不中斷、標記失敗
**Step 3:** commit `feat: windows build`

---

## 驗證清單（完成標準）

- [ ] 拖入資料夾 → 抓到所有子資料夾的圖片+影片
- [ ] 圖片 16 路並行壓縮，jpg 品質 85 後明顯變小
- [ ] 影片 NVENC h264/hevc/av1 都能硬編（4070 Ti Super）
- [ ] x264/x265/SVT-AV1 CPU 備援能跑
- [ ] 容器可選 mp4/mov/mkv/保持原樣
- [ ] 音訊預設 copy，容器不支援時自動 aac
- [ ] 壓縮後檔案原地替換（原子操作，中斷不壞檔）
- [ ] 備份開關：ON 時原檔進 `__backup__`，OFF 時直接覆蓋
- [ ] 單檔失敗不中斷整批，結束有汇总
- [ ] ffmpeg 抓不到 → 彈錯窗
- [ ] Windows 10 單檔 exe 能跑

## 風險與備援

- **NVENC 並行超過 8 session**：GeForce 上限 8，worker 預設 3、上限 8，超過只分食不加速 → 在 log 提示
- **某些容器+音訊組合 copy 失敗**：ffprobe 預判 + ffmpeg 失敗時自動重試 aac
- **HEIC 輸入**：Pillow 需 `pillow-heif`，若沒裝 → 標記該檔失敗並 log 提示
- **大檔案暫存空間**：暫存檔與原檔同目錄，需確認磁碟空間（處理前檢查）