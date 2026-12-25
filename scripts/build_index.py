"""Parse banks' published dormant-account lists into a sharded, privacy-light search index.

Only names, bank, branch, account category and currency are kept. Account numbers and
balances are dropped on purpose, even where a bank published them.

Usage: python3 scripts/build_index.py RAW_DIR OUT_DIR
Each source in scripts/sources.json names its downloaded `file`; PDFs are read from the
matching .txt made by `pdftotext -layout`.
"""
import re, json, os, sys, collections, openpyxl

RAW = sys.argv[1] if len(sys.argv) > 1 else "raw"
OUT = sys.argv[2] if len(sys.argv) > 2 else "public/data"
SOURCES = json.load(open(os.path.join(os.path.dirname(__file__), "sources.json")),
                    object_pairs_hook=collections.OrderedDict)
SRC_IDX = {k: i for i, k in enumerate(SOURCES)}

# ---------- normalisation ----------
TITLES = {"MR", "MRS", "MISS", "MS", "DR", "ENGR", "PROF", "REV", "BARR", "MADAM", "MASTER", "SIR"}
SUFFIX_JUNK = re.compile(r"\s*\((?:SAL|SALARY|SALRY|SAL\.?\s*A/?C|A/?C)[^)]*\)?\s*$|\s+SAL\.?\s*A/?C\.?$")

def norm_name(raw):
    n = str(raw or "").upper().replace("\u00a0", " ")
    n = re.sub(r"[\r\n\t]+", " ", n)
    n = SUFFIX_JUNK.sub("", n)
    n = re.sub(r"\(\s*(MRS?|MISS|MS|DR)\.?\s*\)", " ", n)       # "(MRS)"
    n = re.sub(r"(?<=\s)\.(?=\s)", " ", n)                          # "AMINA . IBRAHIM"
    n = re.sub(r"\s*,\s*", ", ", n)                                  # "OMEJE , EMMANUEL"
    n = re.sub(r"\s+", " ", n).strip(" ,.-")
    toks = n.split(" ")
    while len(toks) > 2 and toks[0].strip(".,") in TITLES: toks.pop(0)
    while len(toks) > 2 and toks[-1].strip(".,") in TITLES: toks.pop()
    return " ".join(toks).strip(" ,")

def norm_branch(b):
    b = re.sub(r"\s+", " ", str(b or "")).strip()
    b = re.sub(r"^\d{3,6}\s*-\s*", "", b)                           # "00140-CHALLENGE"
    b = re.sub(r"\s*-\s*NG\d+$", "", b, flags=re.I)
    b = re.sub(r"\s+(Branch|Brc|Brn|Br)\.?$", "", b, flags=re.I).strip(" ,-")
    return b.title() if b else ""

def norm_cat(c):
    c = str(c or "").upper()
    if "CORP" in c or c in ("C", "PS", "SOLE PROPRIETOR", "PRIVATE COMPANY"): return "C"
    if c.startswith("IND") or c == "I" or "SAVINGS" in c or "INDIVIDUAL" in c: return "I"
    return ""

recs = []; seen = set(); branches = {}; dropped = collections.Counter()
def add(name, src, branch="", cat="", cur=""):
    name = norm_name(name)
    if len(name) < 3 or not re.search(r"[A-Z]{2}", name) or len(name) > 90: dropped[src] += 1; return
    branch = norm_branch(branch); cur = str(cur or "").strip().upper()[:3]
    if cur == "NGN": cur = ""
    # dedupe regardless of name order / punctuation, per bank + branch
    key = (" ".join(sorted(re.findall(r"[A-Z0-9]+", name))), SOURCES[src]["bank"], branch.upper(), cur)
    if key in seen: dropped[src + ":dupe"] += 1; return
    seen.add(key)
    bi = branches.setdefault(branch, len(branches))
    recs.append([name, SRC_IDX[src], bi, norm_cat(cat), cur])

# ---------- parsers ----------
def cols(line): return [c for c in re.split(r"\s{2,}", line.strip()) if c]
def txt(src): return os.path.join(RAW, re.sub(r"\.pdf$", ".txt", SOURCES[src]["file"]))
def lines(src): return open(txt(src), errors="ignore")

def p_access(src):
    for line in lines(src):
        c = cols(line)
        if len(c) >= 5 and c[0].isdigit() and "ACCESS" in c[3].upper(): add(c[1], src, c[4], c[2])
def p_cdms(src):
    for line in lines(src):
        c = cols(line)
        if len(c) >= 4 and c[-2].upper() in ("CORPORATE", "INDIVIDUAL"):
            add(c[0], src, c[-1], c[-2])
            if c[1] != c[0] and c[-2].upper() == "CORPORATE" and len(c) == 4: add(c[1], src, c[-1], "IND")
def p_sc(src):
    for line in lines(src):
        m = re.match(r"\s*\d+\s+(.+?)\s{2,}(NGN|USD|EUR|GBP)\s+\S+\s*(.*)", line)
        if m: add(m.group(1), src, m.group(3) or "", "", m.group(2))
def xlsx_rows(src, name_hdr):
    wb = openpyxl.load_workbook(os.path.join(RAW, SOURCES[src]["file"]), read_only=True)
    for ws in wb.worksheets:
        hdr = None
        for row in ws.iter_rows(values_only=True):
            vals = [str(v).strip().upper() if v is not None else "" for v in row]
            if hdr is None:
                if name_hdr in vals: hdr = vals
                continue
            yield lambda h: (row[hdr.index(h)] if h and h in hdr and hdr.index(h) < len(row) else "")
def p_xlsx(name_hdr, cur_hdr=None, branch_hdr=None):
    def f(src):
        for g in xlsx_rows(src, name_hdr): add(g(name_hdr), src, g(branch_hdr), "", g(cur_hdr) or "")
    return f
def p_fidelity(src):
    for line in lines(src):
        c = cols(line)
        if len(c) == 3 and c[1].upper() in ("CORPORATE", "INDIVIDUAL"): add(c[0], src, c[2], c[1])
def p_polaris(src):
    for line in lines(src):
        m = re.match(r"\s*\d+\s+Polaris\s+(.*)", line, re.I)
        if not m: continue
        c = cols(m.group(1))
        if len(c) >= 3: add(c[1], src, c[0])

STANBIC_REC = re.compile(r"^\s*(\d+)\s+(.*?)\s+(CURRENT|SAVINGS|DOMICILIARY|CALL|FIXED|TERM|SALARY|JOINT|CORPORATE|INDIVIDUAL)\b\s*(BANK)?\s*(.*)$")
STANBIC_BAD = re.compile(r"\b(CURRENT|SAVINGS|ACCOUNT -|BANK|STANBIC|IBTC)\b|\s{3,}")
def p_stanbic_pdf(src):
    """1,520-page register; names wrap onto the line(s) above the S/N line. Branch
    addresses interleave between rows, so they are left out rather than guessed."""
    pre = []
    for line in lines(src):
        line = line.rstrip("\n")
        if not line.strip() or "ACCOUNT NAME" in line or line.strip() in ("ACCOUNT", "TYPE"): continue
        m = STANBIC_REC.match(line)
        if m:
            name = " ".join(pre + [m.group(2).strip()]); pre = []
            if STANBIC_BAD.search(name) or len(re.findall(r"\d", name)) > 3 or len(name) > 60:
                dropped[src + ":unclean"] += 1; continue
            add(name, src, "", "IND" if m.group(3) != "CORPORATE" else "CORP")
            continue
        i = line.find("STANBIC IBTC")
        if i >= 0:
            if line[:i].strip(): pre.append(line[:i].strip())
            continue
        if len(line) - len(line.lstrip()) < 30: pre.append(line.strip())
def p_citi(src):
    for line in lines(src):
        m = re.match(r"\s*\d+\s+(.+?)\s+(CURRENT|SAVINGS|DOMICILIARY|DRAFT\S*|CLOSED\S*)\s+CITIBANK NIGERIA LTD\s+(.*)", line)
        if m: add(m.group(1), src, m.group(3))
def p_lotus(src):
    for r in json.load(open(os.path.join(RAW, SOURCES[src]["file"]))):
        t = r.get("accountType") or ""
        add(r.get("accountName"), src, r.get("branchName"), "CORP" if "Corporate" in t else "IND", "")
def p_fsdh(src):
    for line in lines(src):
        m = re.match(r"^(\S.*?)\s{2,}([IC])\s+FSDH MB\s+\d+", line)
        if m: add(m.group(1), src, "Head Office", m.group(2))
def p_advans(src):
    for line in lines(src):
        m = re.match(r"^\s*(\d+)\s+(.+?)\s{2,}(Individual|Corporate|PS)\s+ADVANS LA FAYETTE MICROFINANCE BANK LIMITED\s+(\S+)", line)
        if m: add(m.group(2), src, m.group(4), m.group(3))

PARSERS = {
    "access_q1_2026": p_access, "access_jan_jun_2026": p_access, "access_cdms": p_cdms,
    "access_v2_6m": p_access, "access_remitted": p_access,
    "gtbank_q2_2026": p_xlsx("ACCOUNT NAME", "CURRENCY"),
    "sterling_jan_2027": p_xlsx("ACCOUNT NAME", None, "BRANCH"),
    "stanchart_sep_2026": p_sc, "9psb_sep_2026": p_xlsx("ACCOUNT NAME"),
    "fidelity_2025": p_fidelity, "polaris_q4_2024": p_polaris,
    "stanbic_10y": p_xlsx("ACCOUNT NAME", None, "ADDRESS"),
    "stanbic_sep_2026": p_xlsx("ACCOUNT NAME", None, "BRANCH"),
    "stanbic_10y_pdf": p_stanbic_pdf, "citi_sep_2026": p_citi, "lotus_2026": p_lotus,
    "fsdh_dec_2026": p_fsdh, "advans_2026": p_advans,
}
for k in SOURCES:
    if k not in PARSERS: sys.exit(f"no parser for {k}")
    try: PARSERS[k](k)
    except FileNotFoundError as e: print("missing", k, e, file=sys.stderr)

# ---------- shards ----------
STOP = {"LTD","LIMITED","NIG","NIGERIA","AND","THE","OF","ENT","ENTERPRISES","VENTURES","INTL","INTERNATIONAL","CO","COY","PLC","MR","MRS","LATE","ESTATE","ACCT","ACCOUNT"}
# Shard by the first two letters of each name word; a two-letter shard that would be
# heavy on mobile data is split by three letters instead (listed in meta "split").
tok_of = [{t for t in re.findall(r"[A-Z]{3,}", r[0].replace("'", "")) if t not in STOP} for r in recs]
size2 = collections.Counter()
for i, toks in enumerate(tok_of):
    for k in {t[:2] for t in toks}: size2[k] += len(recs[i][0]) + 16
SPLIT = sorted(k for k, n in size2.items() if n > 1_200_000)
shards = collections.defaultdict(list)
for i, toks in enumerate(tok_of):
    for k in {t[:3] if t[:2] in SPLIT else t[:2] for t in toks}: shards[k].append(i)
import shutil
shutil.rmtree(os.path.join(OUT, "s"), ignore_errors=True)
os.makedirs(os.path.join(OUT, "s"), exist_ok=True)
for k, ids in shards.items():
    json.dump([recs[i] for i in ids], open(os.path.join(OUT, "s", k.lower() + ".json"), "w"), separators=(",", ":"), ensure_ascii=False)
json.dump(list(branches), open(os.path.join(OUT, "branches.json"), "w"), separators=(",", ":"), ensure_ascii=False)
per = collections.Counter(list(SOURCES)[r[1]] for r in recs)
srcs = [{k2: v[k2] for k2 in ("bank", "list", "status", "url", "help", "category")} | {"id": k, "count": per.get(k, 0)} for k, v in SOURCES.items()]
banks = {}
for s in srcs: banks.setdefault(s["bank"], s["category"])
meta = {"total": len(recs), "banks": len(banks), "categories": dict(collections.Counter(banks.values())),
        "split": SPLIT, "sources": srcs, "built": os.environ.get("BUILT", "")}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
print(len(recs), "records,", len(banks), "banks,", len(shards), "shards,", len(branches), "branches")
for s in srcs: print(f"  {s['id']:22} {s['count']:>8}")
print("dropped:", dict(dropped))
