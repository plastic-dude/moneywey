"""Parse banks' published dormant-account lists into a sharded, privacy-light search index.
Only names, bank, branch, account category and currency are kept. Account numbers and balances are dropped on purpose."""
import re, json, os, sys, collections, openpyxl
RAW = sys.argv[1] if len(sys.argv) > 1 else "raw"
OUT = sys.argv[2] if len(sys.argv) > 2 else "public/data"
SOURCES = json.load(open(os.path.join(os.path.dirname(__file__), "sources.json")))
recs = []; seen = set()
SRC_IDX = {k: i for i, k in enumerate(SOURCES)}
def add(name, src, branch="", cat="", cur=""):
    name = re.sub(r"\s+", " ", str(name or "")).strip().upper()
    if len(name) < 3 or not re.search(r"[A-Z]{2}", name): return
    branch = re.sub(r"\s*-\s*NG\d+$", "", re.sub(r"\s+", " ", str(branch or "")).strip(), flags=re.I).title()
    branch = re.sub(r"\s+Branch$", "", branch)
    cat = "C" if str(cat).upper().startswith("CORP") else ("I" if str(cat).upper().startswith("IND") else "")
    key = (name, SOURCES[src]["bank"], branch, cur)
    if key in seen: return
    seen.add(key); recs.append([name, SRC_IDX[src], branch, cat, cur])
def cols(line): return [c for c in re.split(r"\s{2,}", line.strip()) if c]
def parse_access(path, src):
    for line in open(path, errors="ignore"):
        c = cols(line)
        if len(c) >= 5 and c[0].isdigit() and "ACCESS" in c[3].upper(): add(c[1], src, c[4], c[2])
def parse_cdms(path, src):
    for line in open(path, errors="ignore"):
        c = cols(line)
        if len(c) >= 4 and c[-2].upper() in ("CORPORATE", "INDIVIDUAL"):
            add(c[0], src, c[-1], c[-2])
            if c[1] != c[0] and c[-2].upper()=="CORPORATE" and len(c)==4: add(c[1], src, c[-1], "IND")
def parse_sc(path, src):
    for line in open(path, errors="ignore"):
        m = re.match(r"\s*\d+\s+(.+?)\s{2,}(NGN|USD|EUR|GBP)\s+\S+\s*(.*)", line)
        if m: add(m.group(1), src, m.group(3) or "", "", m.group(2))
def parse_xlsx(path, src, name_hdr, cur_hdr=None, branch_hdr=None):
    wb = openpyxl.load_workbook(path, read_only=True)
    for ws in wb.worksheets:
        hdr = None
        for row in ws.iter_rows(values_only=True):
            vals = [str(v).strip().upper() if v is not None else "" for v in row]
            if hdr is None:
                if name_hdr in vals: hdr = vals
                continue
            g = lambda h: row[hdr.index(h)] if h and h in hdr else ""
            add(g(name_hdr), src, g(branch_hdr), "", g(cur_hdr) or "")
def parse_fidelity(path, src):
    for line in open(path, errors="ignore"):
        c = cols(line)
        if len(c) == 3 and c[1].upper() in ("CORPORATE", "INDIVIDUAL"): add(c[0], src, c[2], c[1])
def parse_polaris(path, src):
    for line in open(path, errors="ignore"):
        m = re.match(r"\s*\d+\s+Polaris\s+(.*)", line, re.I)
        if not m: continue
        c = cols(m.group(1))
        if len(c) >= 3: add(c[1], src, c[0])
P = lambda f: os.path.join(RAW, f)
parse_access(P("access_q1_2026.txt"), "access_q1_2026")
parse_access(P("access_jan_jun_2026.txt"), "access_jan_jun_2026")
parse_cdms(P("access_cdms.txt"), "access_cdms")
parse_sc(P("stanchart.txt"), "stanchart_sep_2026")
parse_xlsx(P("gtbank_q2_2026.xlsx"), "gtbank_q2_2026", "ACCOUNT NAME", "CURRENCY")
parse_xlsx(P("sterling_jan2027.xlsx"), "sterling_jan_2027", "ACCOUNT NAME", None, "BRANCH")
parse_xlsx(P("9psb_sep2026.xlsx"), "9psb_sep_2026", "ACCOUNT NAME")
parse_fidelity(P("fidelity_2025.txt"), "fidelity_2025")
parse_polaris(P("polaris_q4_2024.txt"), "polaris_q4_2024")
parse_xlsx(P("stanbic_10y.xlsx"), "stanbic_10y", "ACCOUNT NAME", None, "ADDRESS")
parse_xlsx(P("stanbic_sep2026.xlsx"), "stanbic_sep_2026", "ACCOUNT NAME", None, "BRANCH")
STOP = {"LTD","LIMITED","NIG","NIGERIA","AND","THE","OF","ENT","ENTERPRISES","VENTURES","INTL","INTERNATIONAL","CO","COY","PLC","MR","MRS","LATE","ESTATE"}
shards = collections.defaultdict(list)
for i, r in enumerate(recs):
    toks = {t for t in re.findall(r"[A-Z]{3,}", r[0]) if t not in STOP}
    for k in {t[:2] for t in toks}: shards[k].append(i)
os.makedirs(os.path.join(OUT, "s"), exist_ok=True)
for k, ids in shards.items():
    json.dump([recs[i] for i in ids], open(os.path.join(OUT, "s", k.lower()+".json"), "w"), separators=(",", ":"))
per = collections.Counter(list(SOURCES)[r[1]] for r in recs)
meta = {"total": len(recs), "sources": [dict(v, id=k, count=per.get(k,0)) for k,v in SOURCES.items()], "built": os.environ.get("BUILT","")}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
print(len(recs), dict(per), len(shards))
