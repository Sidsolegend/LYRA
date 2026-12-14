"""Live JLC parts-library check for every JLC-assembled part: stock, basic/extended, PCBA type (Economic?), MPN, package."""
import csv, re, time, urllib.request, os, collections
V15 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = list(csv.DictReader(open(f"{V15}/kicad/jlc/lyra_ring_v15_bom_jlc.csv")))
ext = 0
for r in rows:
    c = r["LCSC"]; n = len(r["Designator"].split(","))
    req = urllib.request.Request(f"https://jlcpcb.com/partdetail/{c}", headers={"User-Agent": "Mozilla/5.0"})
    s = urllib.request.urlopen(req, timeout=40).read().decode("utf8", "ignore").replace('\\"', '"')
    m = re.search(r'\{"componentCode":"%s".*?"assemblyMode":"[^"]*"' % c, s)
    j = m.group(0) if m else ""
    g = lambda k: (re.search(r'"%s":"?([^,"]*)' % k, j) or [None, "?"])[1]
    pcba = re.search(r'PCBA Type</dt>.*?<span[^>]*>([^<]+)<', s)
    lib = g("componentLibraryType"); ext += lib == "expand"
    print(f"{c:10s} {g('componentModelEn'):24s} pkg={g('componentSpecificationEn'):14s} lib={lib:7s} jlcstock={g('overseasStockCount'):>8s} "
          f"need2boards={2*n:3d} PCBA={pcba.group(1) if pcba else '?':22s} refs={r['Designator']} BOMcomment={r['Comment']}")
    time.sleep(0.5)
print("extended (setup fee each):", ext)
