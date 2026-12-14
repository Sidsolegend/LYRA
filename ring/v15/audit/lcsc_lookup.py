"""Look up every LCSC C-number (JLC BOM + hand parts + LCSC order) live on LCSC's public product API."""
import csv, json, sys, time, urllib.request, os
V15 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
codes = {}
for r in csv.DictReader(open(f"{V15}/kicad/jlc/lyra_ring_v15_bom_jlc.csv")):
    codes.setdefault(r["LCSC"], []).append(f"JLC:{r['Designator']} {r['Comment']} {r['Footprint']}")
for r in csv.DictReader(open(f"{V15}/kicad/jlc/hand_parts_lcsc.csv")):
    codes.setdefault(r["LCSC"], []).append(f"HAND:{r['Refs']} {r['Part']} {r['Footprint']} qty{r['Qty (3 rings + spares)']}")
for r in csv.DictReader(open(f"{V15}/lcsc_order.csv")):
    codes.setdefault(r["LCSC Part Number"], []).append(f"ORDER qty{r['Quantity']} {r['Description']}")
out = {}
for c, uses in codes.items():
    url = f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={c}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=30))["result"]
    except Exception as e:
        r = None; print(c, "LOOKUP FAILED", e)
    out[c] = {"uses": uses, "lcsc": r}
    if r:
        attrs = {a.get("paramNameEn"): a.get("paramValueEn") for a in (r.get("paramVOList") or [])}
        price = r["productPriceList"][0] if r.get("productPriceList") else {}
        print(f"{c:10s} {r['productModel']:24s} {r.get('brandNameEn','')[:14]:14s} pkg={r.get('encapStandard')} stock={r.get('stockNumber')} "
              f"min={r.get('minBuyNumber')} mult={r.get('productArrange') or ''}/{r.get('split')} p1=${price.get('usdPrice')}@{price.get('ladder')}")
        keys = [k for k in attrs if k and any(s in k.lower() for s in ("capac","resist","toler","voltage","induct","frequen","load","power","current","color","forward","temperature coef"))]
        print("           ", "; ".join(f"{k}={attrs[k]}" for k in keys)[:300])
        for u in uses: print("            use:", u)
    time.sleep(0.4)
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "/dev/null", "w"), indent=1)
