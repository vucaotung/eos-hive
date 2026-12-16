#!/usr/bin/env python3
"""eos_z2_runner — dịch vụ trên Z2 nhận việc "xử lý hồ sơ dự án" từ Enterprise OS (docs/12).

Runner là một agent kiểu `runner` (không phải Hermes): nó dùng MÃ MCP riêng (phạm vi `runner`) để
  eos_runner_claim   nhận thẻ sẵn sàng cũ nhất (kèm kỹ năng, phạm vi, thư mục nguồn)
  eos_runner_report  báo heartbeat / hỏi người (blocked) / xong (completed) / lỗi (crashed)
  eos_runner_setup   đăng ký thư mục Markdown, tệp, mã kho tri thức vào CSDL
và chạy pipeline Python của repo (pipeline/: `python -m pipeline fetch|run|push`; từ v0.6 thay cho ~/work/deo-sync + rclone) cho các giai đoạn:
  fetch_convert  tải thư mục nguồn (Drive API) → Markdown + OCR + mục lục → đẩy Markdown lên Drive (thư mục _md_deo) → đăng ký tệp
  kb_ingest      nạp kho tri thức WeKnora: HIỆN LÀ THAO TÁC CÓ NGƯỜI (DEO-INGEST-RULE): runner chuẩn bị thư mục upload rồi hỏi người,
                 nhận lại mã KB người trả lời (dạng kb:<mã>) và ghi vào CSDL.
  ocd_check / ocd_publish / ocd_tool  mô hình OpenConstruction Design bằng `ddc` CLI (runner/ocd.py, docs/23): kiểm tra, khối lượng,
                 đẩy bản sửa đổi lên mô-đun Design của ERP (chờ người chấp nhận), công cụ đọc của OCD.
Không có bí mật trong mã: mã MCP đọc từ biến môi trường / tệp env (quyền 600). Lệnh ngoài chạy bằng danh sách đối số, không qua shell.
"""
import json, os, re, signal, subprocess, sys, time, traceback, urllib.request, urllib.error
from pathlib import Path

try:
    import ocd as O
except ImportError:  # chạy dưới dạng gói
    from . import ocd as O

SAFE_ID = re.compile(r'^[A-Za-z0-9_-]{10,}$')
SLUG = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
KB_ANSWER = re.compile(r'\bkb:([A-Za-z0-9_-]{8,64})\b', re.I)
MD_SUBDIR = '_md_deo'


class McpError(Exception):
    pass


class Mcp:
    """Máy khách MCP tối giản: máy chủ chạy không giữ phiên (stateless Streamable HTTP, trả JSON)."""
    def __init__(self, url, token, timeout=120):
        self.url, self.token, self.timeout, self.n = url, token, timeout, 0

    def call(self, name, args=None):
        self.n += 1
        body = json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': 'tools/call', 'params': {'name': name, 'arguments': args or {}}}).encode()
        req = urllib.request.Request(self.url, data=body, method='POST', headers={
            'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'Authorization': f'Bearer {self.token}'})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw = r.read().decode()
        except urllib.error.HTTPError as e:
            raise McpError(f'HTTP {e.code} khi gọi {name}')
        except OSError as e:
            raise McpError(f'Không kết nối được MCP: {e}')
        if raw.lstrip().startswith('event:') or raw.lstrip().startswith('data:'):
            raw = next((l[5:].strip() for l in raw.splitlines() if l.startswith('data:')), '{}')
        msg = json.loads(raw)
        if 'error' in msg:
            raise McpError(msg['error'].get('message', 'lỗi MCP'))
        res = msg.get('result', {})
        text = (res.get('content') or [{}])[0].get('text', '')
        if res.get('isError'):
            raise McpError(text[:400])
        try:
            return json.loads(text)
        except ValueError:
            return text


def run_cmd(argv, timeout=6 * 3600, cwd=None, env=None):
    """Chạy lệnh bằng danh sách đối số; trả (mã thoát, đầu ra gộp). Không dùng shell."""
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env, encoding='utf-8', errors='replace')
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def scrub(text, limit=500):
    """Rút gọn lỗi để báo lên CSDL: bỏ mã/khóa trông giống bí mật, giữ vài dòng cuối."""
    t = re.sub(r'(eos_[0-9a-f]{20,}|ya29\.[\w-]+|eyJ[\w-]{20,}\.[\w.-]+|Bearer\s+\S+)', '[ẩn]', text or '')
    return t.strip()[-limit:]


class Runner:
    def __init__(self, mcp, home=None, deo_sync=None, remote=None, sh=run_cmd, log=print, work=None, child_env=None, ocd=None):
        # `remote` (rclone) không còn dùng từ v0.6; giữ tham số để mã gọi cũ không vỡ.
        self.mcp, self.sh, self.log = mcp, sh, log
        self.home = Path(home or os.path.expanduser('~'))
        # Mặc định pipeline nằm trong repo (pipeline/). DEO_SYNC_DIR trỏ tới một thư mục pipeline khác nếu cần.
        self.deo = Path(deo_sync) if deo_sync else Path(__file__).resolve().parent.parent / 'pipeline'
        self.work = Path(work) if work else self.home / 'work'
        self.child_env = child_env           # môi trường cho tiến trình con (GOOGLE_*, WORK_DIR…); không bao giờ ghi log
        self.seq = {}
        self.ocd = ocd                       # O.Ocd hoặc None (runner không phục vụ OCD)

    def pipe(self, *args):
        """Lệnh pipeline Python: `python -m pipeline <lệnh> …`, chạy từ thư mục cha của gói pipeline."""
        return [sys.executable, '-m', 'pipeline', *args]

    # ---------- khung chung ----------
    def key(self, card, event):
        self.seq[(card, event)] = self.seq.get((card, event), 0) + 1
        return f'{card}-{event}-{int(time.time())}-{self.seq[(card, event)]}'

    def report(self, card, event, payload=None):
        return self.mcp.call('eos_runner_report', {'card': card, 'event': event, 'key': self.key(card, event), 'payload': payload or {}})

    def beat(self, card, pct, note):
        self.log(f'[{card}] {pct}% {note}')
        try:
            self.report(card, 'heartbeat', {'progress': pct})
            self.report(card, 'comment', {'body': note})
        except McpError as e:
            self.log(f'[{card}] không báo được tiến độ: {e}')

    def once(self):
        """Nhận và xử lý đúng một việc. True nếu có việc."""
        if self.ocd is not None:
            try:
                for pid, what in self.ocd.intake_links():
                    self.log(f'liên kết ERP {pid}: {what}')
            except Exception as e:  # noqa: BLE001 — không để lỗi liên kết chặn việc khác
                self.log(f'không đổi được .ddclink: {type(e).__name__}')
        job = self.mcp.call('eos_runner_claim')
        if not isinstance(job, dict) or job.get('idle'):
            return False
        card, stage = job['card'], (job.get('scope') or {}).get('stage')
        if not stage:
            try:
                stage = O.params_of(job).get('stage')
            except O.OcdError:
                stage = None
        self.log(f"[{card}] nhận T-{job['task']['id']} giai đoạn {stage}")
        try:
            fn = {'fetch_convert': self.fetch_convert, 'kb_ingest': self.kb_ingest,
                  'ocd_check': self.ocd_check, 'ocd_publish': self.ocd_publish, 'ocd_tool': self.ocd_tool}.get(stage)
            if fn is None:
                self.report(card, 'blocked', {'reason': f'Runner chưa hỗ trợ giai đoạn "{stage}". Cần người xem phạm vi của việc này.'})
            else:
                fn(job)
        except O.OcdError as e:
            self.report(card, 'blocked', {'reason': str(e)})
        except McpError as e:
            self.log(f'[{card}] lỗi MCP: {e}')
            self.report(card, 'crashed', {'reason': f'Lỗi gọi Enterprise OS: {scrub(str(e))}'})
        except Exception as e:  # noqa: BLE001 — mọi lỗi đều phải báo lên, không để thẻ treo
            self.log(traceback.format_exc())
            self.report(card, 'crashed', {'reason': scrub(f'{type(e).__name__}: {e}')})
        return True

    def need(self, job):
        run = job.get('run') or {}
        slug, src = run.get('project'), run.get('drive_folder_id')
        if not slug or not SLUG.match(slug) or not src or not SAFE_ID.match(src):
            raise ValueError('Thiếu hoặc sai tên dự án/thư mục nguồn trong lần chạy')
        return slug, src

    def step(self, argv, what, **kw):
        if argv[:3] == [sys.executable, '-m', 'pipeline']:        # lệnh pipeline: cwd và môi trường riêng
            kw.setdefault('cwd', str(self.deo.parent))
            kw.setdefault('env', {**(self.child_env if self.child_env is not None else os.environ), 'WORK_DIR': str(self.work)})
        code, out = self.sh(argv, **kw)
        if code != 0:
            raise RuntimeError(f'{what} thất bại (mã {code}): {scrub(out)}')
        return out

    # ---------- giai đoạn 1: tải, chuyển Markdown, đẩy lên Drive, đăng ký ----------
    def fetch_convert(self, job):
        card, task = job['card'], job['task']['id']
        slug, src = self.need(job)
        self.beat(card, 5, f'Tải thư mục nguồn của dự án {slug} (Drive API)')
        self.step(self.pipe('fetch', slug, src), 'Tải Drive')
        self.beat(card, 35, 'Chuyển Markdown, OCR trang scan, dựng mục lục')
        self.step(self.pipe('run', slug), 'Chuyển Markdown')
        md = self.work / 'md' / slug
        total = ok = ocr = err = 0
        toc = md / '00_MUC_LUC.md'
        if toc.exists():
            m = re.search(r'Tổng (\d+) file: (\d+) đã có Markdown, (\d+) file có trang cần soát OCR, (\d+) lỗi', toc.read_text(encoding='utf-8')[:2000])
            if m:
                total, ok, ocr, err = map(int, m.groups())
        self.beat(card, 65, 'Đẩy Markdown lên Drive (thư mục _md_deo trong thư mục nguồn)')
        self.step(self.pipe('push', slug, src), 'Đẩy Markdown lên Drive')
        pushed = self.work / 'push' / f'{slug}.json'
        try:
            res = json.loads(pushed.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise RuntimeError('Không đọc được kết quả đẩy lên Drive (push/<slug>.json); kiểm tra quyền chỉnh sửa của tài khoản Google trên thư mục nguồn')
        md_id = res.get('md_folder_id')
        if not md_id:
            raise RuntimeError('Không tìm thấy thư mục _md_deo sau khi đẩy lên (kiểm tra quyền chỉnh sửa của tài khoản Google trên thư mục nguồn)')
        reg = [{'drive_id': f['drive_id'], 'name': f['name'], 'mime': f.get('mime') or 'text/markdown', 'bytes': f.get('bytes'),
                'url': f.get('url') or f"https://drive.google.com/file/d/{f['drive_id']}/view"} for f in res.get('files', []) if f.get('drive_id')]
        self.mcp.call('eos_runner_setup', {'task': task, 'md_folder_id': md_id})
        for i in range(0, len(reg), 200):
            self.mcp.call('eos_runner_setup', {'task': task, 'files': reg[i:i + 200]})
        summary = (f'Đã xử lý hồ sơ dự án {slug}: {total} tệp nguồn, {ok} có Markdown, {err} lỗi, {ocr} tệp có trang cần soát OCR. '
                   f'Đã đẩy {len(reg)} tệp lên thư mục Markdown của dự án (_md_deo) và đăng ký vào kho dữ liệu; các agent đọc qua eos_project_files.')
        self.report(card, 'completed', {'summary': summary, 'confidence': 'cao' if err == 0 else 'trung bình',
                    'residual_risk': f'{ocr} tệp có trang scan cần soát tay; {err} tệp lỗi' if (ocr or err) else 'thấp',
                    'checks': [f'mục lục: {total} tệp', f'đăng ký: {len(reg)} tệp']})

    # ---------- giai đoạn 5: nạp kho tri thức (có người) ----------
    def kb_ingest(self, job):
        card, task = job['card'], job['task']['id']
        slug, _ = self.need(job)
        m = KB_ANSWER.search(job.get('feedback') or '')
        if m:
            self.mcp.call('eos_runner_setup', {'task': task, 'weknora_kb_id': m.group(1)})
            self.report(card, 'completed', {'summary': f'Đã ghi mã kho tri thức WeKnora {m.group(1)} cho dự án {slug}. Nguồn từng tài liệu chưa được đăng ký tự động (cần API WeKnora); người nạp đối chiếu tại kb.enterpriseos.bond.',
                        'confidence': 'trung bình', 'residual_risk': 'nguồn từng tài liệu trong kho chưa đăng ký ở CSDL', 'next_actions': 'đăng ký nguồn khi có API WeKnora'})
            return
        up = self.work / 'upload' / slug
        n = len(list(up.glob('*.md'))) if up.exists() else 0
        if n == 0:
            self.report(card, 'blocked', {'reason': f'Thư mục upload ~/work/upload/{slug} chưa có tệp (giai đoạn xử lý hồ sơ chưa chạy hoặc không có tệp nạp được). Cần người kiểm tra.'})
            return
        self.report(card, 'blocked', {'reason': (
            f'Sẵn sàng nạp kho tri thức: {n} tệp Markdown trong ~/work/upload/{slug} trên Z2 (đã bỏ mục lục, tệp loại trừ). '
            'Người có quyền tạo KB trên kb.enterpriseos.bond (embedding text-embedding-3-small), tải thư mục này lên, rồi TRẢ LỜI việc này bằng mã KB theo dạng: kb:<mã KB>. '
            'Runner sẽ ghi mã vào hệ thống. (Quy tắc DEO-INGEST-RULE: nạp kho tri thức do người thực hiện.)')})


    # ---------- OpenConstruction Design (docs/23) ----------
    def _ocd(self):
        if self.ocd is None:
            raise O.OcdError('Runner này chưa bật OpenConstruction Design (OCD_DDC, OCD_ROOTS trong runner.env, docs/23)')
        return self.ocd

    def _ocd_model(self, job):
        oc, p = self._ocd(), O.params_of(job)
        src = oc.resolve(p.get('model'))
        out = self.work / 'ocd' / f"T-{job['task']['id']}"
        out.mkdir(parents=True, exist_ok=True)
        f, warns = oc.as_ddc(src, out)
        return oc, p, src, f, warns, out

    def _ocd_measure(self, card, oc, src, f, warns, out):
        self.beat(card, 20, f'Đọc mô hình {src.name} bằng OpenConstruction Design (ddc info, check)')
        info = oc.info(f)
        chk = oc.check(f)
        self.beat(card, 50, 'Lấy khối lượng theo hạng mục, loại, tầng (ddc tool quantities)')
        qty = oc.quantities(f)
        res = {'model': str(src), 'ddc': str(f), 'import_warnings': warns, 'info': info, 'check': chk, 'quantities': qty}
        path = out / f'khoi-luong-{O.stamp()}.json'
        path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
        n, by = O.findings_count(chk)
        counts = info.get('counts') or info.get('categories') or {}
        lines = [f'Khối lượng từ mô hình {src.name} (OpenConstruction Design, ddc CLI):', '', '**Theo hạng mục**', *O.table(qty.get('cat')),
                 '', '**Theo loại**', *O.table(qty.get('type'), 30), '', '**Theo tầng**', *O.table(qty.get('level'), 15), '',
                 f'Kiểm tra mô hình: {n if n is not None else "?"} phát hiện {json.dumps(by, ensure_ascii=False) if by else ""}.',
                 f'Tệp đầy đủ trên Z2: {path}']
        if warns:
            lines.append(f'Cảnh báo khi nhập IFC ({len(warns)}): ' + '; '.join(map(str, warns[:5])))
        self.report(card, 'comment', {'body': '\n'.join(lines)[:15000]})
        return res, path, n, by, counts

    def ocd_check(self, job):
        card = job['card']
        oc, p, src, f, warns, out = self._ocd_model(job)
        res, path, n, by, counts = self._ocd_measure(card, oc, src, f, warns, out)
        err = int((by or {}).get('error', 0))
        self.report(card, 'completed', {
            'summary': f'Đã đọc mô hình {src.name}: khối lượng theo hạng mục/loại/tầng ở bình luận trên; kiểm tra mô hình {n if n is not None else "?"} phát hiện ({err} lỗi).',
            'confidence': 'trung bình' if err or warns else 'cao',
            'residual_risk': 'khối lượng lấy từ hình học mô hình; mô hình thiếu cấu kiện thì khối lượng thiếu. Cần người đối chiếu bản vẽ trước khi dùng cho dự toán.',
            'checks': [f'ddc info: {json.dumps(counts, ensure_ascii=False)[:200]}', f'ddc check: {n} phát hiện', f'tệp: {path.name}']})

    def ocd_publish(self, job):
        card = job['card']
        oc, p, src, f, warns, out = self._ocd_model(job)
        pid, token = oc.token_for(p.get('erp_project'))      # kiểm liên kết trước khi tốn thời gian đóng gói
        res, path, n, by, counts = self._ocd_measure(card, oc, src, f, warns, out)
        if int((by or {}).get('error', 0)) and 'vẫn đẩy' not in (job.get('feedback') or '').lower():
            raise O.OcdError(f'Mô hình còn {by["error"]} lỗi kiểm tra (xem bình luận); sửa mô hình, hoặc người kiểm tra trả lời "vẫn đẩy" để đẩy lên ERP dù còn lỗi.')
        self.beat(card, 70, 'Đóng gói bản sửa đổi (ddc publish → .ddcrev, kèm IFC)')
        pkg = out / f'{src.stem}-{O.stamp()}.ddcrev'
        parent = p.get('parent')
        if parent:
            parent = str(oc.resolve(parent)) if not str(parent).lower().endswith('.ddcrev') else parent
        oc.publish(f, pkg, pid, p.get('message') or f"T-{job['task']['id']}: {job['task'].get('title', '')}", parent=parent, depth=p.get('depth'))
        self.beat(card, 85, 'Đẩy bản sửa đổi lên mô-đun Design của ERP (chờ người chấp nhận)')
        rev = oc.upload(pid, token, pkg)
        rid, status = rev.get('id') or rev.get('revision_id'), rev.get('status')
        self.report(card, 'completed', {
            'summary': (f'Đã đẩy mô hình {src.name} lên ERP: bản sửa đổi {rid} (trạng thái {status}, chờ người quyết định). '
                        'Chấp nhận trong ERP (Design → Thay đổi) thì ERP tính lại dự toán, tiến độ, khối lượng; trước đó agent dự toán đọc tác động bằng '
                        f'eos_erp_mcp_read design_get_revision_impact {{"revision_id": "{rid}"}}.'),
            'confidence': 'trung bình' if warns or n else 'cao',
            'residual_risk': 'chưa ai chấp nhận bản sửa đổi; khối lượng theo mô hình cần đối chiếu bản vẽ (cổng G3: Cường).',
            'next_actions': 'du-toan đọc design_get_revision_impact và đề xuất quyết định; Cường chấp nhận/từ chối trong ERP',
            'checks': [f'ddc check: {n} phát hiện', f'gói: {pkg.name} ({pkg.stat().st_size // 1024} KB)', f'ERP revision {rid}']})

    def ocd_tool(self, job):
        """Chạy một danh sách công cụ CHỈ ĐỌC của OCD (cùng danh mục MCP của OCD) trên mô hình; ghi kết quả vào việc."""
        card = job['card']
        oc, p, src, f, warns, out = self._ocd_model(job)
        calls = p.get('calls')
        if not isinstance(calls, list) or not calls:
            raise O.OcdError('Việc ocd_tool cần khối ```json [{"tool": "quantities", "args": {"group_by": "type"}}, …]``` trong mô tả (chỉ công cụ đọc; ddc tool list để xem tên)')
        if len(calls) > O.MAX_CALLS:
            raise O.OcdError(f'Tối đa {O.MAX_CALLS} lời gọi mỗi việc')
        allowed = oc.read_tools()
        results = []
        for i, c in enumerate(calls, 1):
            name, args = (c or {}).get('tool'), (c or {}).get('args') or {}
            if name not in allowed or not isinstance(args, dict):
                raise O.OcdError(f'Lời gọi {i}: "{name}" không phải công cụ CHỈ ĐỌC chạy được không cửa sổ (ddc tool list); công cụ ghi phải làm trong cửa sổ OCD để người bấm Apply')
            self.beat(card, 10 + int(80 * i / len(calls)), f'OCD {name}')
            results.append({'tool': name, 'args': args, 'result': oc.tool(name, args, f)})
        path = out / f'cong-cu-{O.stamp()}.json'
        path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
        body = '\n\n'.join(f'**{r["tool"]}** {json.dumps(r["args"], ensure_ascii=False)}\n```\n{json.dumps(r["result"], ensure_ascii=False)[:3000]}\n```' for r in results)
        self.report(card, 'comment', {'body': body[:15000]})
        self.report(card, 'completed', {'summary': f'Đã chạy {len(results)} công cụ đọc của OpenConstruction Design trên {src.name}; kết quả ở bình luận trên, tệp đầy đủ {path} trên Z2.',
                                        'confidence': 'cao', 'residual_risk': 'kết quả chỉ đúng với mô hình hiện có', 'checks': [r['tool'] for r in results]})


def ocd_from_env(env, work, sh=run_cmd, log=print):
    """Bật OCD khi runner.env có OCD_DDC (đường dẫn ddc.exe) và OCD_ROOTS (thư mục mô hình, cách nhau bằng os.pathsep)."""
    if not env.get('OCD_DDC'):
        return None
    return O.Ocd(env['OCD_DDC'], (env.get('OCD_ROOTS') or '').split(os.pathsep), Path(work or Path.home() / 'work') / 'ocd-tmp', sh,
                 erp_url=env.get('OCD_ERP_URL', 'https://erp.enterpriseos.bond'), tokens=env.get('OCD_TOKENS'), links=env.get('OCD_LINKS_DIR'), log=log, ddc_release=env.get('OCD_DDC_RELEASE', '1.7'))


def load_env(path):
    out = {}
    p = Path(path).expanduser()
    if p.exists():
        for line in p.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                out[k.strip()] = v.strip().strip('"\'')
    return out


def main(argv):
    env = {**load_env(os.environ.get('EOS_RUNNER_ENV', '~/.config/eos-hive/runner.env')), **os.environ}
    url, token = env.get('EOS_MCP_URL', 'https://work.enterpriseos.bond/mcp'), env.get('EOS_RUNNER_TOKEN', '')
    if not re.match(r'^eos_[0-9a-f]{48}$', token):
        print('Thiếu EOS_RUNNER_TOKEN hợp lệ (đặt trong ~/.config/eos-hive/runner.env, quyền 600)', file=sys.stderr)
        return 2
    work = env.get('WORK_DIR') or None
    r = Runner(Mcp(url, token), deo_sync=env.get('DEO_SYNC_DIR'), work=work, child_env=dict(env), ocd=ocd_from_env(env, work))
    if '--once' in argv:
        r.once()
        return 0
    stop = []
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: stop.append(1))
    poll = int(env.get('POLL_SECONDS', '30'))
    r.log(f'runner bắt đầu, hỏi việc mỗi {poll}s')
    while not stop:
        try:
            busy = r.once()
        except McpError as e:
            r.log(f'MCP lỗi: {e}'); busy = False
        except Exception as e:  # noqa: BLE001
            r.log(f'lỗi không lường: {type(e).__name__}'); busy = False
        if not busy:
            for _ in range(poll):
                if stop:
                    break
                time.sleep(1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
