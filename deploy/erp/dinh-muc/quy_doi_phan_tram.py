#!/usr/bin/env python3
"""Quy đổi các dòng "%" của định mức TT 38/2026 thành tiền để ERP cộng được.

ERP 20.9.0 nhân hao phí × giá theo tên tài nguyên, nên không tính được dòng
"Vật liệu khác 5%" hay "Máy khác 2%". Script này đổi mỗi dòng % thành một thành phần
"<tên> <p>% (đồng)", đơn vị "đồng", hao phí = p% × tổng tiền nhóm gốc của chính công tác đó:
  - Vật liệu khác, Vật liệu phụ: p% × tổng tiền vật liệu (không tính dòng %)
  - Máy khác: p% × tổng tiền máy (không tính dòng %)
  - Nhân công khác: p% × tổng tiền nhân công
Mỗi tên "<tên> <p>% (đồng)" có giá 1 đ/đồng trong bảng giá. Tỷ lệ % nằm trong tên,
nên chạy lại script sau mỗi lần đổi giá sẽ tính lại hao phí (idempotent).

  Thử offline:  python3 quy_doi_phan_tram.py --offline items.json prices.json
  Trên ERP:     OE_URL=... OE_EMAIL=... OE_PASSWORD=... \
                python3 quy_doi_phan_tram.py --prices bang-gia.json [--dry-run]

Chỉ đụng vùng VN_TT38_2026. Chỉ dùng thư viện chuẩn. Không in mật khẩu hay token.
"""
import json, os, re, sys, collections, urllib.parse, urllib.request

REGION = "VN_TT38_2026"
BASE = {"vật liệu khác": "material", "vật liệu phụ": "material",
        "máy khác": "equipment", "nhân công khác": "labor"}
CONV = re.compile(r"^(.+?) ([\d.]+)% \(đồng\)$")


def key(name):
    return "name:" + " ".join(name.lower().split())


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        return None


def pct_of(c):
    """(tên gốc, tỷ lệ %) nếu thành phần là dòng % (gốc hoặc đã quy đổi), ngược lại None."""
    m = CONV.match(c.get("name", ""))
    if m and c.get("unit") == "đồng" and m.group(1).lower() in BASE:
        return m.group(1), float(m.group(2))
    if c.get("unit") == "%" and " ".join(c.get("name", "").lower().split()) in BASE:
        q = num(c.get("quantity"))
        return (c["name"].strip(), q) if q is not None else None
    return None


def convert(item, price):
    """Trả về (components mới, có đổi không, số dòng % đã quy đổi)."""
    comps = item.get("components") or []
    sums = collections.Counter()
    for c in comps:
        if pct_of(c):
            continue
        p = price.get(key(c.get("name", "")))
        q = num(c.get("quantity"))
        if p is not None and q is not None:
            t = c.get("type") or "material"
            sums[t] += p * q
    out, changed, n = [], False, 0
    for c in comps:
        pc = pct_of(c)
        if not pc:
            out.append(c)
            continue
        name, p = pc
        base = BASE[name.lower()]
        pstr = f"{p:g}"
        amount = round(sums[base] * p / 100)
        new = dict(c, name=f"{name} {pstr}% (đồng)", unit="đồng", quantity=amount)
        if new.get("type") is None:
            new["type"] = base
        n += 1
        if new != c:
            changed = True
        out.append(new)
    return out, changed, n


def price_rows(names):
    return [{"resource_key": key(n), "resource_name": n, "resource_type": "other", "unit": "đồng",
             "unit_price": "1", "currency": "VND"} for n in sorted(names)]


def load_prices(path):
    d = json.load(open(path, encoding="utf-8"))
    d = d["items"] if isinstance(d, dict) else d
    return {r["resource_key"]: float(r["unit_price"]) for r in d}


def run(items, price):
    out, names, stats = [], set(), collections.Counter()
    for it in items:
        comps, changed, n = convert(it, price)
        if n:
            stats["items_with_pct"] += 1
            stats["pct_lines"] += n
            names.update(CONV.match(c["name"]).group(0) for c in comps if c.get("unit") == "đồng" and CONV.match(c["name"]))
        if changed:
            stats["items_changed"] += 1
            out.append((it, comps))
    return out, names, stats


def main():
    a = sys.argv[1:]
    if "--offline" in a:
        i = a.index("--offline")
        items = json.load(open(a[i + 1], encoding="utf-8"))
        price = load_prices(a[i + 2])
        changes, names, stats = run(items, price)
        print(dict(stats), "tên % mới:", len(names))
        for it, comps in changes[:3]:
            print(it["code"], [c for c in comps if c.get("unit") == "đồng"])
        if "--write" in a:
            out = a[a.index("--write") + 1]
            json.dump(price_rows(names), open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return

    url = os.environ.get("OE_URL", "http://127.0.0.1:8090").rstrip("/")
    dry = "--dry-run" in a
    price = load_prices(a[a.index("--prices") + 1])

    def call(method, path, body=None, token=None):
        req = urllib.request.Request(url + path, data=json.dumps(body).encode() if body is not None else None,
                                     method=method)
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", "Bearer " + token)
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read() or b"null")

    tok = os.environ.get("OE_TOKEN") or call("POST", "/api/v1/users/auth/login/",
                                             {"email": os.environ["OE_EMAIL"],
                                              "password": os.environ["OE_PASSWORD"]})["access_token"]
    items, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"region": REGION, "q": "", "limit": 100, "offset": offset})
        page = call("GET", "/api/v1/costs/?" + q, None, tok)
        batch = page.get("items", page) if isinstance(page, dict) else page
        if not batch:
            break
        items += batch
        offset += len(batch)
        if isinstance(page, dict) and offset >= page.get("total", 0):
            break
    items = [it for it in items if it.get("region") == REGION]
    print(f"{len(items)} công tác trong {REGION}")
    changes, names, stats = run(items, price)
    print(dict(stats), "tên % mới:", len(names))
    if dry:
        return
    base = f"/api/v1/costs/resource-prices/{REGION}"
    print("bulk giá 1 đ/đồng:", call("POST", base + "/bulk/", {"items": price_rows(names)}, tok))
    for i, (it, comps) in enumerate(changes, 1):
        call("PATCH", f"/api/v1/costs/{it['id']}", {"components": comps}, tok)
        if i % 500 == 0:
            print("đã cập nhật", i)
    print("cập nhật xong", len(changes))


if __name__ == "__main__":
    main()
