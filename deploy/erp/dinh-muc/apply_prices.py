#!/usr/bin/env python3
"""Nạp bảng giá tài nguyên vào một vùng ERP rồi tính lại đơn giá.

    OE_URL=http://127.0.0.1:8090 OE_EMAIL=... OE_PASSWORD=... \
        python3 apply_prices.py bang-gia-HN-2026Q3-erp-bulk.json [--region VN_TT38_2026] [--dry-run]

Bước: seed bảng giá từ các công tác -> POST /resource-prices/{region}/bulk/ -> reprice (dry_run trước, rồi thật).
Chỉ dùng thư viện chuẩn. Không in mật khẩu hay token.
"""
import json, os, sys, urllib.request

URL = os.environ.get("OE_URL", "http://127.0.0.1:8090").rstrip("/")
args = sys.argv[1:]
region = args[args.index("--region") + 1] if "--region" in args else "VN_TT38_2026"
dry = "--dry-run" in args


def call(method, path, body=None, token=None):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read() or b"null")


items = json.load(open(args[0], encoding="utf-8"))
items = items["items"] if isinstance(items, dict) else items
print(f"{len(items)} dòng giá cho vùng {region}")
tok = os.environ.get("OE_TOKEN") or call("POST", "/api/v1/users/auth/login/", {"email": os.environ["OE_EMAIL"], "password": os.environ["OE_PASSWORD"]})["access_token"]
base = f"/api/v1/costs/resource-prices/{region}"
print("seed:", call("POST", base + "/seed/", {}, tok))
if dry:
    print("reprice dry-run:", call("POST", base + "/reprice/?dry_run=true", {}, tok))
    sys.exit(0)
for i in range(0, len(items), 1000):
    print("bulk:", call("POST", base + "/bulk/", {"items": items[i:i + 1000]}, tok))
print("stats:", call("GET", base + "/stats/", None, tok))
print("reprice:", call("POST", base + "/reprice/", {}, tok))
