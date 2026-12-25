# MoneyWey

**Money wey dey wait you.** One search across every dormant-account list Nigerian banks have published.

Under the CBN's July 2024 *Guidelines on Management of Dormant Accounts, Unclaimed Balances and Other Financial Assets*, every bank must publish accounts that have been untouched for 10+ years, six months before the money moves to the CBN's Unclaimed Balances Trust Fund. Each bank posts its own PDF or spreadsheet on its own site, so almost nobody ever checks. MoneyWey puts them in one place.

- 849,684 accounts from 12 institutions (25 Dec 2026), each tagged with its CBN licence category:
  - Commercial: Access Bank, Citibank Nigeria, Fidelity, GTBank, Polaris, Stanbic IBTC, Standard Chartered, Sterling
  - Non-interest: LOTUS Bank
  - Merchant: FSDH Merchant Bank
  - Microfinance: Advans La Fayette MFB
  - Payment service: 9PSB
- Search is name-order tolerant ("Emmanuel Omeje" finds "OMEJE, EMMANUEL"), names are normalised (case, spacing, titles like MR/MRS/DR, salary-account tags) and de-duplicated per bank and branch
- Family alerts: people leave up to five names and an email or WhatsApp number (`api/alert.js`, saved to Vercel Blob); `scripts/match_alerts.py` lists who to message after each refresh
- Search runs in the browser: names are never sent to a server
- Privacy by design: only what banks already published (name, bank, branch, account type, currency). Account numbers and balances are dropped
- Clear next steps for each status: still at the bank, moved to the CBN, or owner deceased

## How it works

`scripts/fetch_sources.sh` downloads every list in `scripts/sources.json` (each entry names its `url`, local `file`, `status` and `category`), converts PDFs with `pdftotext -layout`, and `scripts/build_index.py` parses them into small JSON shards keyed by the first two letters of each name word (`public/data/s/ad.json`); the busiest prefixes are split by three letters (`ade.json`, listed under `split` in `meta.json`). Branch names live once in `public/data/branches.json`. The page loads only the one shard a search needs, about 500 KB compressed at most. Bank and record counts on the page come from `meta.json`.

The shards (`public/data/s/`) are build output and are not committed: run `./scripts/fetch_sources.sh` to regenerate them before deploying. `meta.json` and `branches.json` are committed as a record of each build.

Run `./scripts/fetch_sources.sh` to refresh the lists; `public/` is then a plain static site that deploys anywhere with no build step.

## Adding a bank

Add its list to `scripts/sources.json` (with `file` and `category`), add a parser to `PARSERS` in `build_index.py`, and run `./scripts/fetch_sources.sh`.

Not covered yet: Zenith, FirstBank, Abbey and Sofri Trust MFB only offer a search box (linked on the site); Union Bank's PDF sits behind a bot wall; Ecobank, UBA, Wema, FCMB, Keystone, ProvidusUnity, Jaiz, TAJ, SunTrust, Globus, Parallex, Optimus, PremiumTrust, Signature, Coronation, Rand, Greenwich, Nova and the digital MFBs (Moniepoint, OPay, Kuda, PalmPay, FairMoney, VFD, Carbon and others) had no downloadable list we could find; Letshego MFB's list exists but its server timed out; mortgage banks and development banks (BOI, BOA, NEXIM, FMBN) have published none. NAMB and MBAN host no dormant lists for their members.

## Roadmap to revenue

1. **Free search** is the hook and the WhatsApp share loop.
2. **Alerts** (₦500/yr): get a message the day a new list names you or a family member.
3. **Claim pack** (₦2,000–₦5,000): the exact documents, branch, and a pre-filled letter for that bank, plus a checklist for families claiming for a late relative.
4. **Estate and legal partners**: referral fees from lawyers handling letters of administration.

Not affiliated with the CBN or any bank. A match is a lead: always confirm with the bank. To remove a name or report a missing list, open an issue.
