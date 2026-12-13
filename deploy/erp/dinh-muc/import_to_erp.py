#!/usr/bin/env python3
"""Nạp bộ định mức TT 38/2026/TT-BXD vào OpenConstructionERP qua POST /api/v1/costs/bulk/.

Dùng (chạy trên VPS 169, gọi thẳng cổng nội bộ):
    OE_URL=http://127.0.0.1:8090 OE_EMAIL=admin@... OE_PASSWORD=... \
        python3 import_to_erp.py dinh-muc-TT38-2026-erp-import.json.gz [--dry-run]

- Vùng (region) VN_TT38_2026, tách khỏi dữ liệu có sẵn. ERP bỏ qua mã đã tồn tại,
  nên chạy lại không tạo bản trùng.
- Gỡ toàn bộ vùng nếu cần: DELETE /api/v1/costs/actions/clear-region/VN_TT38_2026 (chỉ admin).
- Chỉ dùng thư viện chuẩn của Python. Không in mật khẩu hay token.
"""
import gzip, json, os, sys, time, urllib.request, urllib.error

URL = os.environ.get("OE_URL", "http://127.0.0.1:8090").rstrip("/")
BATCH = int(os.environ.get("OE_BATCH", "300"))


def call(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.status, json.loads(r.read() or b"null")


def main():
    path = sys.argv[1]
    dry = "--dry-run" in sys.argv
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        items = json.load(f)
    print(f"{len(items)} công tác trong file, region={items[0]['region']}")
    if dry:
        return
    token = os.environ.get("OE_TOKEN")
    if not token:
        _, tok = call("POST", "/api/v1/users/auth/login/",
                      {"email": os.environ["OE_EMAIL"], "password": os.environ["OE_PASSWORD"]})
        token = tok["access_token"]
    created = 0
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        for attempt in range(3):
            try:
                st, res = call("POST", "/api/v1/costs/bulk/", chunk, token)
                created += len(res or [])
                break
            except urllib.error.HTTPError as e:
                msg = e.read()[:500].decode(errors="replace")
                if e.code == 401 and not os.environ.get("OE_TOKEN"):
                    _, tok = call("POST", "/api/v1/users/auth/login/",
                                  {"email": os.environ["OE_EMAIL"], "password": os.environ["OE_PASSWORD"]})
                    token = tok["access_token"]
                    continue
                print(f"Lô {i}: HTTP {e.code} {msg}")
                if attempt == 2:
                    sys.exit(1)
                time.sleep(3)
        print(f"  {min(i + BATCH, len(items))}/{len(items)} đã gửi, tạo mới {created}")
    print(f"Xong: tạo mới {created}, bỏ qua (đã có) {len(items) - created}")


if __name__ == "__main__":
    main()
