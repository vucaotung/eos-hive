"""cad2ifc — dựng mô hình IFC4 từ bản vẽ DXF bằng hình học (không đoán bằng ảnh), rồi đo bóc từ IFC.

Luồng: hồ sơ dự án (YAML) → dxfgeo (đọc nét, chữ) → recognize (tường, cột, dầm, sàn)
→ ifcwrite (IFC4 + Qto) → checks (trùng, đếm, ảnh chồng nền) → qto (khối lượng).
"""
__version__ = '0.1.0'
