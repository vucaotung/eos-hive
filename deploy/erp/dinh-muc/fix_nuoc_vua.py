#!/usr/bin/env python3
"""Sửa 2 lỗi giá trong vùng VN_TT38_2026 của OpenConstructionERP (14/12/2026).

1. Tách "Nước" đơn vị m3 thành tài nguyên riêng "Nước (m3)" (12.000 đ/m3).
   "Nước" theo lít giữ 12 đ/lít. Chỉ đổi tên thành phần, giữ đơn vị, hao phí, mã.
2. Đặt giá "Vữa" (chỉ dùng đơn vị m3 trong TT38) = 1.186.564 đ/m3,
   theo cấp phối B1213 (vữa xây XM cát M75, PCB30).

    OE_URL=http://127.0.0.1:8090 OE_EMAIL=... OE_PASSWORD=... \
        python3 fix_nuoc_vua.py [--dry-run]

Chỉ đụng vùng VN_TT38_2026. Chỉ dùng thư viện chuẩn. Không in mật khẩu hay token.
"""
import json, os, sys, urllib.parse, urllib.request

URL = os.environ.get("OE_URL", "http://127.0.0.1:8090").rstrip("/")
REGION = "VN_TT38_2026"
DRY = "--dry-run" in sys.argv
PRICES = [
    {"resource_key": "name:nước (m3)", "resource_name": "Nước (m3)", "resource_type": "material",
     "unit": "m3", "unit_price": "12000", "currency": "VND"},
    {"resource_key": "name:vữa", "resource_name": "Vữa", "resource_type": "material",
     "unit": "m3", "unit_price": "1186564", "currency": "VND"},
]


def call(method, path, body=None, token=None):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read() or b"null")


tok = call("POST", "/api/v1/users/auth/login/",
           {"email": os.environ["OE_EMAIL"], "password": os.environ["OE_PASSWORD"]})["access_token"]

# 1. Các công tác có thành phần "Nước" đơn vị m3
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
print(f"{len(items)} công tác trong {REGION}")
targets = [it for it in items if it.get("region") == REGION and any(
    c.get("name") == "Nước" and c.get("unit") == "m3" for c in it.get("components") or [])]
print(f"{len(targets)} công tác có Nước (m3):", ", ".join(sorted(t["code"] for t in targets)))
for it in targets:
    comps = [dict(c, name="Nước (m3)") if c.get("name") == "Nước" and c.get("unit") == "m3" else c
             for c in it["components"]]
    if not DRY:
        call("PATCH", f"/api/v1/costs/{it['id']}", {"components": comps}, tok)
print("đổi tên thành phần:", "bỏ qua (dry-run)" if DRY else f"xong {len(targets)}")

# 2. Giá
base = f"/api/v1/costs/resource-prices/{REGION}"
if not DRY:
    print("bulk:", call("POST", base + "/bulk/", {"items": PRICES}, tok))
print("stats:", call("GET", base + "/stats/", None, tok))
r = call("POST", base + "/reprice/" + ("?dry_run=true" if DRY else ""), {}, tok)
r.pop("missing_resources_sample", None)
print("reprice" + (" dry-run" if DRY else "") + ":", r)
