# 梅窩＋東涌換樓

梅窩＋東涌租售盤聚合：買盤低過 HK$420 萬、大於 400 呎；居屋剔除。
來源：28Hse、HomeSolutions、千居 Spacious、四季物業、House730（手動核實）、範梁地產櫥窗相片（公開頁面，禮貌速率）。

- `scraper.py` — 抓取＋去重＋新盤／變價標記；來源失敗時保留舊資料，唔會清零。
- `data/listings.json` — 最新盤源。
- `index.html` — 靜態頁，篩選／排序／心水（localStorage），GitHub Pages 部署。

更新方式：手動觸發（Actions → Run workflow，或者話 Muse 知）。唔每日自動抓。
價錢以原文為準。

東涌：28Hse dg61，同一條件（售 <$420萬、>400呎、剔除居屋；租 >400呎、≤$20,000）。東涌私人售盤普遍 >$420萬，合條件售盤可能為 0。
