# Data credits

## SocrateAI NEPSE Open Data
- Source: https://github.com/socrateai-official/nepse-open-data
- Commit / version: 4d0910ac7da2dc2ab3f9f4fd132099562cc33f2b
- Licence: MIT
- Used for: backfilling the trading days this repository's own scraper did not cover —
  2025-01-01 through 2026-10-12 (days scraped live from 2026-09-17 onward were kept
  exactly as scraped). Backfilled files are identified by empty `tradeTime`, `tradeBookId`
  and `stockId` columns
- Modified: yes — source columns remapped to this archive's 14-column schema; buyer/seller broker names and security names added from this archive's NEPSE data; `tradeTime`, `tradeBookId` and `stockId` left empty

### MIT licence

MIT License

Copyright (c) 2025 SocrateAI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this dataset and associated documentation files (the "Data"), to deal
in the Data without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Data, and to permit persons to whom the Data is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Data.

THE DATA IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE DATA OR THE USE OR OTHER DEALINGS IN THE DATA.

## MeroLagani Datewise Floorsheet
- Source: https://merolagani.com/FloorSheet.aspx
- Licence: not stated
- Used for: validation only — daily quantity/amount totals and checking whether dates missing from the archive were trading days; also used to restore the invalid zero values of contract `2026042901000179` on 2026-04-29 (rate 9.14 / amount 9,140.00 for 1,000 shares, verified against MeroLagani's official day totals of qty 12,134,360 / NPR 4,986,303,313.38). No MeroLagani data is stored in this repository.
- Modified: n/a

## Chukul Floorsheet API (verification & recovery)
- Source: https://chukul.com/api/data/floorsheet/bydate/?date=<YYYY-MM-DD>
- Used for: read-only reconciliation (`tools/reconcile_chukul.py`, `Verify.py` Step 1)
  and for repairing/restoring days where NEPSE's live pagination failed or returned
  incomplete records. Repaired rows keep Chukul's fields mapped to this archive's
  14-column schema, with `tradeTime`, `tradeBookId` and `stockId` left empty and
  broker/security names enriched from NEPSE metadata.
- Recovered/verified dates: 2026-03-23/24/29, 2026-04-10, 2026-12-01/02/10/11/15/16
  and 2026-12-22 (37,707 contracts, NPR 3,534,627,460.84 — restored after three
  consecutive NEPSE API 404 pagination failures).

## Derived files (`Summary/`)
- Generated from the archived `Floorsheet/` CSVs by `nepse_archive.summary` — a
  separate data source, attribution flows to the sources above.
