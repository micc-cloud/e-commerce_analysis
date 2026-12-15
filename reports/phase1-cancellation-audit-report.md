# 電商取消訂單診斷 — 第一階段取消數據審核報告

- 日期：2026-12-15
- 範圍：今版只交取消數據審核，品類排行榜唔係今版交付（修訂版詳細報告，用戶 2026-12-15 12:03 批核）
- 數據集：GitHub `micc-cloud/e-commerce_analysis`，`data/cleaned/amazon_sale_report_cleaned.csv`，Amazon India 2022-03-31 至 06-29（一季）
- 計法與驗收：按修訂版鎖死範圍；審核腳本 `work/scripts/audit_phase1.py`，全部檢查通過（exit 0）

## 1. 結論先行

- 128,969 行、120,378 張訂單，全部對返基準，無差異。
- **17,185 張訂單（14.28%）所有觀察行均標記 `Cancelled`**。寫法注意：呢個係來源標籤計數，唔係「已證實全單取消」——數據無狀態歷史，驗唔到全單定部分取消。
- **混合狀態訂單 0 張**：無一張訂單同時出現多過一個不同嘅非空 `status` 值。0 混合唔證明無部分取消，只證明呢份快照睇唔到部分取消。
- **Pending 保留，未當已確認冇取消**：快照中明確仍在處理嘅三種標籤——`Pending` 584 張、`Pending - Waiting for Pick Up` 262 張、`Shipping` 8 張——小計 854 張（0.71%），見第 4 節。但 854 唔代表全份資料只有 854 張未能驗證最終結果：無事件歷史，**所有訂單嘅最終結果都未能驗證**，包括快照標記為已交付（`Shipped - Delivered to Buyer`，26,566 張）同快照標記為已出貨（`Shipped`，72,826 張）嘅訂單。觀察到嘅狀態同已驗證嘅最終結果要分開寫。
- 跨品類訂單 1,713 張（1.42%）；單一品類訂單 118,665 張（98.58%）。
- 今版結論：只交審核，唔出榜。排行榜留做後續選項，要有事件歷史同獲批准嘅狀態規則先可以做。

## 2. 數據版本與重現驗證

GitHub clone 曾經因 TLS 連線中斷失敗，未直接下載 repo 嘅 cleaned CSV。改用以下途徑，結果驗證為同一檔案：

- 用戶提供原始數據 `archive.zip`（7 檔），`Amazon Sale Report.csv` 原始 128,975 行數據。
- 用 repo 本身嘅清洗腳本 `scripts/clean_ecommerce_data.py`（Codex 版本，362 行）喺本地重跑：移除 6 行完全重複、刪去自動生成 `index` 欄同 parser artifact 欄 `unnamed_22`，24 欄 → 22 欄，得到 128,969 行。
- **字節一致驗證**：本地重現檔 `git hash-object` SHA `886b186c8dbfc12b3f7875d23e6aba6d3ff5900c`，與 GitHub 上 `data/cleaned/amazon_sale_report_cleaned.csv` 嘅 blob SHA 完全相同；檔案大小同為 67,859,396 bytes。其餘 6 檔清洗後大小亦與 repo 清單完全一致。
- 審核以下全部數字，都係喺呢份與 repo 字節一致嘅 cleaned CSV 上面跑出嚟。

更正一點：原詳細報告寫 cleaned CSV 有「23 欄」，實際係 **22 欄**（報告列出嘅欄名本身就係 22 個）。欄名：`order_id`、`date`、`status`、`fulfilment`、`sales_channel`、`ship_service_level`、`style`、`sku`、`category`、`size`、`asin`、`courier_status`、`qty`、`currency`、`amount`、`ship_city`、`ship_state`、`ship_postal_code`、`ship_country`、`promotion_ids`、`b2b`、`fulfilled_by`。

## 3. 基準對帳

| 項目 | 實測 | 基準 | 結果 |
|---|---:|---:|:---|
| 總行數 | 128,969 | 128,969 | 相符 |
| Distinct 訂單（`order_id`） | 120,378 | 120,378 | 相符 |
| 日期範圍 | 2022-03-31 至 06-29 | 2022-03-31 至 06-29 | 相符 |
| `Amazon.in` 行數 | 128,845 | 128,845 | 相符 |
| `Non-Amazon` 行數 | 124 | 124 | 相符 |
| 金額總數（gross INR） | 78,590,043.30 | 約 78.6M | 相符 |
| 金額覆蓋率（有數行數佔比） | 93.96% | 93.96% | 相符 |

- 渠道：今版保留所有 `sales_channel`，用未篩選基準；`Non-Amazon` 只有 124 行，太少，今版唔做跨渠道比較。
- 金額係 gross INR，唔係 validated net sales；已取消行 `qty` 係 0 但 `amount` 仍有數，唔可以用 amount 計取消損失（今版無咁做）。

## 4. 訂單狀態表

分類規則（每張訂單只計一次）：

- **所有觀察行均標記 `Cancelled`**：按 `order_id` 分組，每一條觀察行嘅 `status` 精確比對都係 `Cancelled` 先計入。唔用 `courier_status` 或 `qty` 推斷。
- **混合狀態**：同一張訂單有多過一個不同嘅非空 `status` 值。
- **單一狀態**：同一張訂單全部觀察行都係同一個非 `Cancelled` 嘅 `status` 值，按該值列出。
- **無狀態**：全部觀察行 `status` 均為空白。

| 訂單狀態 | 訂單數 | 佔比 |
|---|---:|---:|
| 所有觀察行均標記 `Cancelled` | 17,185 | 14.28% |
| 單一狀態：Shipped | 72,826 | 60.50% |
| 單一狀態：Shipped - Delivered to Buyer | 26,566 | 22.07% |
| 單一狀態：Shipped - Returned to Seller | 1,851 | 1.54% |
| 單一狀態：Shipped - Picked Up | 918 | 0.76% |
| 單一狀態：Pending | 584 | 0.49% |
| 單一狀態：Pending - Waiting for Pick Up | 262 | 0.22% |
| 單一狀態：Shipped - Returning to Seller | 130 | 0.11% |
| 單一狀態：Shipped - Out for Delivery | 32 | 0.03% |
| 單一狀態：Shipped - Rejected by Buyer | 11 | 0.01% |
| 單一狀態：Shipping | 8 | 0.01% |
| 快照標記為仍在處理：854 張（小計，不另計入總數） | 854 | 0.71% |
| 單一狀態：Shipped - Lost in Transit | 4 | 0.00% |
| 單一狀態：Shipped - Damaged | 1 | 0.00% |
| 混合狀態 | 0 | 0.00% |
| 無狀態 | 0 | 0.00% |
| **合計** | **120,378** | **100.00%** |

表內狀態值為快照觀察到嘅標籤，讀法如下：`Shipped - Delivered to Buyer` 讀作「快照標記為已交付」，`Shipped` 讀作「快照標記為已出貨」；無事件歷史，兩者都唔可以當成已驗證嘅最終結果。「快照標記為仍在處理」一行係小計，唔係第 14 個狀態，亦唔叫「狀態不明」；CSV 入面該行 `row_type` 標為 `subtotal`，唔計入 120,378 張總數。

完整 CSV：`files/phase1_order_status_table.csv`。

補充：

- 行級 `Cancelled` 共有 18,329 行（佔總行數 14.21%）；該 18,329 行全部屬於上述 17,185 張訂單（平均每張 1.07 行）。
- 呢份快照中，8,591 張多行訂單嘅主狀態喺各行一致（即每張多行訂單嘅各行 `status` 值相同）。一致唔證明上游欄位定義或全單取消；`Cancelled` 標籤計數仍然按訂單分組、全部觀察行先計，唔會因為一致就改寫成已證實全單取消。
- `status` 共有 13 個不同值（行級）：Shipped 77,801、Shipped - Delivered to Buyer 28,769、Cancelled 18,329、Shipped - Returned to Seller 1,953、Shipped - Picked Up 973、Pending 658、Pending - Waiting for Pick Up 281、Shipped - Returning to Seller 145、Shipped - Out for Delivery 35、Shipped - Rejected by Buyer 11、Shipping 8、Shipped - Lost in Transit 5、Shipped - Damaged 1；空白 `status` 行數 0。

## 5. 跨品類覆蓋

| 品類覆蓋 | 訂單數 | 佔比 |
|---|---:|---:|
| 單一品類 | 118,665 | 98.58% |
| 跨品類（多過一個不同品類） | 1,713 | 1.42% |
| 無品類 | 0 | 0.00% |
| **合計** | **120,378** | **100.00%** |

完整 CSV：`files/phase1_cross_category.csv`。

- 跨品類明細：1,653 張跨 2 個品類、57 張跨 3 個、1 張跨 4 個、2 張跨 5 個。
- 行級品類共 9 個，無空白：Set 50,281、kurta 49,874、Western Dress 15,500、Top 10,622、Ethnic Dress 1,159、Blouse 926、Bottom 440、Saree 164、Dupatta 3。
- 日後如果出榜，單一品類比較嘅分母係 118,665 張；跨品類 1,713 張要獨立一組，唔撥畀第一個品類。今版唔出榜，呢個只係覆蓋數字。

## 6. 審核判斷：數據支持到咩、支持唔到咩

**支持到：**

- 每張訂單只計一次嘅狀態分佈（第 4 節），分類對返 120,378 張總數。
- `Cancelled` 來源標籤嘅訂單數：17,185 張，計法透明、可重現。
- 單一品類比較嘅覆蓋率：98.58% 訂單屬單一品類，跨品類只佔 1.42%。

**支持唔到（唔可以寫成結論）：**

- **「17,185 張已證實全單取消」——唔可以咁寫。** 正確寫法係「17,185 張訂單所有觀察行均標記 `Cancelled`」。數據係一張快照，無取消時間戳、原因、狀態歷史，驗唔到標籤背後係全單取消定部分取消，亦驗唔到標籤本身有無錯。
- **「混合狀態 0 張即係無部分取消」——唔可以咁推論。** 0 混合只係話呢份快照入面無一張訂單同時出現兩個唔同狀態值；部分取消可能存在但喺快照入面睇唔到。
- **「其餘 103,193 張已確認無取消」——唔可以咁寫。** 無事件歷史，任何 `status` 值都唔能夠確認一張訂單嘅最終結果。`Shipped - Delivered to Buyer` 只可以寫「快照標記為已交付」（26,566 張），`Shipped` 只可以寫「快照標記為已出貨」（72,826 張），兩者都唔係已驗證嘅最終結果。`Pending`（584 張）、`Pending - Waiting for Pick Up`（262 張）、`Shipping`（8 張）係快照中明確仍在處理嘅三種標籤，小計 854 張，唔可以當已確認冇取消；但 854 只係呢三種標籤嘅小計，唔代表全份資料只有 854 張未能驗證最終結果——未能驗證最終結果嘅係全部 120,378 張訂單。
- **取消率排名、取消原因、預測、盈利推論**——今版唔做。標籤可靠性第一關已經過唔到（見 Yujin scope brief §5：Wilson 處理小樣本波動，處理唔到標籤錯誤）。

## 7. 方法

- 數據：本地重現嘅 `data/cleaned/amazon_sale_report_cleaned.csv`（與 GitHub blob SHA 一致，見第 2 節）。
- 清洗：repo `scripts/clean_ecommerce_data.py` 原樣執行，無改過任何規則；輸入係用戶提供嘅原始 `Amazon Sale Report.csv`（128,975 行）。
- 審核：`work/scripts/audit_phase1.py`（pandas），斷言基準數字（128,969 行、120,378 張、17,185 張、混合 0 張、跨品類 1,713 張、渠道行數、日期範圍、仍在處理小計 854 張），任何一項唔符即 exit 1。執行結果：全部檢查通過，執行 log 見 `files/audit_phase1_run.log`。
- 計法細節：`status` 精確比對（大小寫敏感，清洗後已 trim）；訂單分組用 `order_id`；混合定義係多過一個不同嘅非空 `status` 值；品類覆蓋用非空 `category` 值計。
- 唔做：因果聲稱、預測、盈利推論、外部數據 join、跨渠道比較。

## 8. 後續選項（唔係今版交付）

- 品類排行榜要等：(a) 有事件／狀態歷史，或者獲批准嘅狀態規則，先可以驗證標籤；(b) 按 Yujin 第三輪回覆嘅定義，「優先跟進」指符合最少 100 張單嘅單一品類之中、按 Wilson 95% 下限排序嘅首 3 個品類，入選品類最差分數要嚴格高過所有落選品類最好分數，先可以宣稱首 3 穩定。
- 如果日後攞到狀態歷史，審核要重做：混合狀態定義、部分取消識別、Pending 最終結果追蹤，全部要按新數據重新驗證。

## 附錄：檔案清單

- 審核報告（本檔）：`files/phase1-cancellation-audit-report.md`
- 訂單狀態表：`files/phase1_order_status_table.csv`
- 跨品類覆蓋：`files/phase1_cross_category.csv`
- 審核腳本：`work/scripts/audit_phase1.py`（執行 log：全部檢查通過，見 `files/audit_phase1_run.log`）
- 清洗腳本（repo 原文）：`work/scripts/clean_ecommerce_data.py`
- 清洗後數據（與 GitHub 字節一致）：`work/data/cleaned/amazon_sale_report_cleaned.csv`
- 原始數據（用戶提供）：`raw-data/`（7 檔，`Amazon Sale Report.csv` 為主）
- 清洗報告：`work/reports/data_quality_report.md`、`work/reports/data_quality_profile.json`
