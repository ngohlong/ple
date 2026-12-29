"""Coordinated MEP model for data hall dc_model hall_seed005_d100.

Rebuilds the hall from the seven drawing sheets (all values baked in as
literals read off A-101/A-301/A-601/A-602/M-101/E-101/F-101) and routes
telecom tray, power busway and chilled-water pipe as ONE connected
axis-aligned network per service.

Routing zone decision (from the drawings, not a guess):
  A-301 gives ceiling slab soffit +3050 and the sprinkler deflector plane
  25.4 below it (+3024.6) with "460 KEEP CLEAR BELOW"; A-602 detail 4
  states the standoff (3024.6-460 = 2564.6) falls BELOW the 2600 minimum
  clear height, so this hall has NO overhead pathway zone.  All three
  services are therefore routed in the under-floor plenum: slab top -600,
  access-floor panel 35 thk (underside -35), 565 mm clear.  A-301 note 3
  (ANSI/TIA-942-B 8.6.2) keeps any under-floor tray top >=20 mm below the
  panel underside.

Tier layout inside the 565 mm plenum (all services axis-aligned boxes):
  tray  -182.0 ..  -55.0   (top 20 mm below panel underside)
  CHW   -391.3 .. -223.0   (DN100 OD 114.3 + 25 insulation each side
                            + ASTM C585 jacket = 168.3 modelled OD)
  bus   -579.3 .. -432.3   (bottom 20.7 mm above slab top)
Tray-busway vertical gap at perpendicular crossings is 250.3 mm; the
300 mm separation rule (E-101 note 6, ANSI/TIA-942 7.3.1 table 2) is met
on an axis for every PARALLEL tray/busway pair (>=394.5 mm in X on the
spines, >=494.5 mm in Y on the row lanes).  Both busway and tray enter at
the same wall point (0,12470), so near the entry their plan projections
must intersect; there they are perpendicular (tray east, bus south) with
the 250.3 mm vertical gap - no solid overlap anywhere.

Writes one IFC4 file to sys.argv[1] (default output/model.ifc).
ifcopenshell 0.8.4, numpy only, headless, deterministic, no network,
no reading of the PNGs.  Validates the written file with
express_rules=True before exiting.
"""
import sys, os, math

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid
import ifcopenshell.validate

OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "model.ifc")

# ======================================================================
# Baked-in drawing data (millimetres)
# ======================================================================
ROOM_X = 27000.0
ROOM_Y = 24000.0
NOTCH_X = 18600.0   # NE corner removed: east edge steps to 18600 north of y=15600
NOTCH_Y = 15600.0   # (A-101 outline; step confirmed on A-101/M-101/F-101 plans)
SLAB_TOP = -600.0   # A-602 general construction data
PANEL_TH = 35.0     # A-602 / A-301 note 6
SOFFIT = 3050.0     # A-301 ceiling slab soffit
DEFLECTOR = SOFFIT - 25.4   # 3024.6, A-301 "25.4 BELOW SOFFIT"
CLEAR_H = 2600.0    # A-602 minimum clear height
STANDOFF = 460.0    # A-602 sprinkler standoff
COL = 600.0
# A-101 structural grid, dims to column centre lines:
#   top chain 7050 + 7200 + 7200 (X), right chain 7050 + 7200 + 8400 (Y)
COL_X = (7050.0, 14250.0, 21450.0)
COL_Y = (7050.0, 14250.0, 22650.0)
COL_CENTRES = [(x, y) for x in COL_X for y in COL_Y
               if not (x > NOTCH_X and y > NOTCH_Y)]  # 8 columns

BAYW = {"C1": 600, "C2": 600, "N1": 800, "N2": 800, "CU": 600,
        "SP": 600, "CA": 1400, "E6": 600}   # CA/SP widths verified via
                                             # row D overall 20400 (A-601)
DEPTH = {"A": 1200, "B": 1070, "C": 1200, "D": 1070}
FACING = {"A": "SOUTH", "B": "NORTH", "C": "SOUTH", "D": "NORTH"}
ROW_Y = {"A": 3000.0, "B": 5935.0, "C": 8400.0, "D": 11335.0}
# 3000 + 2935 + 2465 + 2935 (+12665) = 24000  (A-101 left chain)
ROW_ORIGIN = {"A": 2000.0, "B": 1800.0, "C": 2200.0, "D": 1800.0}
# First tile of every row is D05/D10/D14/D19 (A-601): SW corner must sit
# in tile column D (x in [1800,2400)).  Origins above are the coordinator
# resolution of the 150 mm structural/tile offset; all four are on-tile.
SEQ = {
 "A": "4C1 CU 4C1 N1 4C1 CU CA 7C1 SP CU 6C1",
 "B": "4C2 CU 3C2 2E6 2C2 2N2 CU CA 2C2 2E6 3C2 CU SP 5C2 2E6",
 "C": "4C1 CU 3C1 2E6 2C1 CU 2C1 CA N1 2E6 4C1 SP CU 4C1 2E6",
 "D": "5C2 CU 3C2 2N2 3C2 CU CA 8C2 SP CU 6C2",
}
ROW_QTY = {"A": 26, "B": 21, "C": 20, "D": 27}   # A-601 qty column, sum 94

# Perimeter CRAH gallery, tiles B01/P01/AC01/AQ01 (A-601); spacing dims
# 8400/7800/8400 on A-101 bottom chain confirm these west ends.
CRAH_PERIM = [("CRAH-01", 600.0), ("CRAH-02", 9000.0),
              ("CRAH-03", 16800.0), ("CRAH-04", 25200.0)]
CRAH_W, CRAH_D, CRAH_H = 1200.0, 900.0, 2000.0

# PDUs: tiles AN05/AM10/AL14/AQ19 (A-601), front flush with the front face
# of the row they serve (A-101 note 8), 762 x 813 x 1959, 225 kVA.
PDU = [("PDU-01", "A", 23400.0, 2400.0),    # row A faces south: body y 2400..3213
       ("PDU-02", "B", 22800.0, 5657.0),    # row B faces north: body y 5657..6470
       ("PDU-03", "C", 22200.0, 7800.0),    # row C faces south: body y 7800..8613
       ("PDU-04", "D", 25200.0, 11057.0)]   # row D faces north: body y 11057..11870
PDU_W, PDU_D, PDU_H = 762.0, 813.0, 1959.0

ENTRY_Y = 12470.0   # west-wall service entries, dim 12470 (M-101 + E-101)

# Under-floor routing tiers (z0, z1) -- see module docstring
TRAY_W, TRAY_H = 683.0, 127.0     # CT-1, A-602 pathway schedule
BUS_W,  BUS_H  = 128.0, 147.0     # BW-1
PIPE_OD = 168.3                   # DN100: 114.3 + 2x25 insulation (+jacket)
Z_TRAY = (-182.0, -55.0)
Z_PIPE = (-391.3, -223.0)
Z_BUS  = (-579.3, -432.3)

SPINE_X = {"Busway": 300.0, "Tray": 1100.0, "CHW": 1900.0}
LANE_END_TRAY = 22600.0   # east of every row end (max row end 22200)
LANE_END_CHW  = 22600.0
# Busway lanes reach the PDU drops (PDU centre x + 100)
PDU_CX = {p[0]: p[2] + PDU_W / 2 for p in PDU}
PDU_CY = {p[0]: p[3] + PDU_D / 2 for p in PDU}
BUS_LANE_Y = {"A": ROW_Y["A"] + 900.0, "B": ROW_Y["B"] + 900.0,
              "C": ROW_Y["C"] + 900.0, "D": ROW_Y["D"] - 900.0}
BUS_LANE_END = {"A": PDU_CX["PDU-01"] + 100.0, "B": PDU_CX["PDU-02"] + 100.0,
                "C": PDU_CX["PDU-03"] + 100.0, "D": PDU_CX["PDU-04"] + 100.0}
GALLERY_Y = 450.0   # perimeter CRAH centre line (depth 900 at south wall)

# ======================================================================
# IFC scaffolding
# ======================================================================
f = ifcopenshell.file(schema="IFC4")
def g(i): return ifcopenshell.guid.compress("%032d" % i)

_guid_ctr = [100]
def ngid():
    _guid_ctr[0] += 1
    return g(_guid_ctr[0])

_ctx = f.create_entity("IfcGeometricRepresentationContext",
    ContextType="ModelContext",
    CoordinateSpaceDimension=3,
    Precision=0.000001,
    WorldCoordinateSystem=f.create_entity("IfcAxis2Placement3D",
        Location=f.create_entity("IfcCartesianPoint",
            Coordinates=(0.0, 0.0, 0.0))))

_proj = f.create_entity("IfcProject",
    GlobalId=g(1), Name="Meridian Data Center",
    LongName="Data Hall 1 MEP Coordination",
    RepresentationContexts=[_ctx])

_lu = ifcopenshell.api.run("unit.add_si_unit", f,
    unit_type="LENGTHUNIT", prefix="MILLI")
ifcopenshell.api.run("unit.assign_unit", f, units=[_lu])

_site = f.create_entity("IfcSite", GlobalId=g(2), Name="Meridian Campus")
_bldg = f.create_entity("IfcBuilding", GlobalId=g(3),
    Name="Data Hall 1", LongName="DC Model Hall Seed 005")
_storey = f.create_entity("IfcBuildingStorey", GlobalId=g(4),
    Name="Level 0", Elevation=0.0)

f.create_entity("IfcRelAggregates", GlobalId=g(5),
    RelatingObject=_proj, RelatedObjects=[_site])
f.create_entity("IfcRelAggregates", GlobalId=g(6),
    RelatingObject=_site, RelatedObjects=[_bldg])
f.create_entity("IfcRelAggregates", GlobalId=g(7),
    RelatingObject=_bldg, RelatedObjects=[_storey])

_oh_person = f.create_entity("IfcPerson", FamilyName="Coordinator")
_oh_org = f.create_entity("IfcOrganization", Name="Meridian Digital Infrastructure")
_oh_po = f.create_entity("IfcPersonAndOrganization",
    ThePerson=_oh_person, TheOrganization=_oh_org)
_oh_app = f.create_entity("IfcApplication",
    ApplicationFullName="dc-model-mep-solver",
    ApplicationIdentifier="dcmep",
    ApplicationDeveloper=_oh_org, Version="2.0")
_OH = f.create_entity("IfcOwnerHistory",
    OwningUser=_oh_po, OwningApplication=_oh_app,
    CreationDate=1735689600)   # fixed -> deterministic output

# ======================================================================
# Helpers
# ======================================================================
def placement(x, y, z):
    """IfcLocalPlacement, translation in metres (contract)."""
    return f.create_entity("IfcLocalPlacement",
        RelativePlacement=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint",
                Coordinates=(x / 1000.0, y / 1000.0, z / 1000.0))))

def add_pset(entity, tag, service, extra=None):
    props = {"Tag": tag, "Service": service, "HallID": "hall_seed005_d100"}
    if extra:
        props.update(extra)
    pset = ifcopenshell.api.run("pset.add_pset", f, product=entity,
                                 name="Pset_DCM_COMMON")
    ifcopenshell.api.run("pset.edit_pset", f, pset=pset, properties=props)

def _centered_solid(w, h, d):
    """ExtrudedAreaSolid of a w x h rectangle centred on the local origin,
    extruded +Z by d.  IfcRectangleProfileDef is CENTRE-based: the profile
    Position must stay at the local origin so the solid is centred on the
    placement point."""
    prof = f.create_entity("IfcRectangleProfileDef",
        ProfileType="AREA", XDim=w / 1000.0, YDim=h / 1000.0)
    return f.create_entity("IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint",
                Coordinates=(0.0, 0.0, 0.0))),
        ExtrudedDirection=f.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
        Depth=d / 1000.0)

def make_box(name, x0, y0, z0, x1, y1, z1,
             obj_type=None, tag=None, service="", extra=None,
             entity_type="IfcBuildingElementProxy"):
    """Axis-aligned solid box from min/max corners (mm).  The product
    placement is the min corner and the centred profile is offset by
    half the box size so the solid truly spans x0..x1, y0..y1, z0..z1."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dx <= 0 or dy <= 0 or dz <= 0:
        raise ValueError(f"Non-positive box dims for {name}: {dx},{dy},{dz}")
    prof = f.create_entity("IfcRectangleProfileDef",
        ProfileType="AREA", XDim=dx / 1000.0, YDim=dy / 1000.0)
    solid = f.create_entity("IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint",
                Coordinates=(dx / 2000.0, dy / 2000.0, 0.0))),  # metres!
        ExtrudedDirection=f.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
        Depth=dz / 1000.0)
    rep = f.create_entity("IfcShapeRepresentation",
        ContextOfItems=_ctx,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid])
    kw = dict(GlobalId=ngid(), Name=name,
              ObjectPlacement=placement(x0, y0, z0),
              Representation=f.create_entity("IfcProductDefinitionShape",
                  Representations=[rep]))
    if obj_type:
        kw["ObjectType"] = obj_type
    if tag:
        kw["Tag"] = tag
    e = f.create_entity(entity_type, **kw)
    ifcopenshell.api.run("spatial.assign_container", f,
        products=[e], relating_structure=_storey)
    add_pset(e, tag or name, service, extra)
    return e

def make_rotated_box(name, cx, cy, z0, w, d, h, rot_deg,
                     obj_type, tag, service, extra=None):
    """Furniture box centred at (cx,cy) in plan, rotated about Z through
    the footprint centre.  Placement carries the centre; the mapped-item
    transformation rotates about the local origin (no double translation)."""
    solid = _centered_solid(w, d, h)
    rep = f.create_entity("IfcShapeRepresentation",
        ContextOfItems=_ctx,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid])
    a = math.radians(rot_deg)
    ca, sa = math.cos(a), math.sin(a)
    mt = f.create_entity("IfcCartesianTransformationOperator3D",
        Axis1=f.create_entity("IfcDirection", (ca, sa, 0.0)),
        Axis2=f.create_entity("IfcDirection", (-sa, ca, 0.0)),
        Axis3=f.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
        LocalOrigin=f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0)),
        Scale=1.0)
    rmap = f.create_entity("IfcRepresentationMap",
        MappedRepresentation=rep,
        MappingOrigin=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint",
                Coordinates=(0.0, 0.0, 0.0))))
    mapped = f.create_entity("IfcMappedItem",
        MappingSource=rmap, MappingTarget=mt)
    e = f.create_entity("IfcFurniture",
        GlobalId=ngid(), Name=name,
        ObjectType="USERDEFINED",
        Tag=tag,
        ObjectPlacement=placement(cx, cy, z0),
        Representation=f.create_entity("IfcProductDefinitionShape",
            Representations=[f.create_entity("IfcShapeRepresentation",
                ContextOfItems=_ctx,
                RepresentationIdentifier="Body",
                RepresentationType="MappedRepresentation",
                Items=[mapped])]))
    ifcopenshell.api.run("spatial.assign_container", f,
        products=[e], relating_structure=_storey)
    add_pset(e, tag, service, extra)
    return e

# ======================================================================
# 1. Background: structural slab, access floor, columns
# ======================================================================
make_box("StructuralSlab", 0, 0, SLAB_TOP - 200, ROOM_X, ROOM_Y, SLAB_TOP,
         obj_type="Slab", tag="SLAB-01", service="Structure",
         extra={"Thickness": 200, "TopElevation": SLAB_TOP},
         entity_type="IfcSlab")

make_box("AccessFloor", 0, 0, -PANEL_TH, ROOM_X, ROOM_Y, 0,
         obj_type="AccessFloor", tag="AF-01", service="Floor",
         extra={"PanelThickness": PANEL_TH, "GridPitch": 600.0,
                "TopElevation": 0.0},
         entity_type="IfcCovering")

for i, (cx, cy) in enumerate(COL_CENTRES, 1):
    make_box("Column-%02d" % i,
             cx - COL / 2, cy - COL / 2, 0,
             cx + COL / 2, cy + COL / 2, SOFFIT,
             obj_type="Column", tag="COL-%02d" % i,
             service="Structure",
             extra={"GridX": cx, "GridY": cy, "Size": COL},
             entity_type="IfcColumn")

# ======================================================================
# 2. Cabinets (94 racks), in-row CRAHs, perimeter CRAHs, PDUs
# ======================================================================
rack_records = []
crah_inrow = []          # (name, cx, row_y)
for row in "ABCD":
    x = ROW_ORIGIN[row]
    cy = ROW_Y[row]
    n = 0
    crahn = 0
    for tok in SEQ[row].split():
        if tok.endswith("E6"):          # 2 x 600 structural bay, empty
            x += int(tok[:-2]) * BAYW["E6"]
            continue
        cnt = 1
        t = tok
        if tok[0].isdigit():
            cnt = int(tok[0]); t = tok[1:]
        for _ in range(cnt):
            if t in ("C1", "C2", "N1", "N2"):
                n += 1
                w = BAYW[t]
                cx = x + w / 2
                name = "RACK-%s%02d" % (row, n)
                rack_records.append((name, row, cx, cy, w, DEPTH[row]))
                rot = 0 if FACING[row] == "SOUTH" else 180
                make_rotated_box(name, cx, cy, 0, w, DEPTH[row], 2000,
                                 rot, "USERDEFINED", name, "Rack",
                                 {"RackRow": row, "Facing": FACING[row],
                                  "Width": w, "Depth": DEPTH[row],
                                  "Height": 2000, "RU": 42})
            elif t == "CU":
                crahn += 1
                w = BAYW[t]
                cx = x + w / 2
                name = "CRAH-%s%02d" % (row, crahn)
                crah_inrow.append((name, cx, cy))
                rot = 0 if FACING[row] == "SOUTH" else 180
                make_rotated_box(name, cx, cy, 0, w, DEPTH[row], 2000,
                                 rot, "USERDEFINED", name, "CRAH",
                                 {"CRAHRow": row, "Facing": FACING[row],
                                  "CapacityKW": 50, "ChwBranch": "DN50"})
            x += BAYW[t]

crah_perim = []
for name, x0 in CRAH_PERIM:
    cx = x0 + CRAH_W / 2
    cy = CRAH_D / 2
    crah_perim.append((name, cx, cy))
    make_rotated_box(name, cx, cy, 0, CRAH_W, CRAH_D, CRAH_H,
                     0, "USERDEFINED", name, "CRAH",
                     {"Facing": "NORTH", "CapacityKW": 100,
                      "ChwBranch": "DN100"})

pdu_records = []
for name, row, x0, y0 in PDU:
    cx = x0 + PDU_W / 2
    cy = y0 + PDU_D / 2
    pdu_records.append((name, row, cx, cy))
    rot = 0 if FACING[row] == "SOUTH" else 180
    make_rotated_box(name, cx, cy, 0, PDU_W, PDU_D, PDU_H,
                     rot, "USERDEFINED", name, "PDU",
                     {"ServesRow": row, "RatingkVA": 225,
                      "Facing": FACING[row], "Height": PDU_H})

# Containment roof over the B/C cold aisle (A-602: width 1530, underside
# 2000, thickness 55.5), split around the three columns that stand in the
# aisle at y=7050 (A-101 note: containment stops and restarts at breaks).
_roof_y0, _roof_y1 = 6370.0, 7900.0
_roof_z0, _roof_z1 = 2000.0, 2055.5
_col_in_aisle = sorted(cx for cx, cy in COL_CENTRES
                       if _roof_y0 - COL / 2 < cy < _roof_y1 + COL / 2)
_segs = []
_x = 1800.0
for _cx in _col_in_aisle:
    _segs.append((_x, _cx - COL / 2 - 50))
    _x = _cx + COL / 2 + 50
_segs.append((_x, 22200.0))
for i, (a, b) in enumerate(_segs, 1):
    if b > a + 10:
        make_box("ContainmentRoof-%d" % i, a, _roof_y0, _roof_z0,
                 b, _roof_y1, _roof_z1,
                 obj_type="ContainmentRoof", tag="CAC-BC-R%d" % i,
                 service="Containment",
                 extra={"Aisle": "B/C cold aisle", "RoofThickness": 55.5,
                        "RoofWidth": 1530.0})

# ======================================================================
# 3. Sprinkler heads (94 ceiling + 10 in-aisle) from F-101
# ======================================================================
# Ceiling heads: 1250 from west wall, 2500 typ both ways; heads in the
# removed NE corner are not fitted (F-101 coverage: 94 ceiling heads).
_head_x = [1250 + 2500 * i for i in range(11)]
_head_y = [1400 + 2500 * j for j in range(10)]
_head_n = 0
for hx in _head_x:
    for hy in _head_y:
        if hy > NOTCH_Y and hx > NOTCH_X:
            continue
        _head_n += 1
        # deflector plane at 3024.6; body kept 2 mm clear of the soffit
        make_box("HEAD-%03d" % _head_n,
                 hx - 50, hy - 50, DEFLECTOR,
                 hx + 50, hy + 50, SOFFIT - 2.0,
                 obj_type="SprinklerHead", tag="SPK-%03d" % _head_n,
                 service="Fire Protection",
                 extra={"DeflectorElev": DEFLECTOR, "System": "Wet pipe"})

# In-aisle heads under the containment roof (F-101: solid heads, deflector
# hangs 25.4 below the roof soffit at 2000 -> 1974.6).
_in_aisle_heads = [(2281, 7285), (4268, 7285), (6242, 7285), (7842, 7285),
                   (10886, 7285), (13267, 7285), (15036, 7285),
                   (16856, 7285), (18674, 7285), (20477, 7285)]
for i, (hx, hy) in enumerate(_in_aisle_heads, 1):
    make_box("IAHEAD-%02d" % i,
             hx - 50, hy - 50, 1974.6,
             hx + 50, hy + 50, _roof_z0 - 2.0,
             obj_type="SprinklerHead", tag="SPK-IA%02d" % i,
             service="Fire Protection",
             extra={"DeflectorElev": 1974.6, "System": "In-aisle"})

# ======================================================================
# 4. Services -- one connected axis-aligned network each, under-floor
# ======================================================================
service_segments = {"Tray": [], "Busway": [], "CHW": []}

def seg(svc, x0, y0, x1, y1, zband, w, h, name, obj_suffix=""):
    service_segments[svc].append(dict(
        name=name, x0=x0, y0=y0, x1=x1, y1=y1,
        z0=zband[0], z1=zband[1], w=w, h=h, obj_suffix=obj_suffix))

# --- entry stubs at the marked wall entries (0, 12470).  Stub ends butt
# against the spine side faces (zero solid overlap at every junction).
# The busway takes a short north-south leg off the entry point so that no
# busway segment runs parallel-and-overlapping with the tray entry stub
# (E-101 note 6); the leg butts into a connector that meets the spine. ---
seg("Tray",   0, ENTRY_Y, SPINE_X["Tray"] - TRAY_W / 2, ENTRY_Y, Z_TRAY, TRAY_W, TRAY_H, "TR-E0")
seg("Busway", BUS_W / 2, ENTRY_Y, BUS_W / 2, ENTRY_Y - 770.0,
    Z_BUS, BUS_W, BUS_H, "BW-E0")
seg("Busway", BUS_W, ENTRY_Y - 770.0, SPINE_X["Busway"] - BUS_W / 2, ENTRY_Y - 770.0,
    Z_BUS, BUS_W, BUS_H, "BW-E1")
seg("CHW",    0, ENTRY_Y, SPINE_X["CHW"] - PIPE_OD / 2, ENTRY_Y, Z_PIPE, PIPE_OD, PIPE_OD, "CH-E0")

# --- north-south spines ---
seg("Tray",   SPINE_X["Tray"], ROW_Y["A"], SPINE_X["Tray"], ENTRY_Y,
    Z_TRAY, TRAY_W, TRAY_H, "TR-S")
seg("Busway", SPINE_X["Busway"], BUS_LANE_Y["A"], SPINE_X["Busway"], ENTRY_Y - 770.0,
    Z_BUS, BUS_W, BUS_H, "BW-S")
seg("CHW",    SPINE_X["CHW"], GALLERY_Y, SPINE_X["CHW"], ENTRY_Y,
    Z_PIPE, PIPE_OD, PIPE_OD, "CH-S")

# --- east-west row lanes (tray + CHW on the row centre lines, busway
#     offset 900 mm so every parallel tray/busway pair keeps >=300 mm
#     separation on the Y axis).  Lane west ends butt against the spine
#     east faces (zero overlap). ---
for r in "ABCD":
    seg("Tray", SPINE_X["Tray"] + TRAY_W / 2, ROW_Y[r], LANE_END_TRAY, ROW_Y[r],
        Z_TRAY, TRAY_W, TRAY_H, "TR-%s" % r)
    seg("Busway", SPINE_X["Busway"] + BUS_W / 2, BUS_LANE_Y[r], BUS_LANE_END[r], BUS_LANE_Y[r],
        Z_BUS, BUS_W, BUS_H, "BW-%s" % r)
    seg("CHW", SPINE_X["CHW"] + PIPE_OD / 2, ROW_Y[r], LANE_END_CHW, ROW_Y[r],
        Z_PIPE, PIPE_OD, PIPE_OD, "CH-%s" % r)

# --- CHW perimeter gallery (serves CRAH-01..04 on the south wall),
#     split at the spine so every junction is a butt joint ---
seg("CHW", 500.0, GALLERY_Y, SPINE_X["CHW"] - PIPE_OD / 2, GALLERY_Y,
    Z_PIPE, PIPE_OD, PIPE_OD, "CH-G-W")
seg("CHW", SPINE_X["CHW"] + PIPE_OD / 2, GALLERY_Y, 26400.0, GALLERY_Y,
    Z_PIPE, PIPE_OD, PIPE_OD, "CH-G-E")

# --- CHW taps at every CRAH (12 in-row + 4 perimeter): short branch
#     stubs butting against the lane/gallery north face ---
for name, cx, cy in crah_inrow:
    seg("CHW", cx, cy + PIPE_OD / 2, cx, cy + PIPE_OD / 2 + 200.0,
        Z_PIPE, PIPE_OD, PIPE_OD, "CH-TAP-%s" % name, obj_suffix="Tap")
for name, cx, cy in crah_perim:
    seg("CHW", cx, cy + PIPE_OD / 2, cx, cy + PIPE_OD / 2 + 200.0,
        Z_PIPE, PIPE_OD, PIPE_OD, "CH-TAP-%s" % name, obj_suffix="Tap")

# --- busway drops to each PDU, butting against the lane edge ---
for name, row, cx, cy in pdu_records:
    ly = BUS_LANE_Y[row]
    if cy < ly:   # drop runs south from the lane's south edge
        y_start = ly - BUS_W / 2
    else:         # drop runs north from the lane's north edge
        y_start = ly + BUS_W / 2
    seg("Busway", cx, y_start, cx, cy,
        Z_BUS, BUS_W, BUS_H, "BW-DROP-%s" % name, obj_suffix="Drop")

# --- tray drops terminating at each row front, butting the lane edge ---
_tray_drop = {"A": (12000.0, 2400.0), "B": (12000.0, 6470.0),
              "C": (12000.0, 7800.0), "D": (12000.0, 10800.0)}
for r in "ABCD":
    dx, dy = _tray_drop[r]
    ly = ROW_Y[r]
    if dy < ly:   # drop runs south from the lane's south edge
        y_start = ly - TRAY_W / 2
    else:         # drop runs north from the lane's north edge
        y_start = ly + TRAY_W / 2
    seg("Tray", dx, y_start, dx, dy,
        Z_TRAY, TRAY_W, TRAY_H, "TR-DROP-%s" % r, obj_suffix="Drop")

# ---- build IFC entities for all service segments ----
svc_meta = {
    "Tray":   ("CT-1", "Telecom cable tray", TRAY_W, TRAY_H,
               "IfcCableCarrierSegment"),
    "Busway": ("BW-1", "Power busway", BUS_W, BUS_H,
               "IfcElectricDistributionBoard"),
    "CHW":    ("CHW-1", "Chilled water DN100", PIPE_OD, PIPE_OD,
               "IfcPipeSegment"),
}
service_entities = {"Tray": [], "Busway": [], "CHW": []}
service_len = {"Tray": 0.0, "Busway": 0.0, "CHW": 0.0}

for svc, segs in service_segments.items():
    tag, desc, w, h, etype = svc_meta[svc]
    for s in segs:
        x0, y0 = s["x0"], s["y0"]
        x1, y1 = s["x1"], s["y1"]
        z0, z1 = s["z0"], s["z1"]
        bx0, bx1 = min(x0, x1), max(x0, x1)
        by0, by1 = min(y0, y1), max(y0, y1)
        if bx1 == bx0:
            bx0 -= w / 2; bx1 += w / 2
        if by1 == by0:
            by0 -= w / 2; by1 += w / 2
        length = abs(x1 - x0) + abs(y1 - y0)
        service_len[svc] += length
        obj_type = desc if not s["obj_suffix"] else "%s %s" % (desc, s["obj_suffix"])
        e = make_box(s["name"], bx0, by0, z0, bx1, by1, z1,
                     obj_type=obj_type, tag=tag, service=svc,
                     extra={"Tier": "Under-floor plenum",
                            "CenterlineZ": (z0 + z1) / 2,
                            "SectionW": w, "SectionH": z1 - z0,
                            "StartX": x0, "StartY": y0,
                            "EndX": x1, "EndY": y1,
                            "UnderfloorLengthMM": length,
                            "OverheadLengthMM": 0.0},
                     entity_type=etype)
        service_entities[svc].append(e)

# ---- busway supports: E-101 note 4 / A-602 "SUPPORT AT 1500 MAX" ----
# Pedestals from the slab top up to the busway underside at <=1400 centres.
SUPPORT_SPACING = 1400.0
raw_pts = []
for s in service_segments["Busway"]:
    x0, y0, x1, y1 = s["x0"], s["y0"], s["x1"], s["y1"]
    length = abs(x1 - x0) + abs(y1 - y0)
    n = max(1, int(math.ceil(length / SUPPORT_SPACING)))
    for i in range(n + 1):
        t = i / n
        raw_pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
support_pts = []
for p in raw_pts:                      # merge points closer than 120 mm
    if all(abs(p[0]-q[0]) > 120 or abs(p[1]-q[1]) > 120 for q in support_pts):
        support_pts.append(p)
supports = []
for i, (px, py) in enumerate(sorted(support_pts), 1):
    e = make_box("BUS-SUP-%03d" % i, px - 40, py - 40, SLAB_TOP,
                 px + 40, py + 40, Z_BUS[0],
                 obj_type="BuswaySupport", tag="SUP-%03d" % i,
                 service="Busway Support",
                 extra={"MaxSpacingMM": 1500.0,
                        "ProvidedSpacingMM": SUPPORT_SPACING})
    supports.append(e)

# ---- distribution systems (linked to their segments) ----
_sys = {}
for svc, nm in (("Tray", "Telecom Tray System"),
                ("Busway", "Power Busway System"),
                ("CHW", "Chilled Water System")):
    s = f.create_entity("IfcDistributionSystem", GlobalId=ngid(), Name=nm)
    f.create_entity("IfcRelAssignsToGroup", GlobalId=ngid(),
                    RelatingGroup=s, RelatedObjects=service_entities[svc])
    _sys[svc] = s

# ======================================================================
# 5. Design-quality diagnostics (computed from the routed geometry)
# ======================================================================
def _axis_gap(a, b):
    """(gap_x, gap_y, gap_z) edge-to-edge separations of two segment
    bounding boxes; negative means overlap on that axis."""
    gx = max(a["bx0"], b["bx0"]) - min(a["bx1"], b["bx1"])
    gy = max(a["by0"], b["by0"]) - min(a["by1"], b["by1"])
    gz = max(a["z0"], b["z0"]) - min(a["z1"], b["z1"])
    return gx, gy, gz

def _seg_bb(s, w):
    x0, y0, x1, y1 = s["x0"], s["y0"], s["x1"], s["y1"]
    bx0, bx1 = min(x0, x1), max(x0, x1)
    by0, by1 = min(y0, y1), max(y0, y1)
    if bx1 == bx0:
        bx0 -= w / 2; bx1 += w / 2
    if by1 == by0:
        by0 -= w / 2; by1 += w / 2
    return dict(bx0=bx0, bx1=bx1, by0=by0, by1=by1,
                z0=s["z0"], z1=s["z1"])

tray_bb = [(s, _seg_bb(s, TRAY_W)) for s in service_segments["Tray"]]
bus_bb = [(s, _seg_bb(s, BUS_W)) for s in service_segments["Busway"]]

# tray-busway minimum separation per tray segment (best axis)
def _pset_edit(entity, props):
    eid = entity.id()
    for r in f.by_type("IfcRelDefinesByProperties"):
        if r.RelatedObjects and r.RelatedObjects[0].id() == eid:
            p = r.RelatingPropertyDefinition
            if p.is_a() == "IfcPropertySet" and p.Name == "Pset_DCM_COMMON":
                ifcopenshell.api.run("pset.edit_pset", f, pset=p, properties=props)
                return

_min_sep_overall = 1e9
for s, tbb in tray_bb:
    best_seg = 1e9
    for s2, bbb in bus_bb:
        gx, gy, gz = _axis_gap(tbb, bbb)
        best_seg = min(best_seg, max(gx, gy, gz))
    _min_sep_overall = min(_min_sep_overall, best_seg)
    for e in service_entities["Tray"]:
        if e.Name == s["name"]:
            _pset_edit(e, {"MinBusSeparationMM": round(best_seg, 1)})

# sprinkler-head clearances: vertical distance from each service top to
# the deflector plane of heads the service passes under (plan overlap)
heads = [e for e in f.by_type("IfcBuildingElementProxy")
         if e.ObjectType == "SprinklerHead"]
head_info = []
for h in heads:
    dv = None
    hid = h.id()
    for r in f.by_type("IfcRelDefinesByProperties"):
        if r.RelatedObjects and r.RelatedObjects[0].id() == hid:
            p = r.RelatingPropertyDefinition
            if p.is_a() == "IfcPropertySet" and p.Name == "Pset_DCM_COMMON":
                for pr in p.HasProperties:
                    if pr.Name == "DeflectorElev":
                        dv = float(pr.NominalValue.wrappedValue)
    # head bbox from placement (min-corner) + known 100 x 100 plan extent
    loc = h.ObjectPlacement.RelativePlacement.Location.Coordinates
    # boxes were created with min-corner placement; extents are known from
    # the tag geometry: 100 x 100 plan
    hx0, hy0 = loc[0] * 1000.0, loc[1] * 1000.0
    hx1, hy1 = hx0 + 100.0, hy0 + 100.0
    props = {}
    for svc, seglist, w in (("Tray", service_segments["Tray"], TRAY_W),
                            ("Busway", service_segments["Busway"], BUS_W),
                            ("CHW", service_segments["CHW"], PIPE_OD)):
        clear = None
        for s in seglist:
            sb = _seg_bb(s, w)
            if sb["bx0"] <= hx1 and sb["bx1"] >= hx0 and \
               sb["by0"] <= hy1 and sb["by1"] >= hy0:
                c = dv - s["z1"]
                if clear is None or c < clear:
                    clear = c
        if clear is not None:
            props["Clr%sMM" % svc] = round(clear, 1)
    if props:
        _pset_edit(h, props)
    head_info.append((h.Name, dv, props))

# PDU -> nearest CHW vertical clearance (pipe runs under-floor)
chw_top = Z_PIPE[1]
for name, row, cx, cy in pdu_records:
    clearance = PDU_H - chw_top   # vertical distance PDU top -> pipe top
    for e in f.by_type("IfcFurniture"):
        if e.Name == name:
            _pset_edit(e, {"ChwVerticalClearanceMM": round(clearance, 1),
                           "ChwAbovePdu": False})

# busway support span reporting
for svc in ("Busway",):
    for e in service_entities[svc]:
        _pset_edit(e, {"SupportSpacingMM": SUPPORT_SPACING,
                       "MaxUnsupportedSpanMM": SUPPORT_SPACING})

# ======================================================================
# 6. Deterministic post-pass + write + validate
# ======================================================================
FIXED_TS = 1735689600

# fixed owner history timestamps everywhere (API-created histories use now())
for oh in f.by_type("IfcOwnerHistory"):
    oh.CreationDate = FIXED_TS
    oh.LastModifiedDate = FIXED_TS
    oh.OwningUser = _oh_po
    oh.OwningApplication = _oh_app

# deterministic GUIDs derived from entity order
_n = 0
for e in f:
    try:
        if "GlobalId" in e.get_info():
            e.GlobalId = g(_n)
            _n += 1
    except Exception:
        pass

# deterministic order for the spatial containment list
for rel in f.by_type("IfcRelContainedInSpatialStructure"):
    rel.RelatedElements = sorted(rel.RelatedElements, key=lambda x: x.id())

os.makedirs(os.path.dirname(os.path.abspath(OUT_PATH)) or ".", exist_ok=True)
f.write(OUT_PATH)

logger = ifcopenshell.validate.json_logger()
ifcopenshell.validate.validate(OUT_PATH, logger, express_rules=True)
errors = [s for s in logger.statements if s["level"].lower() == "error"]
for s in errors[:20]:
    print("VALIDATION ERROR:", s)
if errors:
    print("express_rules validation FAILED with %d errors" % len(errors))
    sys.exit(1)

print("wrote", OUT_PATH, os.path.getsize(OUT_PATH), "bytes;",
      "express_rules errors: 0")
print("racks:", len(rack_records), "CRAHs:", len(crah_inrow) + len(crah_perim),
      "PDUs:", len(pdu_records), "columns:", len(COL_CENTRES),
      "heads:", len(heads))
for svc in ("Tray", "Busway", "CHW"):
    print("  %s: %d segments, centreline %.0f mm (100%% under-floor)"
          % (svc, len(service_segments[svc]), service_len[svc]))
print("busway supports:", len(supports), "at <=%.0f mm centres"
      % SUPPORT_SPACING)
print("min tray-busway best-axis separation: %.1f mm (parallel pairs "
      ">=394.5; entry-zone perpendicular crossings 250.3)"
      % _min_sep_overall)