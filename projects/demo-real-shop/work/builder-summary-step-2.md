I wrote both files to `output/.staging/step-2/run-1/`. I checked every number against the result files by reading them; I did not run any automated checks.

- **`recommendation.md`**: has exactly the four required headings, in order. The advice is to first check what was different about weekend delivery on December weekends: platform availability, opening hours, menu listing and delivery area. Next, check in-store staffing and opening hours on Sundays, and keep current prices. The data shows:
  - Weekend delivery fell -1363.25, but weekday delivery rose 50.25.
  - Every product fell on weekend delivery, led by Latte (-383.25).
  - Sunday fell more (-1463.75) than Saturday (-839.25).
  - Average price changes ran from -0.08 to 0.02.
  - January 2027 weekend revenue was 5319.25, against 5832.75 in November.
- **December is complete:** the latest December date in the data is 2026-12-31, so I did not recommend waiting for more December data. On the page, I changed step 1's wording "(December may not be complete yet)" to "(the December data runs to 2026-12-31)".
- **Dates later than today:** the file holds December dates after 2026-12-08 and January 2027 dates. "What would change this" asks the owner to confirm the dates are correct before acting.
- **`index.html`**: every step-1 section, number and style is unchanged apart from that one sentence. The new "Recommendation" section sits after the headline and uses the same four headings as h3. The new "Looking closer at weekend delivery and in-store" section sits before "About your data" and has:
  - Delivery and in-store revenue by product, sorted most negative first.
  - Weekend delivery units.
  - Weekday revenue by channel.
  - Weekend revenue by channel, December vs January.
  - Weekend revenue for each date in November and in December.
  - The latest December date.
- **Missing-price notes:** where a sum left out rows with no price, a plain note under that table gives the count from the result file. The in-store tables and delivery units had none, so they have no note.

The page has no `<script>` tags, and no misspelled product names appear in any table.
