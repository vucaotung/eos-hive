"""Kiểm thử phần OpenConstruction Design của runner: ddc CLI giả, ERP giả (không cần OCD, mạng hay Postgres)."""
import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import eos_z2_runner as R
import ocd as O

PID = '3375c606-0000-4000-8000-000000000001'
TOK = 'ddcl_' + 'a' * 40
ERP = 'https://erp.enterpriseos.bond'


class FakeMcp:
    def __init__(self, jobs):
        self.jobs, self.calls = list(jobs), []

    def call(self, name, args=None):
        self.calls.append((name, args))
        if name == 'eos_runner_claim':
            return self.jobs.pop(0) if self.jobs else {'idle': True}
        return 'ok'

    def reports(self, event=None):
        return [a for n, a in self.calls if n == 'eos_runner_report' and (event is None or a['event'] == event)]


class Ddc:
    """ddc giả: trả JSON như ddc 2.0.3 --json."""
    def __init__(self, errors=0):
        self.cmds, self.errors = [], errors

    def __call__(self, argv, **kw):
        self.cmds.append(argv)
        cmd = argv[1]
        if cmd == 'open':
            i = argv.index('--export')
            assert argv[i + 1] == 'ddc:1.7', argv
            Path(argv[i + 2]).write_text('ddc', encoding='utf-8')
            return 0, json.dumps({'command': 'open', 'steps': [{'name': 'open', 'warnings': ['IfcSpace không kín']}]})
        if cmd == 'info':
            return 0, json.dumps({'counts': {'wall': 12, 'slab': 3}})
        if cmd == 'check':
            return 0, json.dumps({'counts': {'error': self.errors}, 'findings': [{'severity': 'error', 'rule': 'r'}] * self.errors + [{'severity': 'warning', 'rule': 'w'}]})
        if cmd == 'tool' and argv[2] == 'list':
            return 0, json.dumps({'tools': [{'name': 'quantities', 'access': 'read', 'where': 'cli'}, {'name': 'query_elements', 'access': 'read', 'where': 'cli'},
                                            {'name': 'create_elements', 'access': 'write', 'where': 'cli'}, {'name': 'isolate', 'access': 'read', 'where': 'window'}]})
        if cmd == 'tool':
            return 0, 'đang mở\n' + json.dumps({'tool': argv[2], 'error': False, 'result': {'groups': [{'group': 'Tường 220', 'area_m2': 120.5, 'volume_m3': 26.5}]}})
        if cmd == 'publish':
            Path(argv[argv.index('--out') + 1]).write_bytes(b'PK\x03\x04rev')
            return 0, json.dumps({'command': 'publish', 'revision_id': 'r1', 'bytes': 7})
        return 2, 'lệnh lạ'


class Erp:
    def __init__(self, exchange=200, lock=200):
        self.calls, self.exchange, self.lock = [], exchange, lock

    def __call__(self, method, url, headers=None, body=None, timeout=120):
        self.calls.append((method, url, headers or {}, body))
        if url.endswith('/link/exchange'):
            return self.exchange, ({'token': TOK, 'expires_at': '2099-01-01T00:00:00Z', 'project_id': PID} if self.exchange == 200 else {'detail': 'gone'})
        if url.endswith('/lock') and method == 'POST':
            return self.lock, {'held_by': 'admin', 'mine': True}
        if url.endswith('/revisions'):
            return 201, {'id': 'rev-0001', 'status': 'shared'}
        return 204, None


class OcdTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.models = self.tmp / 'models'; self.models.mkdir()
        (self.models / 'nha.ifc').write_text('ISO-10303-21;', encoding='utf-8')
        (self.models / 'nha.ddc').write_text('ddc', encoding='utf-8')
        self.ddc_exe = self.tmp / 'ddc.exe'; self.ddc_exe.write_text('', encoding='utf-8')
        self.links = self.tmp / 'links'; self.links.mkdir()

    def make(self, jobs, errors=0, erp=None):
        self.sh, self.erp = Ddc(errors), erp or Erp()
        oc = O.Ocd(self.ddc_exe, [str(self.models)], self.tmp / 'w', self.sh, erp_url=ERP, tokens=self.tmp / 'tok.json', links=self.links, http=self.erp, log=lambda *_: None)
        self.mcp = FakeMcp(jobs)
        return R.Runner(self.mcp, home=self.tmp, deo_sync='/x/pipeline', sh=lambda *a, **k: (0, ''), log=lambda *_: None, work=self.tmp / 'work', ocd=oc)

    def job(self, desc, feedback=None):
        return {'card': 'runner-9', 'task': {'id': 120, 'title': 'Đo bóc Đại Bái', 'description': desc}, 'skill': None, 'scope': None, 'feedback': feedback, 'run': None}

    def drop_link(self, erp=ERP):
        (self.links / 'dai-bai.ddclink').write_text(json.dumps({'schema': 'ddc-link/1', 'erp_url': erp, 'project_id': PID, 'project_name': 'Biệt thự Đại Bái',
                                                                'code': 'one-time-code', 'expires_at': '2099-01-01T00:00:00Z', 'action': 'open'}), encoding='utf-8')

    def test_tham_so_tu_mo_ta(self):
        p = O.params_of(self.job('Bóc khối lượng\nstage: ocd_check\n- model: `G:\\My Drive\\nha.ifc`\nerp_project: ' + PID))
        self.assertEqual((p['stage'], p['model'], p['erp_project']), ('ocd_check', 'G:\\My Drive\\nha.ifc', PID))
        self.assertRaises(O.OcdError, O.params_of, self.job('```json\n[không json]\n```'))

    def test_ocd_check_ifc(self):
        r = self.make([self.job(f'stage: ocd_check\nmodel: {self.models / "nha.ifc"}')])
        self.assertTrue(r.once())
        self.assertEqual([c[1] for c in self.sh.cmds], ['open', 'info', 'check', 'tool', 'tool', 'tool'])
        self.assertIn('--fail-on', self.sh.cmds[2])
        body = next(a['payload']['body'] for a in self.mcp.reports('comment') if 'Khối lượng' in a['payload']['body'])
        self.assertIn('Tường 220', body)
        self.assertIn('IfcSpace không kín', body)
        done = self.mcp.reports('completed')[0]['payload']
        self.assertIn('nha.ifc', done['summary'])
        self.assertEqual(done['confidence'], 'trung bình')   # có cảnh báo khi nhập IFC

    def test_duong_dan_ngoai_thu_muc_cho_phep(self):
        other = self.tmp / 'khac.ddc'; other.write_text('x')
        r = self.make([self.job(f'stage: ocd_check\nmodel: {other}')])
        r.once()
        self.assertIn('ngoài các thư mục', self.mcp.reports('blocked')[0]['payload']['reason'])
        self.assertEqual(self.sh.cmds, [])

    def test_publish_chua_lien_ket_thi_hoi_nguoi(self):
        r = self.make([self.job(f'stage: ocd_publish\nmodel: {self.models / "nha.ddc"}')])
        r.once()
        reason = self.mcp.reports('blocked')[0]['payload']['reason']
        self.assertIn('.ddclink', reason)
        self.assertEqual(self.sh.cmds, [], 'không đóng gói khi chưa có liên kết')

    def test_doi_ddclink_va_day_ban_sua_doi(self):
        self.drop_link()
        r = self.make([self.job(f'stage: ocd_publish\nmodel: {self.models / "nha.ddc"}\nmessage: Mô hình KT đợt 1')])
        r.once()
        self.assertFalse(list(self.links.glob('*.ddclink')), 'tệp .ddclink bị xóa sau khi đổi')
        saved = json.loads((self.tmp / 'tok.json').read_text())
        self.assertEqual(saved[PID]['token'], TOK)
        pub = next(c for c in self.sh.cmds if c[1] == 'publish')
        self.assertIn(PID, pub); self.assertIn('--ifc', pub); self.assertIn('Mô hình KT đợt 1', pub)
        urls = [(m, u.replace(ERP, '')) for m, u, *_ in self.erp.calls]
        self.assertEqual(urls, [('POST', '/api/v1/design/link/exchange'), ('POST', f'/api/v1/design/projects/{PID}/lock'),
                                ('POST', f'/api/v1/design/projects/{PID}/revisions'), ('DELETE', f'/api/v1/design/projects/{PID}/lock')])
        up = self.erp.calls[2]
        self.assertEqual(up[2]['Authorization'], f'Bearer {TOK}')
        self.assertIn(b'name="package"', up[3])
        done = self.mcp.reports('completed')[0]['payload']
        self.assertIn('rev-0001', done['summary']); self.assertIn('shared', done['summary'])
        for _, a in self.mcp.calls:
            self.assertNotIn(TOK, json.dumps(a, ensure_ascii=False), 'khóa liên kết không bao giờ lên Enterprise OS')

    def test_ddclink_cua_may_chu_la_bi_xoa_khong_gui_ma(self):
        self.drop_link('https://evil.example.com')
        r = self.make([])
        r.once()
        self.assertEqual(self.erp.calls, [])
        self.assertFalse(list(self.links.glob('*.ddclink')))

    def test_ma_het_han(self):
        self.drop_link()
        r = self.make([], erp=Erp(exchange=410))
        r.once()
        self.assertFalse((self.tmp / 'tok.json').exists())
        self.assertFalse(list(self.links.glob('*.ddclink')))

    def test_publish_dung_khi_mo_hinh_con_loi(self):
        self.drop_link()
        r = self.make([self.job(f'stage: ocd_publish\nmodel: {self.models / "nha.ddc"}')], errors=2)
        r.once()
        self.assertIn('vẫn đẩy', self.mcp.reports('blocked')[0]['payload']['reason'])
        self.assertFalse(any(c[1] == 'publish' for c in self.sh.cmds))
        r2 = self.make([self.job(f'stage: ocd_publish\nmodel: {self.models / "nha.ddc"}', feedback='Cường: vẫn đẩy')], errors=2)
        r2.once()
        self.assertTrue(self.mcp.reports('completed'))

    def test_nguoi_khac_dang_giu_khoa(self):
        self.drop_link()
        r = self.make([self.job(f'stage: ocd_publish\nmodel: {self.models / "nha.ddc"}')], erp=Erp(lock=409))
        r.once()
        self.assertIn('đang có người giữ', self.mcp.reports('blocked')[0]['payload']['reason'])

    def test_ocd_tool_chi_cong_cu_doc(self):
        calls = '```json\n[{"tool": "query_elements", "args": {"filter": "category=wall"}}]\n```'
        r = self.make([self.job(f'stage: ocd_tool\nmodel: {self.models / "nha.ddc"}\n{calls}')])
        r.once()
        self.assertTrue(self.mcp.reports('completed'))
        for bad in ('create_elements', 'isolate'):
            r = self.make([self.job(f'stage: ocd_tool\nmodel: {self.models / "nha.ddc"}\n```json\n[{{"tool": "{bad}", "args": {{}}}}]\n```')])
            r.once()
            self.assertIn('CHỈ ĐỌC', self.mcp.reports('blocked')[0]['payload']['reason'], bad)

    def test_runner_khong_bat_ocd(self):
        mcp = FakeMcp([self.job('stage: ocd_check\nmodel: x.ddc')])
        R.Runner(mcp, home=self.tmp, sh=lambda *a, **k: (0, ''), log=lambda *_: None).once()
        self.assertIn('chưa bật OpenConstruction Design', mcp.reports('blocked')[0]['payload']['reason'])

    def test_ocd_from_env(self):
        self.assertIsNone(R.ocd_from_env({}, self.tmp))
        oc = R.ocd_from_env({'OCD_DDC': str(self.ddc_exe), 'OCD_ROOTS': os.pathsep.join([str(self.models), str(self.tmp)])}, self.tmp)
        self.assertEqual(len(oc.roots), 2)
        self.assertEqual(oc.erp, ERP)


if __name__ == '__main__':
    unittest.main()
