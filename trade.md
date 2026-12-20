# Trade Analysis Report

Generated: 2026-12-20 (analysis run on repository state)
Coverage: 2025-01-01 to 2026-12-17 (445 trading days)

## Data audit & fixes applied

A full archive audit was run (445 floorsheet days, 32.9M+ contracts) plus a cross-check against the Chukul floorsheet API (`https://chukul.com/api/data/floorsheet/bydate/`).

| Check | Result |
|---|---|
| Floorsheet files present | 445 (`2025-01-01` → `2026-12-17`) |
| Summary pairs present | 445/445 broker + broker_totals files |
| Business-date / contractId-date consistency | No mismatches found |
| Duplicate contractIds (pre-fix) | 9,276 duplicate rows across 6 corrupted days (fixed) |
| Missing buyer/seller broker IDs (pre-fix) | 64,306 rows across 6 corrupted days (fixed) |
| Amount arithmetic mismatches (`qty*rate != amount`, >0.02) | 16,268 rows, all on 2025-12-01/02/03 only (source rounding; totals reconcile) |
| Summary-vs-floorsheet reconciliation (Verify.py --step 2, all days) | 445/445 PASS |
| Chukul cross-check (all archived days) | 441/445 exact row-count match; 4 had missing rows (fixed); 6 had corrupted rows (fixed) |

### Repaired files (evidence-based)

The following files were corrupted/incomplete (blank broker IDs, 100% self-trade artifacts, and/or missing contracts). They were repaired using Chukul API data for the same dates, with broker/security names filled from existing archive mappings. After repair, each file was re-verified against Chukul (0 missing/extra/mismatch) and summaries were regenerated.

| Date | Issue found | Before | After (Chukul-verified) |
|---|---|---:|---:|
| 2026-03-23 | Missing contracts vs source | 151,450 rows, missing 4,931 | 156,381 rows, turnover NPR 15,786,313,440.12 |
| 2026-03-24 | Missing contracts vs source | 120,086 rows, missing 6,861 | 126,947 rows, turnover NPR 14,839,183,643.29 |
| 2026-03-29 | Truncated file (major) | 39,000 rows, missing 157,158 | 196,158 rows, turnover NPR 15,033,310,867.98 |
| 2026-04-10 | Missing contracts vs source | 87,399 rows, missing 10,081 | 97,480 rows, turnover NPR 8,993,280,967.98 |
| 2026-12-01 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 8,500 rows (3,180 dup rows) | 44,840 rows, turnover NPR 5,118,594,037.01 |
| 2026-12-02 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 23,654 rows (2,412 dup rows) | 48,001 rows, turnover NPR 5,214,648,996.38 |
| 2026-12-10 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 7,059 rows (1,224 dup rows) | 37,177 rows, turnover NPR 3,653,598,518.37 |
| 2026-12-11 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 5,835 rows (168 dup rows) | 32,096 rows, turnover NPR 3,401,705,448.91 |
| 2026-12-15 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 13,388 rows (900 dup rows) | 33,395 rows, turnover NPR 3,294,746,135.72 |
| 2026-12-16 | Corrupted rows (blank broker IDs, duplicate IDs, 100% self-trade) | 5,870 rows (1,392 dup rows) | 33,771 rows, turnover NPR 3,429,903,198.94 |

Notes:
- The 6 repaired Dec days were restored from Chukul contract records; `tradeTime`, `tradeBookId`, and `stockId` are blank in those restored rows (same as backfilled-era rows). Broker IDs/names and trade amounts are present and verified.
- `2025-12-01..2025-12-03` contain small `qty*rate` rounding differences (source-side) but buy/sell totals reconcile exactly; no row-level repair was applied.
- This report is descriptive market-microstructure analysis, not investment advice.

## Market context (latest 10 trading days)

| Date | Turnover (NPR) | vs 20-day avg | Contracts | vs 20-day avg | Qty |
|---|---:|---:|---:|---:|---:|
| 2026-12-03 | 4,346,431,093 | -17.8% | 35,886 | -27.3% | 11,159,465 |
| 2026-12-04 | 4,459,761,972 | -12.2% | 39,930 | -16.2% | 11,638,390 |
| 2026-12-07 | 4,101,583,882 | -15.6% | 41,260 | -10.2% | 11,111,616 |
| 2026-12-08 | 3,718,565,314 | -20.9% | 40,341 | -9.3% | 12,953,467 |
| 2026-12-09 | 3,192,854,195 | -30.7% | 34,012 | -22.1% | 8,390,074 |
| 2026-12-10 | 3,653,598,518 | -16.9% | 37,177 | -12.3% | 9,606,525 |
| 2026-12-11 | 3,401,705,449 | -21.6% | 32,096 | -23.6% | 8,393,857 |
| 2026-12-15 | 3,294,746,136 | -24.0% | 33,395 | -20.4% | 8,543,038 |
| 2026-12-16 | 3,429,903,199 | -21.1% | 33,771 | -19.7% | 9,094,548 |
| 2026-12-17 | 2,697,717,337 | -37.0% | 29,314 | -29.1% | 7,399,861 |

Observation: turnover and contract counts have been below the recent 20-day baseline for several sessions, with a sharp drop on 2026-12-17 (-37.0% turnover vs 20-day avg). This is a liquidity/participation warning, not a directional signal by itself.

## Latest day snapshot (2026-12-17)

- Total turnover: NPR 2,697,717,337.00
- Contracts: 29,314
- Traded quantity: 7,399,861
- Broker concentration (gross turnover, top 5): 58 Naasa (NPR 367.2M), 34 Vision (199.8M), 14 Nepal Stock House (183.6M), 49 Online (170.9M), 48 Trishakti (151.8M).

## Unusual activity / signals (evidence-based)

### 1) Turnover spikes (latest day vs 20-day average)
Symbols with >=2.5x their 20-day average turnover and >=NPR 5M turnover on the latest day:

| Symbol | Latest turnover (NPR) | 20-day avg (NPR) | Spike | Qty | Contracts | Brokers |
|---|---:|---:|---:|---:|---:|---:|
| NMLBBL | 8,383,247 | 2,484,470 | 3.37x | 19,132 | 81 | 37 |
| NMFBS | 17,920,732 | 5,324,968 | 3.37x | 16,292 | 122 | 47 |
| SIPD | 48,615,420 | 15,642,022 | 3.11x | 92,208 | 466 | 67 |
| DDBL | 28,407,485 | 9,433,200 | 3.01x | 33,381 | 87 | 40 |
| NRIC | 26,657,077 | 10,074,621 | 2.65x | 34,408 | 158 | 52 |

Interpretation: spikes indicate unusual attention/liquidity. They are **not** automatic buy/sell signals; check price trend, news/corporate actions, and whether flow is concentrated in a few brokers.

### 2) Top traded symbols (latest day)

| Symbol | Turnover (NPR) | Market share | Qty | Contracts | Brokers |
|---|---:|---:|---:|---:|---:|
| SHIVM | 135,332,518 | 5.02% | 208,064 | 752 | 75 |
| NIMB | 78,113,693 | 2.90% | 360,165 | 594 | 68 |
| RSML | 57,000,930 | 2.11% | 21,130 | 266 | 49 |
| RFPL | 56,534,471 | 2.10% | 148,878 | 419 | 65 |
| TAMOR | 52,756,266 | 1.96% | 87,906 | 286 | 64 |
| SAHAS | 52,723,434 | 1.95% | 70,242 | 352 | 65 |
| LSL | 52,172,792 | 1.93% | 186,841 | 183 | 60 |
| SIPD | 48,615,420 | 1.80% | 92,208 | 466 | 67 |
| NRN | 47,986,813 | 1.78% | 35,042 | 160 | 53 |
| GBIME | 46,124,425 | 1.71% | 163,027 | 383 | 68 |
| NMB | 42,432,627 | 1.57% | 150,205 | 182 | 53 |
| GHL | 41,342,094 | 1.53% | 134,458 | 226 | 62 |

### 3) Broker accumulation/distribution (last 5 trading days, selected active symbols)

Net = buy_amount - sell_amount over last 5 trading days (positive = net accumulation/cash outflow, negative = net distribution/cash inflow). This shows *who* was active; it does not prove intent.

#### SHIVM (5-day buy turnover: NPR 429,722,931)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 28 Shree Krishna Securities Ltd. | 47,054,517 | 47,502,938 | 448,421 |
| Accumulating | 44 Dynamic Money Managers Securities Pvt. Ltd. | 30,329,456 | 38,834,527 | 8,505,070 |
| Accumulating | 58 Naasa Securities Co. Ltd. | 19,776,214 | 43,309,466 | 23,533,251 |
| Distributing | 50 Cristal Kanchanjanga Securites Pvt. Ltd. | 93,632,162 | 10,911,355 | 104,543,517 |
| Distributing | 34 Vision Securities Pvt. Ltd | 73,580,407 | 5,815,183 | 79,395,590 |
| Distributing | 17 ABC Securities Private Limited | 26,368,290 | 1,841,588 | 28,209,878 |

#### NIMB (5-day buy turnover: NPR 500,037,714)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 69 INDEX SECURITIES LIMITED | 43,999,432 | 44,019,799 | 20,367 |
| Accumulating | 28 Shree Krishna Securities Ltd. | 24,728,877 | 27,618,992 | 2,890,115 |
| Accumulating | 94 K.B.L. Securities Limited | 17,706,791 | 21,294,042 | 3,587,251 |
| Distributing | 44 Dynamic Money Managers Securities Pvt. Ltd. | 28,305,939 | 16,141,483 | 44,447,422 |
| Distributing | 50 Cristal Kanchanjanga Securites Pvt. Ltd. | 14,684,208 | 5,438,246 | 20,122,454 |
| Distributing | 3 Arun Securities (PVT) Ltd. | 12,935,834 | 2,793,403 | 15,729,237 |

#### RSML (5-day buy turnover: NPR 333,925,132)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 69 INDEX SECURITIES LIMITED | 31,514,529 | 87,874,680 | 56,360,152 |
| Accumulating | 48 Trishakti Securities Public Limited | 6,936,711 | 10,376,505 | 3,439,794 |
| Accumulating | 49 Online Securities Pvt. Ltd. | 3,678,928 | 8,026,211 | 4,347,284 |
| Distributing | 77 Nabil Stock Dealer Ltd. | 14,589,850 | 61,978,929 | 76,568,780 |
| Distributing | 52 Sundhara Securities Limited | 12,047,946 | 1,904,504 | 13,952,450 |
| Distributing | 80 Indira securities pvt. ltd | 11,176,812 | 108,040 | 11,284,852 |

#### RFPL (5-day buy turnover: NPR 169,683,694)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 10 Pragyan Securities (PVT) Ltd. | 59,501,528 | 65,699,064 | 6,197,536 |
| Accumulating | 32 Premier Securities Company Ltd. | 27,005,615 | 28,942,630 | 1,937,015 |
| Accumulating | 101 APPLE SECURITIES PRIVATE LIMITED | 3,740,366 | 3,740,366 | 0 |
| Distributing | 58 Naasa Securities Co. Ltd. | 41,243,629 | 6,761,780 | 48,005,409 |
| Distributing | 67 Property Wiard Limited | 15,279,675 | 494,950 | 15,774,625 |
| Distributing | 82 N.M.B. SECURITIES LIMITED | 6,477,303 | 3,820 | 6,481,123 |

#### TAMOR (5-day buy turnover: NPR 255,611,222)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 17 ABC Securities Private Limited | 29,843,313 | 34,940,306 | 5,096,993 |
| Accumulating | 66 Miyo Securities Pvt Ltd | 15,534,104 | 15,874,724 | 340,620 |
| Accumulating | 101 APPLE SECURITIES PRIVATE LIMITED | 13,072,752 | 13,072,752 | 0 |
| Distributing | 33 Dakshinkali Investment & Securities Pvt. Ltd. | 20,257,967 | 91,300 | 20,349,267 |
| Distributing | 35 Kohinoor Investment & Securities Pvt. Ltd. | 14,861,459 | 663,011 | 15,524,470 |
| Distributing | 47 Neev Securities Pvt. Ltd. | 12,070,362 | 2,606,924 | 14,677,286 |

#### SAHAS (5-day buy turnover: NPR 229,803,692)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 14 Nepal Stock House (PVT) Ltd. | 60,857,818 | 63,947,015 | 3,089,197 |
| Accumulating | 64 SUN SECURITIES PVT LTD | 21,173,531 | 22,759,533 | 1,586,002 |
| Accumulating | 58 Naasa Securities Co. Ltd. | 8,195,080 | 18,603,184 | 10,408,104 |
| Distributing | 57 Aryatara Investment & Securities | 41,482,436 | 3,479,250 | 44,961,687 |
| Distributing | 84 MILKY WAY SHARE BROKER COMPANY LTD | 9,339,050 | 7,469 | 9,346,519 |
| Distributing | 49 Online Securities Pvt. Ltd. | 9,059,970 | 852,758 | 9,912,729 |

#### LSL (5-day buy turnover: NPR 313,876,968)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 77 Nabil Stock Dealer Ltd. | 45,749,337 | 45,749,337 | 0 |
| Accumulating | 50 Cristal Kanchanjanga Securites Pvt. Ltd. | 25,433,758 | 31,576,718 | 6,142,960 |
| Accumulating | 49 Online Securities Pvt. Ltd. | 19,119,975 | 22,563,866 | 3,443,891 |
| Distributing | 14 Nepal Stock House (PVT) Ltd. | 68,036,698 | 14,829,230 | 82,865,928 |
| Distributing | 74 KALASH STOCK MARKET PVT. LTD. | 27,897,257 | 3,050,628 | 30,947,885 |
| Distributing | 42 Sani Securities Company Ltd. | 12,441,301 | 969,903 | 13,411,204 |

#### SIPD (5-day buy turnover: NPR 148,484,919)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 35 Kohinoor Investment & Securities Pvt. Ltd. | 3,569,152 | 4,261,120 | 691,968 |
| Accumulating | 58 Naasa Securities Co. Ltd. | 2,829,841 | 7,062,859 | 4,233,018 |
| Accumulating | 95 Magnet Securities and Investment Company Private Limited | 2,152,442 | 2,168,885 | 16,443 |
| Distributing | 38 Dipshikha Dhitopatra Karobar Co. Pvt Ltd. | 6,905,832 | 891,682 | 7,797,514 |
| Distributing | 52 Sundhara Securities Limited | 4,000,503 | 1,569,111 | 5,569,614 |
| Distributing | 92 Roadshow securities limited | 3,198,065 | 70,909,875 | 74,107,940 |

#### NMLBBL (5-day buy turnover: NPR 17,564,934)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 34 Vision Securities Pvt. Ltd | 1,961,879 | 2,132,183 | 170,304 |
| Accumulating | 49 Online Securities Pvt. Ltd. | 1,582,420 | 1,728,437 | 146,017 |
| Accumulating | 94 K.B.L. Securities Limited | 1,308,300 | 1,308,300 | 0 |
| Distributing | 29 Trisul Securities & Invt. Ltd. | 5,880,020 | 0 | 5,880,020 |
| Distributing | 74 KALASH STOCK MARKET PVT. LTD. | 2,692,461 | 0 | 2,692,461 |
| Distributing | 58 Naasa Securities Co. Ltd. | 1,885,970 | 1,453,976 | 3,339,945 |

#### NMFBS (5-day buy turnover: NPR 38,339,113)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 20 Sipla Securities Private Limited | 10,884,953 | 10,884,953 | 0 |
| Accumulating | 28 Shree Krishna Securities Ltd. | 3,398,769 | 4,991,348 | 1,592,579 |
| Accumulating | 34 Vision Securities Pvt. Ltd | 2,031,832 | 2,493,056 | 461,224 |
| Distributing | 33 Dakshinkali Investment & Securities Pvt. Ltd. | 16,378,421 | 116,010 | 16,494,431 |
| Distributing | 29 Trisul Securities & Invt. Ltd. | 7,529,097 | 58,065 | 7,587,162 |
| Distributing | 17 ABC Securities Private Limited | 2,869,954 | 303,588 | 3,173,542 |

#### DDBL (5-day buy turnover: NPR 85,215,773)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 6 Agrawal Securities (PVT) Ltd. | 17,126,759 | 17,586,999 | 460,240 |
| Accumulating | 4 Opal Securities Investment (PVT) Ltd. | 5,123,440 | 5,316,040 | 192,600 |
| Accumulating | 67 Property Wiard Limited | 3,914,600 | 4,250,000 | 335,400 |
| Distributing | 65 Sharepro Securities Private Limited | 30,622,764 | 35,008,868 | 65,631,632 |
| Distributing | 33 Dakshinkali Investment & Securities Pvt. Ltd. | 3,627,131 | 153,833 | 3,780,964 |
| Distributing | 62 Capital Max Securities Ltd | 1,244,200 | 119,472 | 1,363,672 |

#### NRIC (5-day buy turnover: NPR 64,774,442)

| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |
|---|---|---:|---:|---:|
| Accumulating | 20 Sipla Securities Private Limited | 8,564,960 | 8,564,960 | 0 |
| Accumulating | 4 Opal Securities Investment (PVT) Ltd. | 7,501,513 | 7,743,166 | 241,653 |
| Accumulating | 29 Trisul Securities & Invt. Ltd. | 6,473,023 | 6,554,595 | 81,572 |
| Distributing | 58 Naasa Securities Co. Ltd. | 29,909,299 | 3,551,067 | 33,460,366 |
| Distributing | 25 Sweta Securities Private Limited | 6,282,958 | 551,824 | 6,834,781 |
| Distributing | 50 Cristal Kanchanjanga Securites Pvt. Ltd. | 3,678,111 | 138,604 | 3,816,716 |

## Possible buy/sell signals (cautious, rule-based)

These are **screening signals** derived only from floorsheet flow/volume. They should be confirmed with price action, filings/news, and risk management.

| Signal | Symbol(s) | Evidence | Confidence / caveat |
|---|---|---|---|
| Liquidity spike watch | NMLBBL, NMFBS, SIPD, DDBL, NRIC | Turnover 2.65x–3.37x vs 20-day average on 2026-12-17 | Medium. Could be accumulation, distribution, or news-driven churn; needs price/announcement confirmation. |
| Concentrated accumulation watch | SHIVM, RFPL, NIMB, LSL, NRN, GBIME, TAMOR, SAHAS, NMLBBL, NMFBS, DDBL, NRIC | Visible broker net-buy concentration over last 5 days (see tables) | Low–Medium. Broker IDs can represent many clients; accumulation can reverse quickly. |
| Concentrated distribution watch | SHIVM, RSML, RFPL, NRN, GBIME, NRIC, DDBL | Visible broker net-sell concentration over last 5 days | Low–Medium. May indicate supply/profit-taking; not a standalone short signal. |
| Market-wide risk-off / low-liquidity caution | NEPSE overall | Turnover below 20-day avg for most recent sessions; -37.0% on 2026-12-17 | Medium. Low liquidity increases slippage and false breakouts. |
| Data-quality caution | 2025-12-01..03, repaired 2026 dates | Minor rounding mismatches (2025-12-01..03) and repaired missing/corrupt rows (2026 dates) | Use repaired files (current) for analysis; avoid older copies of those dates. |

## How to reproduce

```bash
# Data integrity checks
python3 Verify.py --step 2 --all --non-interactive

# Regenerate summaries for a repaired date
python3 DailySummary.py --date 2026-03-29 --force
```
