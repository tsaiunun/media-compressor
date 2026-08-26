# Media Compressor 媒體壓縮機

> 拖入資料夾，一鍵把一堆圖片、影片「原地瘦身」。
> 影片走 NVIDIA NVENC 硬體加速，圖片走 16 路 CPU 並行，壓縮完自動替換原檔（可選備份）。

一個用 **PySide6** 寫的 Windows 媒體壓縮 GUI。專為「抓了一堆圖/影片想省空間」的場景設計：
拖放資料夾 → 選設定 → 按 Compress → 看統計報告。

---

## 功能特色

- **拖放即掃描**：把資料夾或檔案拖進視窗，遞迴抓取所有圖片與影片（自動排除隱藏檔、`__backup__`、`__test_output__`）。
- **影片硬體加速**：NVENC（H.264 / HEVC / AV1）並行轉碼，也可選 CPU 編碼（x264 / x265 / SVT-AV1）。
- **三種影片壓縮模式**：
  - `Quality (CRF)`：畫質優先（不一定變小）
  - `Target bitrate`：指定目標碼率（Mbps），**保證比原檔小**
  - `Percent of original`：自動偵測原碼率，壓到原檔的 X%
- **影片精細調整**：自訂 CRF（勾 Custom CRF 直接輸入 0-63）、x264/x265 編碼 preset（ultrafast~veryslow）、音訊 bitrate（32-512 kbps）、最大解析度（只縮小不放大，0=不限）。
- **自訂輸出檔名**：Output name template 用 `{stem}`（原檔名）/`{ext}`（輸出副檔名）佔位，例如 `{stem}_compressed.{ext}` → `photo_compressed.jpg`；留空 = 保留原檔名。
- **圖片 16 路 CPU 並行**（Pillow）：
  - 可轉 JPG / PNG / WebP
  - **PNG 無損 / 有損可調**（詳見下方「PNG 壓縮設定」）
  - 可移除圖片 metadata（EXIF / XMP / PNG tEXt，例如 gallery-dl 抓來的 artist、source 資訊；預設關）
- **變大不替換**（預設開）：壓縮結果如果沒有比原檔小，自動跳過、保留原檔，不會把檔案弄大。
- **備份開關**（預設關）：替換前把原檔複製到 `__backup__/`，可反悔。
- **檔案驗證**：壓縮完成後自動比對開始/結束的檔案數量；若有檔案消失，會列出缺少的檔案，按 **OK** 刪除備份、按 **KEEP** 保留備份（方便還原）。
- **過濾**：可勾選「只處理圖片 / 只處理影片」，或用副檔名過濾（如 `.png,.jpg,.webp`）。
- **Test levels 按鈕**：挑一個檔案，一次跑多種壓縮等級，log 出每種的大小與縮減百分比，方便你挑「夠用又夠小」的參數。
- **進度與統計**：即時進度列 + 速度 + 預估剩餘時間；完成後顯示「成功 / 跳過 / 取消 / 失敗」與「節省空間」，並依格式分組統計（例：`177 PNGs 壓縮`、`120 MOVs 壓縮並轉換為 MP4`）。
- **強硬取消**：按 Cancel 會**立即終止進行中的 ffmpeg 程序**（不是等它跑完），排隊中的檔案直接標記為取消——卡在奇怪檔案（例如被鎖定的系統檔）上也能馬上停下來。
- **非媒體檔自動跳過**：拖進來的資料夾裡混了 `desktop.ini` 之類的非媒體檔，會自動跳過並寫進 log，不會卡住進度條（進度只計算媒體檔）。
- **UI 永遠看得見按鈕**：設定面板可捲動、底部操作列（Compress / Test levels / Cancel / 進度列）固定高度、狀態列在視窗最底部——不管設定多長，按鈕都不會消失。

---

## 安裝（Windows 10/11）

1. **裝 Python 3.10+**（安裝時記得勾 Add to PATH）：https://python.org
2. **裝 ffmpeg 並加入 PATH**（影片壓縮需要）：https://www.gyan.dev/ffmpeg/builds/
   - 下載 `ffmpeg-release-essentials.zip`，解壓後把 `bin` 資料夾加進系統 PATH。
   - 驗證：開新終端機打 `ffmpeg -version` 有輸出即成功。
3. **安裝相依套件**：
   ```powershell
   cd media_compressor
   pip install -r requirements.txt
   ```
4. **執行**：
   ```powershell
   python main.py
   ```

### 打包成單檔 exe（選做）

```powershell
powershell -ExecutionPolicy Bypass -File build_windows.ps1
```
完成後在 `dist\MediaCompressor.exe`。（ffmpeg 仍需另外裝好並在 PATH。）

> **注意：打包需要先安裝 Visual Studio Build Tools（含「使用 C++ 的桌面開發」工作負載）**，
> 否則 PyInstaller 無法編譯 bootloader，會直接報錯。
> 下載：https://visualstudio.microsoft.com/zh-hant/downloads/#build-tools-for-visual-studio-2022
> 安裝時勾選「使用 C++ 的桌面開發」即可（不需要完整 VS IDE）。

---

## 使用方式

1. 把資料夾（或檔案）拖進上方虛線框。
2. 右側設定面板調整參數（預設值已調好，可直接用）。
3. 按 **Compress** 開始。
4. 完成後彈出統計視窗；原檔已被「更小的版本」原地替換（若開備份，原檔在 `__backup__/`）。

### 想先看看哪組參數最合適？

按 **Test levels**：會挑第一個媒體檔，跑一組不同壓縮等級，在下方 log 列出每種的大小與縮減百分比。
- 影片：CRF 18~35 + 4/8/12/16 Mbps
- 圖片：JPG Q30~Q100 + PNG 無損/有損各強度

測試檔會輸出到該資料夾的 `__test_output__/`（不會被下次掃描抓進壓縮清單）。

---

## PNG 壓縮設定（重要）

設定面板的 **「PNG 壓縮 (0=無損 / 1-9=有損)」** 控制 PNG 怎麼壓：

| 數值 | 模式 | 說明 |
|------|------|------|
| **0** | **無損** | 不壓縮，保留全部顏色。檔案通常**不會變小**（原圖若已優化甚至可能略變大）。 |
| **1** | 有損（最輕） | 量化到 256 色，幾乎看不出差別，檔案明顯變小。 |
| **3** | 有損 | 128 色，插畫/動漫圖通常仍很乾淨。 |
| **5** | 有損（中等） | 64 色，開始有可察覺的色階帶（banding）。 |
| **7** | 有損 | 32 色，明顯色塊。 |
| **9** | 有損（最狠） | 16 色，檔案最小，但顏色會糊、色階帶明顯。 |

> **為什麼無損 PNG 常常壓不縮？** PNG 是無損格式，如果原圖（例如 gallery-dl 抓來的）已經壓得很極致，重存一次不會變小。
> 想讓 PNG 真的變小，把數值調到 **1~3**（有損量化）通常最有效；要更小就往上加，但顏色會開始糊。
> 有損 PNG 是「量化顏色」，對色塊分明/透明背景的插畫效果最好；對連續漸層的照片效果較差（那種建議轉 JPG 或 WebP）。

**JPG 預設品質 = 95**（畫質優先，幾乎看不出差異）。

---

## 技術架構

```
media_compressor/
├── main.py                  # 入口：create_app() + MainWindow()
├── requirements.txt         # PySide6, Pillow
├── build_windows.ps1        # PyInstaller 單檔 exe 打包
├── src/
│   ├── app.py               # QApplication 單例
│   ├── models.py            # FileItem / Settings / QUALITY_PRESETS / 副檔名集合
│   ├── scanner.py           # 遞迴掃描 + 分類（排除 __backup__ / __test_output__）
│   ├── ffmpeg_util.py       # find_ffmpeg / probe（含 timeout）/ build_video_cmd
│   ├── video_worker.py      # ffmpeg 轉碼（NVENC/CPU，CRF/bitrate/percent，可中斷）
│   ├── image_worker.py      # Pillow 壓縮（JPG/PNG/WebP + metadata + PNG 有損量化）
│   ├── backup.py            # 原檔備份到 __backup__/
│   ├── replace.py           # 原子替換（os.replace，容器改變時換副檔名）
│   ├── cancel.py            # CancelledError + 取消事件（強硬取消）
│   ├── pipeline.py          # 雙並行池（影片/圖片）+ 進度/統計/強硬取消
│   ├── test_worker.py       # Test levels：多等級壓縮比較
│   └── gui/
│       ├── main_window.py   # 主視窗 + 拖放 + 工作執行緒
│       ├── settings_panel.py# 設定表單
│       ├── file_table.py    # 檔案清單（狀態色碼）
│       └── log_view.py      # 即時 log
└── tests/                   # 146 個測試（offscreen PySide6）
```

**設計重點**

- **核心層純函式**（scanner / workers / backup / replace / pipeline）不依賴 Qt，可獨立單測；GUI 只負責串接。
- **雙並行池**：影片（NVENC，預設 3 路）與圖片（CPU，預設 16 路）各自跑 `ThreadPoolExecutor`，互不阻塞。
- **原子替換**：先寫同目錄暫存檔再 `os.replace`，中斷不會壞檔；容器改變（如 .mov→.mp4）時換副檔名、刪原檔。
- **跨碟安全**：備份用檔案自己的 parent 當基準，不會因為資料夾跨碟（F:\ 與 M:\）而炸。
- **編碼安全**：ffmpeg/ffprobe 輸出以 bytes 接收 + `errors="replace"` 解碼，避免 Windows 繁體中文（cp950）環境下 `UnicodeDecodeError` 卡死管道。

---

## 測試

```bash
# Linux / 無顯示器環境
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q
```

146 個測試涵蓋：掃描、ffmpeg 指令組建、影片/圖片壓縮、備份、原子替換（含 Windows 大小寫同檔情境）、pipeline（成功/失敗/強硬取消/非媒體檔跳過/統計/自訂檔名/檔案驗證）、any-to-any 轉換矩陣（影片 3x3 + 圖片 2x2）、強硬取消（含真實 ffmpeg 中斷整合測試）、ffprobe 逾時、GUI（offscreen，含按鈕可見性回歸測試）。

---

## 授權

MIT