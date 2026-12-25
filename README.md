# MoneyWey

**Money wey dey wait you.** One search across the forgotten-money lists published in Nigeria: dormant bank accounts, unclaimed dividends and uncredited pensions.

- **Bank accounts.** Under the CBN's July 2024 *Guidelines on Management of Dormant Accounts, Unclaimed Balances and Other Financial Assets*, every bank must publish accounts untouched for 10+ years, six months before the money moves to the CBN's Unclaimed Balances Trust Fund.
- **Unclaimed dividends.** Listed companies publish shareholders who never collected dividends (CAMA s.429), usually with the annual report.
- **Uncredited pensions.** Pension fund administrators (via PenOp) publish workers whose contributions sit in the Transitional Contribution Fund, and PenCom publishes employers whose remittances never reached staff RSAs.

Each bank, company or PFA posts its own PDF or spreadsheet on its own site, so almost nobody ever checks. MoneyWey puts them in one place.

1,409,983 names (25 Dec 2026):

| Kind | Records | Institutions |
|---|---:|---:|
| Bank dormant accounts | 849,684 | 12 banks |
| Unclaimed dividends | 329,849 | 14 companies |
| Uncredited pensions (workers) | 165,579 | 15 PFAs (PenOp lists, Sept 2023, + Stanbic IBTC Pension, Oct 2026) |
| Uncredited pensions (employers) | 64,871 | 17 PFAs (PenCom 2026 list) |

- Banks, by CBN licence: Commercial: Access Bank, Citibank Nigeria, Fidelity, GTBank, Polaris, Stanbic IBTC, Standard Chartered, Sterling · Non-interest: LOTUS Bank · Merchant: FSDH · Microfinance: Advans La Fayette MFB · Payment service: 9PSB
- Dividends, with registrar: Unilever, Eterna, Julius Berger (Greenwich) · PZ Cussons (First Registrars) · SUNU Assurances (Crescent) · Guinness, May & Baker (Veritas) · Vitafoam, Consolidated Hallmark Insurance, Food Concepts (Meristem) · Okomu, Guinea Insurance, Royal Exchange, Lafarge Africa (CardinalStone)
- Not included: Newrest ASL's 2025 list (scanned image, needs OCR); Food Concepts' 2024 list (superseded by 2025)
- Search is name-order tolerant ("Emmanuel Omeje" finds "OMEJE, EMMANUEL"), names are normalised (case, spacing, titles like MR/MRS/DR, salary-account tags) and de-duplicated (per bank and branch for banks, within each list otherwise)
- Estates of late holders ("ESTATE OF", "EST OF", "(DECD)", "DEC D", "ADMOR") are tagged so families see the next-of-kin route
- Filter results by All / Banks / Dividends / Pensions; every result says who to contact: the bank, the named registrar (plus the SEC non-mandated dividends search), the named PFA (with RSA PIN), or the employer's HR/PFA
- Family alerts: people leave up to five names and an email or WhatsApp number (`api/alert.js`, saved to Vercel Blob); `scripts/match_alerts.py` lists who to message after each refresh
- Search runs in the browser: names are never sent to a server
- Privacy by design: only what each list already published (name, institution, branch or unpaid dividend numbers, account type, currency). Account numbers, amounts and balances are dropped, even where a list includes them (SUNU account numbers, Guinea Insurance amounts, PenCom employer amounts, bank NUBANs and balances)
- MoneyWey never asks for a PIN or OTP and never charges for access to your own money

## How it works

`scripts/fetch_sources.sh` downloads every list in `scripts/sources.json` (each entry names its `url`, local `file`, `status`, `category` and `kind` (`bank` | `dividend` | `pension` | `pension-employer`); dividend entries add `registrar` and `as_of`; PenCom employer entries add the xlsx `sheet`), converts PDFs with `pdftotext -layout`, and `scripts/build_index.py` parses them into small JSON shards keyed by the first two letters of each name word (`public/data/s/ad.json`); the busiest prefixes are split by three letters (`ade.json`, listed under `split` in `meta.json`). Each record is `[name, source, detail, category, currency]`: `source` indexes `meta.sources` (the paying institution: bank, company or PFA, plus its kind), `detail` indexes `public/data/branches.json` (a branch for banks, unpaid dividend numbers for dividends where the list marks them), and category is `I` personal, `C` business or `E` estate. `meta.json` also carries counts by kind. The page loads only the one shard a search needs, about 500 KB compressed at most. The record counts by kind on the page come from `meta.json`.

The shards (`public/data/s/`) are build output and are not committed: run `./scripts/fetch_sources.sh` to regenerate them before deploying. `meta.json` and `branches.json` are committed as a record of each build.

Run `./scripts/fetch_sources.sh` to refresh the lists; `public/` is then a plain static site that deploys anywhere with no build step.

## Adding a list

Add it to `scripts/sources.json` (with `file`, `kind`, and `category` for banks or `registrar` and `as_of` for dividends), map it to a parser in `PARSERS` in `build_index.py` (reusable ones: `p_numbered` for numbered multi-column name lists, `p_xcols` for name + X dividend columns, `p_pension` for serial + name parts), and run `./scripts/fetch_sources.sh`. A parser that fails twice is skipped and reported; the rest of the build goes on.

Not covered yet: Zenith, FirstBank, Abbey and Sofri Trust MFB only offer a search box (linked on the site); Union Bank's PDF sits behind a bot wall; Ecobank, UBA, Wema, FCMB, Keystone, ProvidusUnity, Jaiz, TAJ, SunTrust, Globus, Parallex, Optimus, PremiumTrust, Signature, Coronation, Rand, Greenwich, Nova and the digital MFBs (Moniepoint, OPay, Kuda, PalmPay, FairMoney, VFD, Carbon and others) had no downloadable list we could find; Letshego MFB's list exists but its server timed out; mortgage banks and development banks (BOI, BOA, NEXIM, FMBN) have published none. NAMB and MBAN host no dormant lists for their members.

## Roadmap to revenue

1. **Free search** is the hook and the WhatsApp share loop.
2. **Alerts** (₦500/yr): get a message the day a new list names you or a family member.
3. **Claim pack** (₦2,000–₦5,000): the exact documents, branch, and a pre-filled letter for that bank, plus a checklist for families claiming for a late relative.
4. **Estate and legal partners**: referral fees from lawyers handling letters of administration.

Not affiliated with the CBN, SEC, PenCom or any bank, company, registrar or PFA. A match is a lead: always confirm with the bank. To remove a name or report a missing list, open an issue.
