=== CHECKLIST ===
- [PASS] Required output files exist in output/.staging/step-2/run-1/ - Both index.html and recommendation.md are there.
- [PASS] Nothing written outside output/.staging/step-2/run-1/ - output/ holds only the step-1 index.html and the two staging files.
- [PASS] Vision part 1, "what is driving it", is delivered - The page splits the weekend drop by product, channel, Saturday vs Sunday, delivery and in-store by product, and weekday channels, and adds date coverage, all from result files.
- [PASS] Vision part 2, "what should I do", is delivered - The Recommendation section gives things to check: weekend delivery platform, hours, listing and area; in-store Sunday staffing and hours; keep current prices.
- [PASS] Step-1 sections kept and only the allowed sentence changed - Compared line by line with output/index.html. The only change is "(December may not be complete yet)", now "(the December data runs to 2026-12-31)". The rule requires this because last_date_dec = 2026-12-31.
- [PASS] Section order - The order is: Headline, Recommendation, Days covered, Products, Channels, Saturday vs Sunday, Monthly trend, Looking closer, About your data (last).
- [PASS] Four headings in exact order in both files - The .md has ## Recommendation/Why/What would change this/What the data cannot answer. The page has h2 Recommendation followed by the same four as h3, with matching text.
- [PASS] Headline numbers - 5832.75 / 3529.75 / -2303.00, 1427 / 867 / -560 and 9393.50 / 9682.75 / 289.25 match wknd_rev_change, wknd_units_change and wkday_rev_change.
- [PASS] Days covered - 30 / 30 / 0 and 9 / 8 / -1 match days_change and wknd_days_change. 2026-12-31 matches last_date_dec.
- [PASS] Product, channel, Saturday/Sunday and monthly tables - Every row matches wknd_product_rev/units/price_change, wknd_channel_rev_change, wknd_weekday_rev_change and rev_by_month_weekend/weekday. Prices are rounded correctly: -0.075163 shows as -0.08 and 0.022727 as 0.02.
- [PASS] Weekend delivery by product - All 7 rows match wknd_delivery_product_rev_change and are sorted ascending (-383.25 … -81.00). The note "1 … November and 1 … December" matches the notes in both source files.
- [PASS] Weekend delivery units - 443 / 135 / -308 matches wknd_delivery_units_change.
- [PASS] Weekend in-store by product - All 7 rows match wknd_instore_product_rev_change and are sorted ascending (-306.00 … 36.00). There is no missing-price note, which is correct because the source files have no notes.
- [PASS] Weekday revenue by channel - takeaway 41.25, delivery 50.25 and in-store 197.75 match wkday_channel_rev_change. The note "4 Nov / 3 Dec" matches the source notes.
- [PASS] Weekend channel, December vs January - 117.00 / 774.50 / 898.00 and the monthly values match wknd_channel_rev_jan_change. The note "3 Dec / 1 Jan" matches the source notes.
- [PASS] Weekend revenue by date - The 9 November and 8 December dates and values match wknd_rev_by_date_nov/dec, in date order. The notes of 2 and 3 rows match.
- [PASS] No forbidden product names in tables - No table contains "Caffe Latte", "latte", "Capuccino" or "Cold brew". They appear only in the About-your-data merge list.
- [PASS] No <script> tags; every number is written in the markup - The page is static HTML.
- [PASS] Money shown with 2 decimals and no float noise - All money and price values have 2 decimals. Units and day counts are whole numbers.
- [PASS] Every number on the page traces to a result file, with nothing computed - No numbers were found outside the result files. "Seven products" matches groups_total 7. The 14, 3 and 2 missing-price counts come from data_cleaning.json and the wknd_rev notes.
- [PASS] Future-dated data flagged - "What would change this" says the file has dates after 2026-12-08 (up to 2026-12-31, plus January 2027) and asks the owner to confirm the dates. The page correctly does not call December incomplete or recommend a re-run.
- [PASS] Messy data: duplicates - The page says 8 removed from Sales (1488 to 1480) and 0 on Costs, which matches data_cleaning.json.
- [PASS] Messy data: name variants - All 5 merges are listed with their row counts and the exact reasons from data_cleaning.json: latte 24, Caffe Latte 24, Capuccino 29, Cold brew 41, Blueberry muffin 1.
- [PASS] Messy data: missing values - The page says 14 Sales rows have no price. The counts per table match the result notes.
- [PASS] Messy data: text dates - The page says 114 were read and 0 were unreadable, which matches.
- [PASS] Messy data: unmatched products - Hot Chocolate is named as Sales-only with no cost, and Chai Latte as Costs-only with no sales.
- [PASS] Recommendation: present - recommendation.md has the four headings in order, and the page shows the same section after the Headline.
- [PASS] Recommendation: every number traces to a result file - All figures in the Why and What-would-change sections match wknd_*, wkday_*, days_*, rev_by_month_weekend, last_date_dec and price change files. Prices are rounded for display only.
- [PASS] Recommendation: claims no more than the numbers support - Causes are hedged with "may", "could" and "worth checking". There are no percentages, per-day figures or ratios. The January recovery is described as "may mean … temporary".
- [PASS] Recommendation: what would change it - It lists: date accuracy, a known delivery-platform or hours change, missing-price rows concentrated on December weekends, per-day revenue checked by the owner, and whether January's recovery holds.
- [PASS] Recommendation: what the data cannot answer - It names customer reasons or motives, weather and local events, foot traffic or visitor counts, and profit or margin across the Sales and Costs sheets (including that Hot Chocolate has no cost), plus percentages and per-day averages.
- [NOT COMPUTED] Weekend revenue per weekend day - The hub's Not-computed list names this. The page leaves it to the owner and does not derive it.
- [NOT COMPUTED] Percentage change November to December - The hub's Not-computed list names this, and the page shows none.
- [NOT COMPUTED] Profit or margin per product - The hub's Not-computed list names this. It is listed under "What the data cannot answer".
- [NOT COMPUTED] Units-weighted average price - The hub's Not-computed list names this. The page uses the plain average and says so.
- [NOT COMPUTED] Why customers bought less - The hub's Not-computed list names this. It is listed under "What the data cannot answer".
=== VERDICT ===
PASS
=== FAILED ITEMS ===
None
