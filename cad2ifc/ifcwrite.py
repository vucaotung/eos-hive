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
    def __init__(self, project_name: str, project_code: str, levels):
        self.code = project_code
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
            'TepDXF': os.path.basename(source), 'HandleDXF': ','.join(handles)[:255], 'CongCu': f'cad2ifc {__version__}'})
        return e

    def _qto(self, e, name, props):
        q = api.run('pset.add_qto', self.f, product=e, name=name)
        api.run('pset.edit_qto', self.f, qto=q, properties={k: float(v) for k, v in props.items()})

    def _extrude_rect(self, b, h, depth, yoff=0.0):
        prof = self.f.createIfcRectangleProfileDef(
            'AREA', None, self.f.createIfcAxis2Placement2D(self.f.createIfcCartesianPoint((0.0, yoff))), b, h)
        return api.run('geometry.add_profile_representation', self.f, context=self.body, profile=prof, depth=depth)

    # ------------------------------------------------------------ cấu kiện
    def wall(self, w, height, base=0.0):
        s = w.strip
        t = s.t / 1000.0
        L = s.length / 1000.0
        typ = self.type_of('IfcWallType', w.type_name, 'Gạch xây', 'brick')
        e = self._element('IfcWall', w.type_name, w.level, ('wall', os.path.basename(w.source), s.angle, round(s.c),
                          round(s.s), round(s.e)), typ, w.source, s.handles)
        rep = api.run('geometry.add_wall_representation', self.f, context=self.body, length=L, height=height,
                      thickness=t, offset=0.0)
        api.run('geometry.assign_representation', self.f, product=e, representation=rep)
        ox, oy = s.to_xy(s.s, s.lo)
        a = math.radians(s.angle)
        api.run('geometry.edit_object_placement', self.f, product=e,
                matrix=_mat((ox / 1000, oy / 1000, self.elev[w.level] + base), (math.cos(a), math.sin(a), 0)))
        self._qto(e, 'Qto_WallBaseQuantities', {'Length': L, 'Width': t, 'Height': height,
                                                 'NetSideArea': L * height, 'NetVolume': L * t * height})
        return e

    def column(self, c, height):
        material = 'Bê tông cột'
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
                matrix=_mat((c.x / 1000, c.y / 1000, self.elev[c.level]), (math.cos(a), math.sin(a), 0)))
        self._qto(e, 'Qto_ColumnBaseQuantities', {'Length': height, 'CrossSectionArea': area,
                                                   'OuterSurfaceArea': perim * height, 'NetVolume': area * height})
        return e

    def beam(self, bm):
        s = bm.strip
        b, h = bm.b / 1000.0, bm.h / 1000.0
        L = s.length / 1000.0
        typ = self.type_of('IfcBeamType', bm.type_name, 'Bê tông dầm', 'concrete')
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
        self._qto(e, 'Qto_BeamBaseQuantities', {'Length': L, 'CrossSectionArea': b * h,
                                                 'OuterSurfaceArea': (b + 2 * h) * L, 'NetVolume': b * h * L})
        return e

    def slab(self, sl):
        t = sl.thickness / 1000.0
        typ = self.type_of('IfcSlabType', f'Sàn BTCT {sl.thickness}', 'Bê tông sàn', 'concrete')
        poly = sl.polygon
        e = self._element('IfcSlab', f'Sàn {sl.level}', sl.level, ('slab', os.path.basename(sl.source), sl.level),
                          typ, sl.source, ())
        e.PredefinedType = 'FLOOR'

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
