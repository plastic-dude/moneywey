# MoneyWey

**Money wey dey wait you.** One search across every dormant-account list Nigerian banks have published.

Under the CBN's July 2024 *Guidelines on Management of Dormant Accounts, Unclaimed Balances and Other Financial Assets*, every bank must publish accounts that have been untouched for 10+ years, six months before the money moves to the CBN's Unclaimed Balances Trust Fund. Each bank posts its own PDF or spreadsheet on its own site, so almost nobody ever checks. MoneyWey puts them in one place.

- 391,266 accounts from Access Bank, Fidelity, Stanbic IBTC, 9PSB, GTBank, Polaris, Standard Chartered and Sterling (24 Dec 2026)
- Family alerts: people leave up to five names and an email or WhatsApp number (`api/alert.js`, saved to Vercel Blob); `scripts/match_alerts.py` lists who to message after each refresh
- Search runs in the browser: names are never sent to a server
- Privacy by design: only what banks already published (name, bank, branch, account type, currency). Account numbers and balances are dropped
- Clear next steps for each status: still at the bank, moved to the CBN, or owner deceased

## How it works

`scripts/fetch_sources.sh` downloads each bank's list from `scripts/sources.json`, and `scripts/build_index.py` parses it into small JSON shards keyed by the first two letters of each name (`public/data/s/ad.json`). The page loads only the one shard a search needs, about 300 KB compressed at most, which keeps it light on data.

Run `./scripts/fetch_sources.sh` to refresh the lists; `public/` is a plain static site that deploys anywhere (Vercel, Netlify, GitHub Pages) with no build step.

## Adding a bank

Add its list to `scripts/sources.json`, write a small parser in `build_index.py`, and run `./scripts/fetch_sources.sh`. Zenith, FirstBank and Ecobank only offer their own lookup (linked on the site), UBA has published no dormant register, and Union Bank blocks automated downloads. Wema, FCMB, Keystone, Unity, Providus and the microfinance banks are next.

## Roadmap to revenue

1. **Free search** is the hook and the WhatsApp share loop.
2. **Alerts** (₦500/yr): get a message the day a new list names you or a family member.
3. **Claim pack** (₦2,000–₦5,000): the exact documents, branch, and a pre-filled letter for that bank, plus a checklist for families claiming for a late relative.
4. **Estate and legal partners**: referral fees from lawyers handling letters of administration.

Not affiliated with the CBN or any bank. A match is a lead: always confirm with the bank. To remove a name or report a missing list, open an issue.
