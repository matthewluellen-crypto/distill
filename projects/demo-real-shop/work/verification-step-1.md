=== CHECKLIST ===
- [PASS] Required output file exists - output/.staging/step-1/run-1/index.html is present and is the only file under output/
- [PASS] Nothing written outside staging - Glob of output/** returns only output/.staging/step-1/run-1/index.html
- [PASS] Title present - the `<title>` and `<h1>` both read "Why did weekend sales drop in December?"
- [PASS] All 7 sections present, in order - the h2 headings are The headline, Days covered by the data, Which products moved on weekends, Which channels moved on weekends, Saturday vs Sunday, Monthly trend, About your data
- [PASS] Headline numbers - 5832.75/3529.75/-2303.00, 1427/867/-560 and 9393.50/9682.75/289.25 match the wknd_rev_*, wknd_units_* and wkday_rev_* files and their change files
- [PASS] Headline sentence uses the sign only - "Weekday revenue did not fall" matches the positive change of 289.25 in wkday_rev_change
- [PASS] Days covered table - 30/30/0 matches days_nov/dec/change; 9/8/-1 matches wknd_days_nov/dec/change
- [PASS] Days sentence - December has fewer weekend dates (-1), and the page says part of the drop may come from fewer days, that December may be incomplete, and that totals are not per day; no ratio is computed
- [PASS] Product table values - every product's revenue, units and prices match wknd_product_rev_change, wknd_product_units_change and wknd_product_price_change, allowing 2-decimal display rounding (for example 4.425→4.42, -0.075163→-0.08, 0.012422→0.01)
- [PASS] Product table sorted by revenue change, ascending - -601.75, -533.75, -532.00, -279.50, -224.00, -179.00, 47.00
- [PASS] Product table has all 10 columns plus the unweighted-average note - the columns match the prompt, and a note says the average is "not weighted by units"
- [PASS] Merged-away names absent from tables - "Caffe Latte", "latte", "Capuccino" and "Cold brew" appear only in the About your data list, in no table
- [PASS] Channel table - delivery 1962.75/599.50/-1363.25, in-store 2520.75/1620.50/-900.25 and takeaway 1349.25/1309.75/-39.50 match wknd_channel_rev_change, sorted most negative first
- [PASS] Saturday vs Sunday table - Sunday 3297.00/1833.25/-1463.75 and Saturday 2535.75/1696.50/-839.25 match wknd_weekday_rev_change
- [PASS] Monthly trend - 2026-11 5832.75/9393.50, 2026-12 3529.75/9682.75 and 2027-01 5319.25/8967.50 match rev_by_month_weekend/weekday, in ascending order
- [PASS] Every number on the page appears in a result file - every value, including the summary-sentence figures (-601.75, -533.75, -532.00, 47.00, -0.08, 0.02, -1363.25, -900.25, -39.50, -1463.75, -839.25) and the counts in the cleaning list, traces to a result file; no number was derived
- [PASS] No computed, derived or invented numbers - all figures are copies or display roundings; the price range -0.08 to 0.02 is the rounded minimum and maximum of the copied changes
- [PASS] No `<script>` tags and no external resources - the page is static HTML with inline CSS only, and every number is in the markup
- [PASS] Money and price formatting - every money and price value has exactly 2 decimals with no float noise; units and day counts are whole numbers; negative signs are kept
- [PASS] No reason for the drop stated as fact - the page describes only what moved; it gives no weather, holiday or customer-motive claim and no recommendation
- [PASS] Messy data: duplicates - the page says 8 duplicate rows were removed from Sales (1488→1480) and Costs had 0, matching data_cleaning.json
- [PASS] Messy data: name variants - all 5 merges are listed with row counts and their reasons copied verbatim (latte 24, Caffe Latte 24, Capuccino 29, Cold brew 41, Blueberry muffin 1 on Costs)
- [PASS] Messy data: missing values - the page gives 14 missing prices on Sales plus the result-note counts (weekend 2 and 3, weekday 4 and 3, trend 6 and 8, product/channel/day tables 2 and 3, prices 2 and 3), all matching the notes; the line "their units are still counted" is not stated in any file, but it adds no number
- [PASS] Messy data: text dates - "114 dates written as text were read … 0 could not be read" matches text_dates_parsed and text_dates_unreadable
- [PASS] Messy data: unmatched products - the page names Hot Chocolate as Sales only (no cost on file) and Chai Latte as Costs only (no sales), matching only_on_one_sheet
=== VERDICT ===
PASS
=== FAILED ITEMS ===
None
