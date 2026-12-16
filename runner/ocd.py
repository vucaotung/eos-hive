"""ocd — OpenConstruction Design (OCD) cho runner Z2 (docs/23).

Dùng `ddc` CLI của OCD (không cửa sổ, không GPU, không khóa AI) để:
  - mở mô hình (.ddc, hoặc .ifc/.ifczip xuất từ SketchUp/ETABS → chuyển sang .ddc riêng),
  - đọc thông tin, chạy kiểm tra mô hình, lấy khối lượng (cùng danh mục công cụ mà MCP của OCD phục vụ: `ddc tool`),
  - đóng gói bản sửa đổi (`ddc publish` → .ddcrev, hợp đồng ddc-erp-link/1) và đẩy lên mô-đun Design của ERP.

Bản sửa đổi đẩy lên ERP ở trạng thái "shared" (chờ quyết định): chỉ người (Cường, cổng G3) chấp nhận trong ERP,
lúc đó ERP mới tính lại dự toán, tiến độ, khối lượng. Runner không bao giờ chấp nhận/từ chối bản sửa đổi.

Khóa liên kết ERP (ddcl_…, 30 ngày, một dự án ERP) lấy từ tệp .ddclink người tải ở ERP (Design → mở bằng trình soạn
thảo trên máy) và thả vào thư mục OCD_LINKS_DIR: runner đổi mã dùng một lần (5 phút) lấy khóa, ghi vào OCD_TOKENS
(quyền 600), rồi xóa tệp. Không có bí mật trong mã; khóa không bao giờ ghi log.
"""
import json, os, re, time, uuid, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

MODEL_EXT = {'.ddc', '.ifc', '.ifczip'}
UUID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)
TOKEN = re.compile(r'^ddcl_[A-Za-z0-9_-]{32,}$')
GROUPS = ('cat', 'type', 'level')
MAX_CALLS = 40


class OcdError(Exception):
    """Lỗi người cần biết (đường dẫn sai, chưa liên kết ERP…): runner báo 'blocked' kèm lời nhắn này."""


def now_utc():
    return datetime.now(timezone.utc)


def parse_time(s):
    try:
        return datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except ValueError:
        return None


def params_of(job):
    """Tham số của việc: scope (quy trình dự án) trước, rồi các dòng `khóa: giá trị` trong mô tả việc,
    và một khối ```json [...]``` (danh sách lời gọi cho ocd_tool)."""
    scope = dict(job.get('scope') or {})
    desc = (job.get('task') or {}).get('description') or ''
    out = {}
    for line in desc.splitlines():
        m = re.match(r'^\s*(?:[-*]\s*)?(stage|model|erp_project|message|parent|depth)\s*:\s*(.+?)\s*$', line, re.I)
        if m and m.group(1).lower() not in out:
            out[m.group(1).lower()] = m.group(2).strip().strip('`"\'')
    m = re.search(r'```json\s*(\[.*?\])\s*```', desc, re.S)
    if m:
        try:
            out['calls'] = json.loads(m.group(1))
        except ValueError:
            raise OcdError('Khối ```json``` trong mô tả việc không phải JSON hợp lệ (cần một danh sách lời gọi [{"tool": …, "args": {…}}])')
    out.update({k: v for k, v in scope.items() if v not in (None, '')})
    return out


class Ocd:
    def __init__(self, ddc, roots, work, sh, erp_url='https://erp.enterpriseos.bond', tokens=None, links=None, http=None, log=print, ddc_release='1.7'):
        self.ddc = str(ddc or '')
        self.ddc_release = ddc_release   # định dạng .ddc khi chuyển IFC (ddc:1.7 là bản mới nhất OCD 2.0.3 ghi được)
        self.roots = [Path(r).expanduser().resolve() for r in roots if str(r).strip()]
        self.work = Path(work)
        self.sh, self.log = sh, log
        self.erp = (erp_url or '').rstrip('/')
        self.tokens = Path(tokens or Path.home() / '.config' / 'eos-hive' / 'ocd-tokens.json').expanduser()
        self.links = Path(links or Path.home() / '.config' / 'eos-hive' / 'ocd-links').expanduser()
        self.http = http or self._http

    # ---------- lệnh ddc ----------
    def ready(self):
        if not self.ddc or not Path(self.ddc).is_file():
            raise OcdError('Runner chưa có ddc CLI của OpenConstruction Design: đặt OCD_DDC = đường dẫn ddc.exe trong runner.env (docs/23)')

    def run(self, *args, what, timeout=3600, ok=(0,)):
        self.ready()
        code, out = self.sh([self.ddc, *map(str, args)], timeout=timeout)
        if code not in ok:
            raise RuntimeError(f'ddc {what} thất bại (mã {code}): {out.strip()[-400:]}')
        return code, out

    def run_json(self, *args, what, ok=(0,)):
        code, out = self.run(*args, '--json', what=what, ok=ok)
        txt = out.strip()
        # --json in một đối tượng; tiến độ (nếu có) nằm ở dòng trước
        for line in reversed(txt.splitlines()):
            line = line.strip()
            if line.startswith('{'):
                try:
                    return code, json.loads(line)
                except ValueError:
                    pass
        try:
            return code, json.loads(txt)
        except ValueError:
            raise RuntimeError(f'ddc {what}: không đọc được kết quả JSON')

    # ---------- mô hình ----------
    def resolve(self, path):
        """Đường dẫn mô hình phải nằm trong một thư mục cho phép (OCD_ROOTS) và có đuôi .ddc/.ifc/.ifczip."""
        if not path:
            raise OcdError('Việc thiếu đường dẫn mô hình: ghi một dòng "model: <đường dẫn .ddc/.ifc trên Z2>" trong mô tả việc')
        if not self.roots:
            raise OcdError('Runner chưa khai thư mục mô hình được phép (OCD_ROOTS trong runner.env)')
        p = Path(str(path)).expanduser()
        try:
            p = p.resolve(strict=True)
        except (OSError, RuntimeError):
            raise OcdError(f'Không thấy tệp mô hình {path} trên Z2')
        if not any(p == r or r in p.parents for r in self.roots):
            raise OcdError(f'Tệp {p} nằm ngoài các thư mục mô hình được phép (OCD_ROOTS)')
        if p.suffix.lower() not in MODEL_EXT or not p.is_file():
            raise OcdError(f'{p.name}: chỉ nhận tệp .ddc, .ifc hoặc .ifczip')
        return p

    def as_ddc(self, src, dest_dir):
        """.ddc dùng thẳng (ddc chỉ đọc bản sao); IFC được mở và lưu thành .ddc MỚI bằng `ddc open <ifc> --export ddc:<bản> <out>`.
        (`ddc run` với kịch bản rỗng không dùng được: OCD 2.0.3 báo "the script created nothing"; `ddc tool`/`publish` không nhận IFC.)"""
        if src.suffix.lower() == '.ddc':
            return src, []
        dest_dir.mkdir(parents=True, exist_ok=True)
        out = dest_dir / (src.stem + '.ddc')
        if out.exists():
            out.unlink()
        _, log = self.run_json('open', src, '--export', f'ddc:{self.ddc_release}', out, what='chuyển IFC sang .ddc')
        if not out.is_file():
            raise RuntimeError('ddc open --export ddc không tạo được tệp .ddc từ IFC')
        warns = []
        for st in (log.get('steps') or log.get('exports') or []) if isinstance(log, dict) else []:
            if isinstance(st, dict):
                warns += [str(w) for w in (st.get('warnings') or [])]
        warns += [str(w) for w in (log.get('warnings') or [])] if isinstance(log, dict) else []
        return out, warns[:20]

    def info(self, f):
        return self.run_json('info', f, what='info')[1]

    def check(self, f):
        return self.run_json('check', f, '--fail-on', 'never', what='check', ok=(0, 1))[1]

    def tool(self, name, args, f):
        code, j = self.run_json('tool', name, json.dumps(args, ensure_ascii=False), '--project', f, what=f'tool {name}', ok=(0, 1, 2))
        if j.get('error'):
            raise OcdError(f'Công cụ OCD {name}: {str(j.get("result"))[:300]}')
        return j.get('result')

    def quantities(self, f):
        return {g: self.tool('quantities', {'group_by': g}, f) for g in GROUPS}

    def read_tools(self):
        """Tên các công cụ CHỈ ĐỌC chạy được không cửa sổ (ddc tool list --json)."""
        _, j = self.run_json('tool', 'list', what='tool list')
        rows = j.get('tools') or j.get('result') or []
        names = set()
        for t in rows if isinstance(rows, list) else []:
            if isinstance(t, dict) and str(t.get('mode', t.get('access', ''))).lower() == 'read' and str(t.get('where', 'cli')).lower() == 'cli':
                names.add(t.get('name'))
        return names

    def publish(self, f, out, project_id, message, parent=None, depth=None, ifc=True):
        args = ['publish', f, '--out', out, '--project-id', project_id, '--erp-url', self.erp, '--message', message[:300], '--author', 'eos-hive runner']
        if ifc:
            args.append('--ifc')
        if parent:
            args += ['--parent', parent]
        if depth:
            args += ['--depth', depth]
        if Path(out).exists():
            args.append('--force')
        _, j = self.run_json(*args, what='publish')
        if j.get('error') or not Path(out).is_file():
            e = j.get('error') or {}
            raise OcdError(f'Không đóng gói được bản sửa đổi: {e.get("message", "lỗi") if isinstance(e, dict) else e}')
        return j

    # ---------- liên kết ERP (ddc-erp-link/1) ----------
    def _http(self, method, url, headers=None, body=None, timeout=120):
        req = urllib.request.Request(url, data=body, method=method, headers={'Accept': 'application/json', 'X-DDC-Link': '1', **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read() or b'null')
            except ValueError:
                d = None
            return e.code, d
        except OSError as e:
            raise RuntimeError(f'Không kết nối được ERP: {type(e).__name__}')

    def _load(self):
        try:
            return json.loads(self.tokens.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def _save(self, d):
        self.tokens.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.tokens.with_suffix('.tmp')
        tmp.write_text(json.dumps(d, indent=1), encoding='utf-8')
        try:
            os.chmod(tmp, 0o600)   # chỉ có tác dụng trên Linux; trên Windows siết quyền thư mục bằng icacls (docs/23)
        except OSError:
            pass
        tmp.replace(self.tokens)

    def intake_links(self):
        """Đổi mọi tệp .ddclink trong OCD_LINKS_DIR lấy khóa dự án. Trả danh sách (dự án, kết quả) để ghi log."""
        if not self.links.is_dir():
            return []
        done = []
        for f in sorted(self.links.glob('*.ddclink')):
            try:
                link = json.loads(f.read_text(encoding='utf-8-sig'))
            except (OSError, ValueError):
                f.unlink(missing_ok=True)
                done.append((f.name, 'tệp hỏng, đã xóa'))
                continue
            pid, code, erp = str(link.get('project_id', '')), link.get('code') or '', str(link.get('erp_url', '')).rstrip('/')
            if link.get('schema') != 'ddc-link/1' or not UUID.match(pid) or not code:
                f.unlink(missing_ok=True)
                done.append((f.name, 'không phải ddc-link/1, đã xóa'))
                continue
            if erp != self.erp:   # tệp lạ không được gửi mã tới máy chủ khác
                f.unlink(missing_ok=True)
                done.append((pid, f'ERP {erp} khác OCD_ERP_URL, đã xóa'))
                continue
            st, body = self.http('POST', f'{self.erp}/api/v1/design/link/exchange', {'Content-Type': 'application/json'},
                                 json.dumps({'code': code, 'client': {'name': 'eos-hive-runner', 'version': '0.7', 'os': os.name}}).encode())
            if st == 200 and isinstance(body, dict) and TOKEN.match(str(body.get('token', ''))) and str(body.get('project_id')) == pid:
                d = self._load()
                d[pid] = {'token': body['token'], 'expires_at': body.get('expires_at'), 'project_name': str(link.get('project_name', ''))[:200], 'linked_at': now_utc().isoformat()}
                self._save(d)
                f.unlink(missing_ok=True)
                done.append((pid, 'đã liên kết'))
            elif st in (404, 410):
                f.unlink(missing_ok=True)
                done.append((pid, 'mã đã dùng hoặc hết hạn (5 phút), đã xóa: tải lại .ddclink'))
            else:
                done.append((pid, f'ERP trả {st}, giữ tệp để thử lại'))
        return done

    def token_for(self, project_id=None):
        """(project_id, khóa) còn hạn. Không nêu dự án mà chỉ có một liên kết thì dùng liên kết đó."""
        d = self._load()
        if not project_id:
            live = [k for k in d if (parse_time(d[k].get('expires_at')) or now_utc()) > now_utc()]
            if len(live) != 1:
                raise OcdError('Chưa rõ dự án ERP: ghi "erp_project: <UUID dự án ERP>" trong mô tả việc' if live else self.no_link_msg(None))
            project_id = live[0]
        if not UUID.match(str(project_id)):
            raise OcdError('erp_project phải là UUID dự án ERP')
        e = d.get(str(project_id))
        if not e or not TOKEN.match(e.get('token', '')):
            raise OcdError(self.no_link_msg(project_id))
        exp = parse_time(e.get('expires_at'))
        if exp and exp <= now_utc():
            raise OcdError(f'Liên kết ERP của dự án {project_id} đã hết hạn (30 ngày). ' + self.no_link_msg(project_id))
        return str(project_id), e['token']

    def no_link_msg(self, project_id):
        what = f'dự án ERP {project_id}' if project_id else 'dự án ERP'
        return (f'Runner chưa có liên kết với {what}. Người có quyền publish trên ERP mở dự án ở {self.erp} → Design → mở bằng trình soạn thảo '
                f'trên máy (tải tệp .ddclink), chép tệp vào {self.links} trên Z2 trong vòng 5 phút, rồi TRẢ LỜI việc này (ví dụ "đã liên kết") để runner chạy lại.')

    def upload(self, project_id, token, pkg, max_bytes=2 * 1024 ** 3):
        """Giữ khóa dự án, tải .ddcrev lên (trạng thái shared = chờ người quyết định), nhả khóa."""
        auth = {'Authorization': f'Bearer {token}'}
        base = f'{self.erp}/api/v1/design/projects/{project_id}'
        size = Path(pkg).stat().st_size
        if size > max_bytes:
            raise OcdError(f'Gói bản sửa đổi {size // 2**20} MB vượt giới hạn tải lên')
        st, body = self.http('POST', f'{base}/lock', {**auth, 'Content-Type': 'application/json'}, b'{}')
        if st == 401:
            d = self._load(); d.pop(project_id, None); self._save(d)
            raise OcdError('ERP không còn nhận khóa liên kết (đã thu hồi hoặc hết hạn). ' + self.no_link_msg(project_id))
        if st == 409:
            who = (body or {}).get('detail') if isinstance(body, dict) else None
            raise OcdError(f'Dự án ERP đang có người giữ quyền sửa mô hình ({str(who)[:120]}); chờ họ đóng trình soạn thảo rồi trả lời việc để chạy lại.')
        if st != 200:
            raise RuntimeError(f'ERP không cho giữ khóa dự án (HTTP {st})')
        try:
            b = uuid.uuid4().hex
            head = (f'--{b}\r\nContent-Disposition: form-data; name="package"; filename="revision.ddcrev"\r\n'
                    'Content-Type: application/zip\r\n\r\n').encode()
            data = head + Path(pkg).read_bytes() + f'\r\n--{b}--\r\n'.encode()
            st, rev = self.http('POST', f'{base}/revisions', {**auth, 'Content-Type': f'multipart/form-data; boundary={b}'}, data, timeout=1800)
            if st not in (200, 201) or not isinstance(rev, dict):
                det = (rev or {}).get('detail') if isinstance(rev, dict) else None
                raise OcdError(f'ERP từ chối bản sửa đổi (HTTP {st}): {json.dumps(det, ensure_ascii=False)[:300] if det else "không rõ"}')
            return rev
        finally:
            try:
                self.http('DELETE', f'{base}/lock', auth)
            except RuntimeError:
                pass


# ---------- tóm tắt cho người đọc ----------
def table(rows, limit=25):
    """Kết quả quantities (dạng tùy phiên bản) → vài dòng Markdown dễ đọc."""
    items = rows
    if isinstance(rows, dict):
        items = rows.get('groups') or rows.get('rows') or rows.get('items') or [rows]
    if not isinstance(items, list):
        return [str(items)[:300]]
    out = []
    for r in items[:limit]:
        if isinstance(r, dict):
            name = r.get('group') or r.get('name') or r.get('key') or r.get('type') or r.get('cat') or '?'
            vals = [f'{k} {v}' for k, v in r.items() if k not in ('group', 'name', 'key', 'type', 'cat') and isinstance(v, (int, float))]
            out.append(f'- {name}: {", ".join(vals[:6])}')
        else:
            out.append(f'- {str(r)[:200]}')
    if len(items) > limit:
        out.append(f'- … còn {len(items) - limit} nhóm (xem tệp JSON)')
    return out


def findings_count(chk):
    f = chk.get('findings') if isinstance(chk, dict) else None
    if isinstance(f, list):
        by = {}
        for x in f:
            s = str((x or {}).get('severity', '?')) if isinstance(x, dict) else '?'
            by[s] = by.get(s, 0) + 1
        return len(f), by
    return None, {}


def stamp():
    return time.strftime('%Y%m%d-%H%M%S')
