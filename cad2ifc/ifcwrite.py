"""Ghi mô hình IFC4 bằng IfcOpenShell: tầng, loại, vật liệu, hình học, Qto_*BaseQuantities và nguồn DXF.

GlobalId sinh cố định từ (dự án, tệp, handle DXF, vị trí), nên dựng lại từ cùng bản vẽ cho cùng Id.
Đơn vị IFC: mét.
"""
from __future__ import annotations

import hashlib
import math
import os
import uuid

import numpy as np
import ifcopenshell
import ifcopenshell.api as api
import ifcopenshell.guid
from shapely.geometry import box

from . import __version__

NS = uuid.UUID('6f0b7a52-3c1e-4c55-9a43-0e0e2c1fdd0a')


def _gid(*parts) -> str:
    return ifcopenshell.guid.compress(uuid.uuid5(NS, '|'.join(str(p) for p in parts)).hex)


def _mat(origin, xdir, zdir=(0.0, 0.0, 1.0)):
    """Ma trận 4×4 từ gốc, trục X và trục Z (Y = Z × X)."""
    x = np.array(xdir, float); x /= np.linalg.norm(x)
    z = np.array(zdir, float); z /= np.linalg.norm(z)
    y = np.cross(z, x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, origin
    return m


class Writer:
    def __init__(self, project_name: str, project_code: str, levels, props=None, revisions=None, plaster=0):
        self.code = project_code
        self.props = props or {}          # thuộc tính theo nhóm cấu kiện (vật liệu, mã định mức…), từ hồ sơ
        self.revisions = revisions or {}  # tên tệp DXF → phiên bản bản vẽ
        self.plaster = plaster            # mm mỗi mặt tường
        f = self.f = api.run('project.create_file', version='IFC4')
        self.project = api.run('root.create_entity', f, ifc_class='IfcProject', name=project_name)
        self.project.GlobalId = _gid(project_code, 'project')
        api.run('unit.assign_unit', f, length={'is_metric': True, 'raw': 'METERS'},
                area={'is_metric': True, 'raw': 'SQUARE_METERS'}, volume={'is_metric': True, 'raw': 'CUBIC_METERS'})
        model = api.run('context.add_context', f, context_type='Model')
        self.body = api.run('context.add_context', f, context_type='Model', context_identifier='Body',
                            target_view='MODEL_VIEW', parent=model)
        site = api.run('root.create_entity', f, ifc_class='IfcSite', name='Khu đất')
        site.GlobalId = _gid(project_code, 'site')
        self.building = api.run('root.create_entity', f, ifc_class='IfcBuilding', name=project_name)
        self.building.GlobalId = _gid(project_code, 'building')
        api.run('aggregate.assign_object', f, relating_object=self.project, products=[site])
        api.run('aggregate.assign_object', f, relating_object=site, products=[self.building])
        self.storeys, self.elev = {}, {}
        for lv in levels:
            st = api.run('root.create_entity', f, ifc_class='IfcBuildingStorey', name=lv['ten'])
            st.GlobalId = _gid(project_code, 'storey', lv['ten'])
            st.Elevation = float(lv['cao_do'])
            api.run('aggregate.assign_object', f, relating_object=self.building, products=[st])
            api.run('geometry.edit_object_placement', f, product=st,
                    matrix=_mat((0, 0, float(lv['cao_do'])), (1, 0, 0)))
            self.storeys[lv['ten']] = st
            self.elev[lv['ten']] = float(lv['cao_do'])
        self.types, self.materials = {}, {}
        self.f.header.file_name.name = project_code
        self.f.header.file_name.originating_system = f'eos cad2ifc {__version__}'

    # ------------------------------------------------------------ dùng chung
    def material(self, name, category):
        if name not in self.materials:
            self.materials[name] = api.run('material.add_material', self.f, name=name, category=category)
        return self.materials[name]

    def type_of(self, ifc_class, name, material, category):
        key = (ifc_class, name)
        if key not in self.types:
            t = api.run('root.create_entity', self.f, ifc_class=ifc_class, name=name)
            t.GlobalId = _gid(self.code, 'type', ifc_class, name)
            api.run('material.assign_material', self.f, products=[t], type='IfcMaterial',
                    material=self.material(material, category))
            api.run('project.assign_declaration', self.f, definitions=[t], relating_context=self.project)
            self.types[key] = t
        return self.types[key]

    def _element(self, ifc_class, name, level, gid_parts, type_entity, source, handles, label=''):
        e = api.run('root.create_entity', self.f, ifc_class=ifc_class, name=name)
        e.GlobalId = _gid(self.code, *gid_parts)
        if label:
            e.Tag = label
        api.run('spatial.assign_container', self.f, relating_structure=self.storeys[level], products=[e])
        api.run('type.assign_type', self.f, related_objects=[e], relating_type=type_entity)
        ps = api.run('pset.add_pset', self.f, product=e, name='EOS_NguonBanVe')
        api.run('pset.edit_pset', self.f, pset=ps, properties={
            'TepDXF': os.path.basename(source), 'PhienBan': str(self.revisions.get(os.path.basename(source), '')), 'HandleDXF': ','.join(handles)[:255], 'CongCu': f'cad2ifc {__version__}'})
        return e

    def pset(self, e, name, props):
        ps = api.run('pset.add_pset', self.f, product=e, name=name)
        api.run('pset.edit_pset', self.f, pset=ps, properties=props)

    def assumptions(self, items):
        """Ghi mọi giả định (giá trị, nguồn, trạng thái) vào IfcBuilding để người mở tệp nào cũng thấy."""
        if items:
            self.pset(self.building, 'EOS_GiaDinh', {k: f'{v["gia_tri"]} | nguồn: {v.get("nguon", "")} | '
                      f'{v.get("trang_thai", "chờ kỹ sư xác nhận")}' for k, v in items.items()})

    def _rule(self, group, **facts):
        """Dòng thuộc tính đầu tiên khớp (dien_tich_max m², day mm…) trong thuoc_tinh.<group>."""
        for r in self.props.get(group, []):
            if facts.get('dien_tich', 0) <= r.get('dien_tich_max', 1e9) and facts.get('day', 0) in r.get('day', [facts.get('day', 0)]):
                return r
        return {}

    def _common(self, e, pset_name, type_name, rule, extra=None):
        c = {'Reference': type_name}
        if 'chiu_luc' in rule:
            c['LoadBearing'] = bool(rule['chiu_luc'])
        self.pset(e, pset_name, c)
        if rule.get('mac_be_tong'):
            self.pset(e, 'Pset_ConcreteElementGeneral', {'StrengthClass': rule['mac_be_tong']})
        d = {k: rule[v] for k, v in (('MaDinhMuc', 'ma_dinh_muc'), ('MaHopDong', 'ma_hop_dong'), ('MaVanKhuon', 'ma_van_khuon'),
                                     ('LoaiGach', 'loai_gach'), ('MacVua', 'mac_vua'), ('NguonThuocTinh', 'nguon')) if v in rule}
        d.update(extra or {})
        if d:
            self.pset(e, 'VN_DuToan', d)

    def _qto(self, e, name, props):
        q = api.run('pset.add_qto', self.f, product=e, name=name)
        api.run('pset.edit_qto', self.f, qto=q, properties={k: float(v) for k, v in props.items()})

    def _extrude_rect(self, b, h, depth, yoff=0.0):
        prof = self.f.createIfcRectangleProfileDef(
            'AREA', None, self.f.createIfcAxis2Placement2D(self.f.createIfcCartesianPoint((0.0, yoff))), b, h)
        return api.run('geometry.add_profile_representation', self.f, context=self.body, profile=prof, depth=depth)

    # ------------------------------------------------------------ cấu kiện
    def _elevation_solid(self, poly, t):
        """Khối đùn từ mặt đứng (m; x dọc tường, y cao) theo bề dày t, mặt trước ở y cục bộ = 0."""
        f = self.f
        pts = [f.createIfcCartesianPoint((round(float(x), 4), round(float(y), 4))) for x, y in list(poly.exterior.coords)[:-1]]
        prof = f.createIfcArbitraryClosedProfileDef('AREA', None, f.createIfcPolyline(pts + [pts[0]]))
        pos = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, float(t), 0.0)), f.createIfcDirection((0.0, -1.0, 0.0)),
                                          f.createIfcDirection((1.0, 0.0, 0.0)))
        solid = f.createIfcExtrudedAreaSolid(prof, pos, f.createIfcDirection((0.0, 0.0, 1.0)), float(t))
        return f.createIfcShapeRepresentation(self.body, 'Body', 'SweptSolid', [solid])

    def opening_fill(self, o, wall):
        """Cửa (IfcDoor/IfcWindow). Có tường chủ thì tạo thêm IfcOpeningElement cắt tường."""
        s = o.strip
        cls = 'IfcDoor' if o.is_door else 'IfcWindow'
        name = o.label or f'Cửa trong nhà {round(o.width * 1000)}x{round(o.height * 1000)}'
        gid = ('cua', o.level, o.label, round(s.angle), round(s.c), round(s.s))
        a = math.radians(s.angle)
        xdir = (math.cos(a), math.sin(a), 0)
        t = max((s.hi - s.lo) / 1000.0, 0.05)
        base = self.elev[o.level] + (wall.base if wall else 0.0)
        ox, oy = s.to_xy(s.s, s.lo)
        m = _mat((ox / 1000, oy / 1000, base + o.sill), xdir)
        rect = box(0, 0, o.width, o.height)
        e = api.run('root.create_entity', self.f, ifc_class=cls, name=name)
        e.GlobalId = _gid(self.code, *gid)
        if o.label:
            e.Tag = o.label
        e.OverallWidth, e.OverallHeight = float(o.width), float(o.height)
        api.run('spatial.assign_container', self.f, relating_structure=self.storeys[o.level], products=[e])
        thin = min(t, 0.05)                                # tấm cửa quy ước dày 5 cm, chỉ để thấy vị trí
        api.run('geometry.assign_representation', self.f, product=e, representation=self._elevation_solid(rect, thin))
        api.run('geometry.edit_object_placement', self.f, product=e, matrix=m)
        self.pset(e, 'EOS_NguonBanVe', {'TepDXF': os.path.basename(o.source), 'CongCu': f'cad2ifc {__version__}',
                  'PhienBan': str(self.revisions.get(os.path.basename(o.source), '')),
                  'ChieuCao': 'giả định, bản vẽ không ghi' if o.assumed else 'theo nhãn bản vẽ'})
        self._qto(e, 'Qto_DoorBaseQuantities' if o.is_door else 'Qto_WindowBaseQuantities',
                  {'Width': o.width, 'Height': o.height, 'Area': o.width * o.height})
        if wall is not None:
            h = api.run('root.create_entity', self.f, ifc_class='IfcOpeningElement', name=f'Ô {name}')
            h.GlobalId = _gid(self.code, 'o', *gid)
            rep = self._elevation_solid(rect, t + 0.1)     # xuyên hẳn qua tường 5 cm mỗi mặt
            api.run('geometry.assign_representation', self.f, product=h, representation=rep)
            nx, ny = -math.sin(a) * 0.05, math.cos(a) * 0.05
            api.run('geometry.edit_object_placement', self.f, product=h,
                    matrix=_mat((ox / 1000 - nx, oy / 1000 - ny, base + o.sill), xdir))
            api.run('feature.add_feature', self.f, feature=h, element=wall.entity)
            api.run('feature.add_filling', self.f, opening=h, element=e)
        return e

    def wall(self, w, tag=''):
        s = w.strip
        t = s.t / 1000.0
        L = s.length / 1000.0
        rule = self._rule('tuong', day=s.t)
        typ = self.type_of('IfcWallType', w.type_name, rule.get('vat_lieu', 'Gạch xây'), 'brick')
        e = self._element('IfcWall', w.type_name, w.level, ('wall', os.path.basename(w.source), s.angle, round(s.c),
                          round(s.s), round(s.e)), typ, w.source, s.handles, tag)
        el = w.elevation()
        api.run('geometry.assign_representation', self.f, product=e, representation=self._elevation_solid(el, t))
        ox, oy = s.to_xy(s.s, s.lo)
        a = math.radians(s.angle)
        api.run('geometry.edit_object_placement', self.f, product=e,
                matrix=_mat((ox / 1000, oy / 1000, self.elev[w.level] + w.base), (math.cos(a), math.sin(a), 0)))
        w.entity = e
        for o in w.openings:
            self.opening_fill(o, w)
        net = w.net_area()
        self._qto(e, 'Qto_WallBaseQuantities', {'Length': L, 'Width': t, 'Height': w.height, 'GrossSideArea': el.area,
                                                'NetSideArea': net, 'GrossVolume': el.area * t, 'NetVolume': net * t})
        extra = {'DayXay_mm': s.t, 'DayBanVe_mm': w.t_drawn or s.t, 'TratMoiMat_mm': self.plaster}
        if w.flag:
            extra['CanXacNhan'] = w.flag
        self._common(e, 'Pset_WallCommon', w.type_name, rule, extra)
        return e

    def column(self, c, height):
        section = math.pi * c.b ** 2 / 4e6 if c.shape == 'circle' else c.b * c.h / 1e6
        rule = self._rule('cot_tron' if c.shape == 'circle' and 'cot_tron' in self.props else 'cot', dien_tich=section)
        material = rule.get('vat_lieu', 'Bê tông cột')
        typ = self.type_of('IfcColumnType', c.type_name, material, 'concrete')
        e = self._element('IfcColumn', c.label or c.type_name, c.level,
                          ('col', os.path.basename(c.source), round(c.x), round(c.y)), typ, c.source, c.handles, c.label)
        if c.shape == 'circle':
            r = c.b / 2000.0
            prof = self.f.createIfcCircleProfileDef('AREA', None, None, r)
            rep = api.run('geometry.add_profile_representation', self.f, context=self.body, profile=prof, depth=height)
            area, perim = math.pi * r * r, 2 * math.pi * r
        else:
            b, h = c.b / 1000.0, c.h / 1000.0
            rep = self._extrude_rect(b, h, height)
            area, perim = b * h, 2 * (b + h)
        api.run('geometry.assign_representation', self.f, product=e, representation=rep)
        a = math.radians(c.rotation)
        api.run('geometry.edit_object_placement', self.f, product=e,
                matrix=_mat((c.x / 1000, c.y / 1000, self.elev[c.level] + c.base), (math.cos(a), math.sin(a), 0)))
        self._common(e, 'Pset_ColumnCommon', c.type_name, rule)
        self._qto(e, 'Qto_ColumnBaseQuantities', {'Length': height, 'CrossSectionArea': area,
                                                   'OuterSurfaceArea': perim * height, 'NetVolume': area * height})
        return e

    def beam(self, bm):
        s = bm.strip
        b, h = bm.b / 1000.0, bm.h / 1000.0
        L = s.length / 1000.0
        rule = self._rule('dam')
        typ = self.type_of('IfcBeamType', bm.type_name, rule.get('vat_lieu', 'Bê tông dầm'), 'concrete')
        e = self._element('IfcBeam', bm.label or bm.type_name, bm.level,
                          ('beam', os.path.basename(bm.source), s.angle, round(s.c), round(s.s), round(s.e)),
                          typ, bm.source, s.handles, bm.label)
        rep = self._extrude_rect(b, h, L, yoff=-h / 2)   # mặt trên dầm ở y = 0 (cao độ tầng)
        api.run('geometry.assign_representation', self.f, product=e, representation=rep)
        (ax, ay), (bx, by) = s.axis()
        d = (bx - ax, by - ay, 0.0)
        # trục Z cục bộ dọc dầm, Y hướng lên, X = Y × Z nằm ngang
        z = np.array(d) / np.linalg.norm(d)
        x = np.cross((0, 0, 1), z)
        m = np.eye(4)
        m[:3, 0], m[:3, 1], m[:3, 2] = x, (0, 0, 1), z
        m[:3, 3] = (ax / 1000, ay / 1000, self.elev[bm.level])
        api.run('geometry.edit_object_placement', self.f, product=e, matrix=m)
        self._common(e, 'Pset_BeamCommon', bm.type_name, rule)
        self._qto(e, 'Qto_BeamBaseQuantities', {'Length': L, 'CrossSectionArea': b * h,
                                                 'OuterSurfaceArea': (b + 2 * h) * L, 'NetVolume': b * h * L})
        return e

    def slab(self, sl):
        t = sl.thickness / 1000.0
        rule = self._rule('san')
        typ = self.type_of('IfcSlabType', f'Sàn BTCT {sl.thickness}', rule.get('vat_lieu', 'Bê tông sàn'), 'concrete')
        poly = sl.polygon
        e = self._element('IfcSlab', f'Sàn {sl.level}', sl.level, ('slab', os.path.basename(sl.source), sl.level),
                          typ, sl.source, (), f'S{sl.thickness}')
        e.PredefinedType = 'FLOOR'
        self._common(e, 'Pset_SlabCommon', f'Sàn BTCT {sl.thickness}', rule)

        def curve(coords):
            pts = [self.f.createIfcCartesianPoint((x / 1000.0, y / 1000.0)) for x, y in list(coords)[:-1]]
            return self.f.createIfcPolyline(pts + [pts[0]])
        inner = [curve(r.coords) for r in poly.interiors]
        if inner:
            prof = self.f.createIfcArbitraryProfileDefWithVoids('AREA', None, curve(poly.exterior.coords), inner)
        else:
            prof = self.f.createIfcArbitraryClosedProfileDef('AREA', None, curve(poly.exterior.coords))
        rep = api.run('geometry.add_profile_representation', self.f, context=self.body, profile=prof, depth=t)
        api.run('geometry.assign_representation', self.f, product=e, representation=rep)
        api.run('geometry.edit_object_placement', self.f, product=e,
                matrix=_mat((0, 0, self.elev[sl.level] - t), (1, 0, 0)))
        area = poly.area / 1e6
        self._qto(e, 'Qto_SlabBaseQuantities', {'Depth': t, 'NetArea': area, 'Perimeter': poly.length / 1000,
                                                 'NetVolume': area * t})
        return e

    def write(self, path):
        self.f.write(path)
        return path
