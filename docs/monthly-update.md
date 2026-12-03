# 閱讀群島 每月更新流程

每月一次：更新分館活動與公告、換一批推薦書單，測試通過後上傳 GitHub。
整個網站只有 `index.html`，所有資料都寫在檔案裡的 `<script>`。

## 0. 前提

- 北市圖官網（tpml.gov.taipei）與館藏系統（book.tpml.edu.tw）只能從使用者電腦上的 Claude 內建瀏覽器打開；雲端工作區的網路連不到。內建瀏覽器無法使用時，不要改任何資料，回報「電腦沒開或 Claude 桌面版沒開」後結束。
- 瀏覽器第一次開某個網站時可能要使用者允許；用 `request_access`（scope 用 "site"）。

## 1. 判斷要不要更新活動

打開 https://tpml.gov.taipei/cp.aspx?n=F4BBE17D3087D721（每月藝文活動表），讀頁面上方「更新日期」與 PDF 檔名的月份（例如「115年12月藝文活動活動表」）。

- `index.html` 裡的 `const ACT_YM=[2026,12];` 是目前網頁用的月份。
- 官網月份比 `ACT_YM` 新，或同月但「更新日期」比網頁頁尾寫的擷取日期新（新增或修改的訊息以紅字標示）→ 更新活動。
- 都沒有變 → 活動不動，只做第 3 步之後的書單與公告更新。

## 2. 更新活動（`index.html` 的「活動」區塊）

### 2-1 每月藝文活動表 → `const MT=\`...\``

在活動表頁面用瀏覽器執行 JavaScript：依 `#Anchor3`～`#Anchor10` 錨點判斷每個表格屬於哪一類（講座、推廣、展覽、影片、親子研習、說故事、研習班、讀書會），讀出每列儲存格。

每列轉成一行：`種類|活動名稱|時間|舉辦地點|補充`

- 種類只用：講座、推廣、展覽、影片、研習、故事、讀書會（親子研習、研習班都寫「研習」，說故事寫「故事」）。
- 舉辦地點寫分館全名，例如「總館」「王貫英先生紀念圖書館」「萬芳民眾閱覽室」；總館各樓層一律寫「總館」，樓層放補充欄。
- 講座的補充欄：`主題｜講者`；展覽、推廣的時間寫展期，如 `12/01-12/31`、`即日起至12/31`、跨年用 `12/01-116/01/31`。
- 影片的時間欄：`每週日14:00起 / 12/06 片名（級別） / 12/13 片名（級別）`，網頁會自己算下一場。
- 活動名稱有 ★ 代表要報名，保留 ★。
- 地點寫「各分館」「總館、各分館及民眾閱覽室」的全館活動（林老師說故事、好書大家讀書展）不放進 MT，改更新 `const ACT_ALL`。
- 「留學講座」這類沒有日期與講題的空白列略過。

改完後把 `const ACT_YM` 改成新月份。

### 2-2 首頁最新消息 → `const NEWSEV=[...]`

在任一 tpml.gov.taipei 頁面執行：

```js
const html=await fetch('https://tpml.gov.taipei/News.aspx?n=3951678DEC0A8461&sms=9D72E82EC16F3E64&page=1&PageSize=60').then(r=>r.text());
const d=new DOMParser().parseFromString(html,'text/html');
[...d.querySelectorAll('table tr')].map(r=>{const a=r.querySelector('a');if(!a)return null;const s=(a.getAttribute('href').match(/[?&]s=([0-9A-F]{16})/)||[])[1];const dt=[...r.cells].map(c=>c.innerText.trim()).find(t=>/^\d{3}-\d{2}-\d{2}$/.test(t));return [dt,a.innerText.trim(),s]}).filter(Boolean)
```

取最近一個多月的消息，格式 `['MM/DD','標題','文章代碼']`，標題可略縮但要保留館名。

### 2-3 開館異動、服務訊息、休館日

- 開館異動：`News.aspx?n=E492D531630BC406&sms=78D644F2755ACCAA` → 更新 `NEWS`；有新的整修閉館寫進 `CLOSURE`（`'館名':['起','迄','原因']`），一般注意事項寫進 `NOTE`，已經過期的刪掉。
- 服務訊息：`News.aspx?n=312ED56D937139DC&sms=78D644F2755ACCAA` → 更新 `SVCNEWS`。
- 休館日：`cp.aspx?n=141EFA8D46038957` 的休館日一覽表 → 有新年度就補進 `HOLI`。
- 頁尾「（YYYY-MM-DD）」擷取日期與活動表連結文字「12 月藝文活動表」改成新的日期與月份（`actsHTML` 裡也有一處「12 月藝文活動表 ↗」）。

## 3. 換一批推薦書單（`const BOOKS=[...]`，每月都要做）

規則：

- 新的 30 本：親子繪本 9、兒童・少年 8、成人 8、樂齡 5（分類代碼：親子、少年、成人、樂齡）。
- **一本都不能和 `data/booklist-history.json` 裡任何一期重複**（同一本書的不同版本、不同譯本也算重複）。只是重新排序或部分沿用都不算換。
- 選書以得獎或評選書為主，並在 `aw` 欄寫出確切獎項與年份，例如：
  - 臺北市立圖書館「好書大家讀」年度最佳少年兒童讀物
  - 文化部中小學生讀物選介
  - Openbook 好書獎（年度童書／青少年圖書、年度生活書、年度中文創作、年度翻譯書）
  - 金鼎獎、臺灣文學獎、國際安徒生獎、凱迪克獎、紐伯瑞獎等
  獎項一定要用 WebSearch 查到來源才能寫；查不到就不寫 `aw`，不要憑記憶。
- 每本都要在北市圖館藏系統查證：題名或 ISBN 搜尋 → 選「圖書」類型、館藏數量最多的版本 → 記下書目頁編號、索書號、館藏冊數。查不到、只有電子書或視聽資料、館藏全部遺失的書刷掉，從候選補上。
  在 book.tpml.edu.tw 的分頁執行 JavaScript，用隱藏 iframe 開 `/search?searchField=TI&searchInput=書名`，等頁面出現「總共N筆」後讀 innerText 與「詳細資料」連結（`/bookDetail/<id>`）。
- 推薦語 40–80 字，用自己的話寫，不抄出版社文案，不劇透。
- 能和當月活動連起來的書（作者講座、同名電影、主題書展）加 `tie:['館名','一句說明']`，館名要和網頁裡的分館全名一致。

每本的格式：

```js
{g:'少年',t:'書名',a:'作者 著；譯者 譯',c:'索書號',n:館藏冊數,id:'書目頁編號',aw:'獎項（可省略）',r:'推薦語',tie:['館名','說明']}
```

更新 `const BOOKS_DATE` 為查證日期，並在 `data/booklist-history.json` 的 `期` 加上新一期（期別 YYYY-MM、查證日期、30 本的分類／書名／作者）。

## 4. 測試

```
pip install playwright --break-system-packages   # 若還沒裝
python3 tests/test_site.py
```

必須「全部通過」。測試時間依網頁的 `ACT_YM` 自動決定。失敗就修正，不要上傳壞掉的版本。

## 5. 上傳

1. 開新分支 `update-YYYY-MM`，commit 說明寫清楚更新了什麼（活動月份、書單期別）。
2. 推上 GitHub，用 REST API 開合併請求並合併進 `main`（GitHub Pages 從 `main` 發布）。
3. 同步 Claude 上的版本 https://claude.ai/artifact/HwFoYHAzZXNaJXuCr4UcqH：先讀取，把同樣的資料改動套上去後發布到同一網址（Claude 版沒有 `<head>` 裡的分享預覽設定，其餘內容相同）。

## 6. 回報

用幾句話回報：活動有沒有更新（哪個月份、幾筆）、書單換了哪 30 本（分類與得獎依據）、刷掉了哪些候選書、測試結果、GitHub 合併請求編號。
