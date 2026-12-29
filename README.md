# 梅窩換樓

梅窩租售盤聚合：村屋 700 呎；買盤低過 HK$1,000 萬、大於 400 呎；居屋剔除。
來源：28Hse、HomeSolutions、千居 Spacious（公開頁面，每日一次，禮貌速率）。

- `scraper.py` — 抓取＋去重＋新盤／變價標記；來源失敗時保留舊資料，唔會清零。
- `data/listings.json` — 最新盤源（GitHub Actions 每日 09:00 HKT 更新並 commit）。
- `index.html` — 靜態頁，篩選／排序／心水（localStorage），GitHub Pages 部署。

價錢以原文為準。
