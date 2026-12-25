"""Parse published forgotten-money lists (bank dormant accounts, unclaimed dividends,
uncredited pensions) into a sharded, privacy-light search index.

Each record is [name, source index, detail index, category, currency]. The source says the
paying institution (bank, company or PFA) and its `kind` (bank | dividend | pension |
pension-employer). The detail index points into branches.json: a branch for bank records,
the unpaid dividend numbers for dividend records where the list gives them. Category is
I (personal), C (business) or E (estate of a late holder).
Only names and what the list already published are kept. Account numbers, amounts and
balances are dropped on purpose, even where a list published them.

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

ESTATE = re.compile(r"ESTATE OF|\bEST\.? OF\b|ESTATE LATE|\(DECD\)|\bDECD\b|\(DECEASED\)|\bDEC D\b|ADMOR|ADMINISTRATORS? OF")
def norm_cat(c):
    c = str(c or "").upper()
    if c == "E": return "E"
    if "CORP" in c or c in ("C", "PS", "SOLE PROPRIETOR", "PRIVATE COMPANY"): return "C"
    if c.startswith("IND") or c == "I" or "SAVINGS" in c or "INDIVIDUAL" in c: return "I"
    return ""

recs = []; seen = set(); branches = {}; dropped = collections.Counter()
INVIS = re.compile("[\u200b-\u200f\u2028-\u202e\u2060-\u2064\ufeff\u00ad]")
def add(name, src, branch="", cat="", cur=""):
    name = norm_name(INVIS.sub("", str(name or "")))
    if len(name) < 3 or not re.search(r"[A-Z]{2}", name) or len(name) > 90: dropped[src] += 1; return
    kind = SOURCES[src].get("kind", "bank")
    branch = norm_branch(branch) if kind == "bank" else re.sub(r"\s+", " ", str(branch or "")).strip()
    cur = str(cur or "").strip().upper()[:3]
    if cur == "NGN": cur = ""
    if ESTATE.search(name): cat = "E"
    toks = " ".join(sorted(re.findall(r"[A-Z0-9]+", name)))
    # banks: dedupe regardless of name order / punctuation, per bank + branch (across that
    # bank's lists); everything else: dedupe within each source
    key = (toks, SOURCES[src]["bank"], branch.upper(), cur) if kind == "bank" else (toks, src)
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

# ---------- dividend & pension parsers ----------
SEG = re.compile(r"\S+(?: \S+)*")
JUNK = re.compile(r"\b(HOLDER NAMES?|SHAREHOLDER NAMES?|S/N|S/NO|SECTION|COMPANIES AND|SHAREHOLDERS ARE|REGISTRARS?|PLEASE|HEREBY|UNCLAIMED|UNPAID|DIVIDENDS?|BOOKLET|PUBLISH|PAGE|LAST ?NAME|FIRST ?NAME|MIDDLE ?NAME|OTHER ?NAME|SURNAME|EMPLOYEE NAME|NAME OF PFA|PFA CODE|TRANSITIONAL|CONFIDENTIAL|SCHEDULE OF)\b|^(PUBLIC|#|W)$", re.I)
LOWER_PROSE = re.compile(r"\b(the|of|and|in|we|to|with|this|your|are|is|at|or)\b")
def ok_name(n):
    n = re.sub(r"\bN/A\b", "", n.replace("_", " ")).strip()
    return n and not JUNK.search(n) and not LOWER_PROSE.search(n) and re.search(r"[A-Za-z]{2}", n)
def segs(line): return [(m.start(), m.group()) for m in SEG.finditer(line)]

def p_numbered(strip_acct=False):
    """Numbered multi-column lists: a serial starts a name; a segment without a serial is a
    wrapped continuation of the record most recently started in that column."""
    def f(src):
        out = []; cols = []          # cols: [(serial_pos, record)]
        def start(pos, name):
            if strip_acct: name = re.sub(r"^\d+\s+", "", name)
            r = {"n": name, "w": 0}; out.append(r)
            for i, (p, _) in enumerate(cols):
                if abs(p - pos) <= 4: cols[i] = (pos, r); break
            else: cols.append((pos, r)); cols.sort(key=lambda x: x[0])
        for line in lines(src):
            line = INVIS.sub("", line.rstrip("\n").replace("\f", ""))
            pend = None
            for pos, sg in segs(line):
                if re.fullmatch(r"\d{1,6}\.?", sg): pend = pos; continue
                m = re.match(r"^(\d{1,6})\.?\s+(\D.*)$", sg) if not strip_acct or pend is None else None
                if pend is not None: start(pend, sg); pend = None
                elif m: start(pos, m.group(2))
                else:
                    if not re.search(r"[A-Za-z]{2}", sg) or JUNK.search(sg) or len(sg) > 40: continue
                    cand = [r for p, r in cols if p <= pos + 3]
                    if cand and cand[-1]["w"] < 2: cand[-1]["n"] += " " + sg; cand[-1]["w"] += 1
        for r in out:
            if ok_name(r["n"]): add(r["n"].replace("_", " "), src)
            else: dropped[src + ":junk"] += 1
    return f

def detail_of(labels):
    if not labels: return ""
    if all(l.isdigit() for l in labels):
        n = sorted(int(l) for l in labels); runs = []; a = b = n[0]
        for x in n[1:]:
            if x == b + 1: b = x
            else: runs.append((a, b)); a = b = x
        runs.append((a, b))
        txt = ", ".join(f"{a}" if a == b else f"{a}\u2013{b}" for a, b in runs)
    else: txt = ", ".join(labels)
    return ("Unpaid dividend no. " if len(labels) == 1 else "Unpaid dividends no. ") + txt

def p_xcols(label_re, fix=lambda l: l):
    """Name + X columns. X positions map to the dividend headers; partial rows are matched
    against the last complete row of the same block (columns drift between pages)."""
    lab = re.compile(label_re)
    def f(src):
        groups = []; ref = {}
        for line in lines(src):
            line = INVIS.sub("", line.rstrip("\n").replace("\f", ""))
            if "NAME" in line.upper() and len(lab.findall(line)) >= 2:
                ls = [(m.start(), fix(m.group(1))) for m in lab.finditer(line)]
                groups = []
                for p, l in ls:
                    if groups and p - groups[-1][-1][0] < 15: groups[-1].append((p, l))
                    else: groups.append([(p, l)])
                ref = {}; continue
            recs_ = []
            for pos, sg in segs(line):
                if re.fullmatch(r"X(?: X)*", sg):
                    if recs_: recs_[-1][1].extend(pos + 2 * i for i in range(len(sg.split())))
                    continue
                if re.fullmatch(r"\d{1,6}\.?", sg): continue
                recs_.append((re.sub(r"^\d{1,6}\.?\s+", "", sg), []))
            for name, xs in recs_:
                if not xs: continue
                if not ok_name(name): dropped[src + ":junk"] += 1; continue
                det = ""
                if groups:
                    gi = min(range(len(groups)), key=lambda i: abs(xs[0] - groups[i][0][0]) if xs[0] < groups[i][0][0] else max(0, xs[0] - groups[i][-1][0]))
                    g = groups[gi]
                    if len(xs) == len(g): det = detail_of([l for _, l in g]); ref[gi] = xs
                    elif len(xs) < len(g):
                        rp = ref.get(gi) or [p for p, _ in g]
                        det = detail_of(sorted({g[min(range(len(g)), key=lambda j: abs(rp[j] - x))][1] for x in xs}, key=lambda l: [p for p, q in g if q == l][0]))
                add(name, src, det)
    return f

def html_rows(src):
    import html as H
    s = open(os.path.join(RAW, SOURCES[src]["file"]), errors="ignore").read()
    for r in re.findall(r"<tr.*?</tr>", s, re.S | re.I):
        yield [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<td.*?</td>", r, re.S | re.I)]
def p_cs_royalex(src):
    hdr = None
    for c in html_rows(src):
        if "NAME" in c and "S/N" in c: hdr = c; continue
        if not hdr or not c or not c[0].isdigit(): continue
        ni = hdr.index("NAME"); name = c[ni] if ni < len(c) else ""
        labs = [hdr[i] for i in range(ni + 1, min(len(hdr), len(c))) if hdr[i].isdigit() and c[i].strip().upper() == "X"]
        add(name.strip('" '), src, detail_of(labs))
def p_cs_guinea(src):
    for c in html_rows(src):
        parts = [x for x in c if x]
        if not parts or not re.fullmatch(r"[\d,]+\.\d\d", parts[-1]): continue   # amount column, dropped
        name = " ".join(x for x in parts[:-1] if not re.fullmatch(r"[\d,.]+", x))
        add(name, src, "Unpaid dividend no. 9")

def p_pension(src):
    """Serial + name parts (LAST FIRST MIDDLE). Short unnumbered lines continue the last name."""
    last = None
    for line in lines(src):
        line = INVIS.sub("", line.rstrip("\n").replace("\f", ""))
        m = re.match(r"^\s*(\d{1,6})\.?\s*([^\d\s].*)$", line)
        if m:
            if last:
                if ok_name(last[0]): add(re.sub(r"\bN/A\b", "", last[0]).replace("_", " "), src)
                else: dropped[src + ":junk"] += 1
            last = [" ".join(re.sub(r"\*+", " ", m.group(2)).split()), 0]
        elif last and last[1] < 1 and re.fullmatch(r"\s{4,}[A-Za-z.'\- ]{2,30}", line) and not JUNK.search(line):
            last[0] += " " + line.strip(); last[1] += 1
    if last and ok_name(last[0]): add(re.sub(r"\bN/A\b", "", last[0]).replace("_", " "), src)

def p_pencom_emp(src):
    wb = openpyxl.load_workbook(os.path.join(RAW, SOURCES[src]["file"]), read_only=True)
    ws = wb[SOURCES[src]["sheet"]]; blank = 0
    for row in ws.iter_rows(min_row=3, values_only=True):
        if not row or row[1] is None: 
            blank += 1
            if blank > 200: break
            continue
        blank = 0
        add(str(row[1]).strip('" '), src, "", "C")       # amount column (row[2]) dropped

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
    "unilever_2024": p_numbered(), "pz_2025": p_numbered(), "sunu_2026": p_numbered(strip_acct=True),
    "guinness_2025": p_numbered(), "mayandbaker_2024": p_numbered(), "vitafoam_2026": p_numbered(),
    "chi_2019": p_numbered(), "foodconcepts_2025": p_numbered(),
    "eterna_2026": p_xcols(r"\b(\d{4}_\d+)\b", lambda l: f"{l.split('_')[1]} ({l.split('_')[0]})"),
    "okomu_2025": p_xcols(r"(?<=\s)(\d{2})(?=\s|$)"), "julius_berger_2025": p_xcols(r"(?<=\s)(4\d)(?=\s|$)"),
    "lafarge_2023": p_xcols(r"DIV\. (\d+)"),
    "royalex_2024": p_cs_royalex, "guinea_ins_div9": p_cs_guinea,
    "stanbicpension_2026": p_pension,
}
for k, v in SOURCES.items():
    if k.startswith("penop_"): PARSERS[k] = p_pension
    if k.startswith("pencom_emp_"): PARSERS[k] = p_pencom_emp
failed = {}
for k in SOURCES:
    if k not in PARSERS: sys.exit(f"no parser for {k}")
    for attempt in (1, 2):           # a parser that fails twice is skipped, the build goes on
        mark = len(recs); seen_mark = set(seen)
        try: PARSERS[k](k); failed.pop(k, None); break
        except FileNotFoundError as e: print("missing", k, e, file=sys.stderr); failed[k] = "file missing"; break
        except Exception as e:
            del recs[mark:]; seen.clear(); seen.update(seen_mark)
            failed[k] = f"{type(e).__name__}: {e}"; print("parser failed", k, attempt, e, file=sys.stderr)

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
KEYS = ("bank", "list", "status", "url", "help", "category", "kind", "registrar", "as_of")
srcs = [{k2: v[k2] for k2 in KEYS if k2 in v} | {"id": k, "count": per.get(k, 0)} for k, v in SOURCES.items()]
for s_ in srcs: s_.setdefault("kind", "bank")
banks = {}
for s in srcs:
    if s["kind"] == "bank": banks.setdefault(s["bank"], s["category"])
kinds = collections.Counter(); inst = collections.defaultdict(set)
for s in srcs: kinds[s["kind"]] += s["count"]; inst[s["kind"]].add(s["bank"])
estates = sum(1 for r in recs if r[3] == "E")
meta = {"total": len(recs), "banks": len(banks), "categories": dict(collections.Counter(banks.values())),
        "kinds": {k: {"records": kinds[k], "institutions": len(inst[k])} for k in ("bank", "dividend", "pension", "pension-employer")},
        "estates": estates, "split": SPLIT, "sources": srcs, "built": os.environ.get("BUILT", "")}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
print(len(recs), "records,", len(banks), "banks,", len(shards), "shards,", len(branches), "details,", estates, "estates")
print("by kind:", {k: v for k, v in meta["kinds"].items()})
for s in srcs: print(f"  {s['id']:34} {s['kind']:17} {s['count']:>8}")
print("dropped:", dict(dropped))
if failed: print("SKIPPED (parser failed twice or file missing):", failed)
