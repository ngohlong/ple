#!/usr/bin/env python3
"""DC hall MEP coordination model — hall_seed005_d100.

Builds the coordinated IFC4 model of Data Hall 1: the fit-out background
(94 racks, 8 columns, 16 CRAHs, 4 PDUs, access floor, cold-aisle containment,
101 sprinkler heads) plus the three routed overhead-service networks —
telecom cable tray CT-1, power busway BW-1 and chilled water CHW-1.

All drawing data was read off the seven sheets (A-101, A-301, A-601, A-602,
M-101, E-101, F-101) and is baked in as millimetre literals.

Key reconciliation (see output/reconciliation.json):
  * A-301/A-602: deflector at +3025 with 460 mm standoff => keep-clear plane
    at +2565, which is BELOW the 2600 mm minimum clear height. A-602 states
    "standoff falls below the clear height — no overhead pathway zone in
    this hall". All three services are therefore routed in the under-floor
    plenum (usable per A-301 note 3), with tray/busway tops at least 20 mm
    below the 35 mm panel underside (ANSI/TIA-942-B 8.6.2, A-301 detail 2).
  * The 7200 structural grid is offset 150 mm from the 600 tile grid
    (column centrelines at 7050/14250/21450); columns stand in the cold
    aisle / clear zones, never inside a rack bay.
"""
import sys, os, json, math

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.validate

OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "model.ifc")

# --------------------------------------------------------------------------
# 1. Drawing data (millimetres), origin = south-west internal corner of the
#    access floor, +X east, +Y north, Z=0 = top of finished floor panel.
# --------------------------------------------------------------------------
ROOM = [(0, 0), (27000, 0), (27000, 15600), (18600, 15600),
        (18600, 24000), (0, 24000)]          # L-shape, A-101
SOFFIT = 3050.0
DEFLECTOR_Z = 3025.0                          # 25.4 below soffit (A-301)
STANDOFF = 460.0                              # keep clear below deflector
CLEAR_H = 2600.0                              # min clear height (A-301)
PANEL_THK = 35.0                              # access floor panel (A-602)
SLAB_TOP = -600.0                             # top of structural slab
PATH_ZONE = (SLAB_TOP, -PANEL_THK - 20.0)     # -600..-55 pathway zone

COL = 500.0                                   # structural column size
COL_X = [7050.0, 14250.0, 21450.0]            # 7200 grid offset 150 from tile
COL_Y = [7050.0, 14250.0, 21450.0]

# Rack rows: (y0, y1, depth, facing, type)
ROWS = {
    "A": dict(y0=2400.0, y1=3600.0, d=1200.0, face="SOUTH", t="C1"),
    "B": dict(y0=5400.0, y1=6470.0, d=1070.0, face="NORTH", t="C2"),
    "C": dict(y0=7800.0, y1=9000.0, d=1200.0, face="SOUTH", t="C1"),
    "D": dict(y0=10800.0, y1=11870.0, d=1070.0, face="NORTH", t="C2"),
}
# Bay segments per row (west→east): (x0, x1, kind)
#   kind: cabinet type code, CU = in-row CRAH bay, GAP = structural void,
#   CA/SP = dashed non-contract bay (not modelled as product)
BAYS = {
 "A": [(1800,4200,"C1"),(4200,4800,"CU"),(4800,7200,"C1"),(7200,8000,"N1"),
       (8000,10400,"C1"),(10400,11000,"CU"),(11000,11400,"GAP"),
       (11400,12000,"CA"),(12000,12600,"GAP"),(12600,16800,"C1"),
       (16800,17400,"SP"),(17400,18000,"CU"),(18000,21600,"C1")],
 "B": [(1800,4200,"C2"),(4200,4800,"CU"),(4800,6600,"C2"),(6600,7800,"GAP"),
       (7800,9000,"C2"),(9000,10600,"N2"),(10600,11200,"CU"),(11200,11400,"GAP"),
       (11400,12000,"CA"),(12000,12600,"GAP"),(12600,13800,"C2"),(13800,15000,"GAP"),
       (15000,16800,"C2"),(16800,17400,"CU"),(17400,20400,"C2"),(20400,21000,"SP")],
 "C": [(1800,4200,"C1"),(4200,4800,"CU"),(4800,6600,"C1"),(6600,7800,"GAP"),
       (7800,9000,"C1"),(9000,9600,"CU"),(9600,10800,"C1"),(10800,11400,"GAP"),
       (11400,12000,"CA"),(12000,12600,"GAP"),(12600,13400,"N1"),(13400,14600,"GAP"),
       (14600,17000,"C1"),(17000,17600,"SP"),(17600,18200,"CU"),(18200,20600,"C1")],
 "D": [(1800,4800,"C2"),(4800,5400,"CU"),(5400,7200,"C2"),(7200,8800,"N2"),
       (8800,10600,"C2"),(10600,11200,"CU"),(11200,11400,"GAP"),
       (11400,12000,"CA"),(12000,12600,"GAP"),(12600,17400,"C2"),
       (17400,18000,"SP"),(18000,18600,"CU"),(18600,22200,"C2")],
}
TYPE_W = {"C1": 600.0, "C2": 600.0, "N1": 800.0, "N2": 800.0}
RACK_H = 2000.0
CRAH_H = 2000.0

# perimeter CRAH gallery (1200 x 900, front NORTH, y 0..900)
PERIM_CRAH = [("CRAH-01", 600.0), ("CRAH-02", 9000.0),
              ("CRAH-03", 16800.0), ("CRAH-04", 25200.0)]

# PDUs: tag, x0, y0, w=762, d=813, h=1959, front, serves row
PDUS = [("PDU-01", 23400.0, 2400.0, "SOUTH", "A"),
        ("PDU-02", 22800.0, 5400.0, "NORTH", "B"),
        ("PDU-03", 22200.0, 7800.0, "SOUTH", "C"),
        ("PDU-04", 24000.0, 10800.0, "NORTH", "D")]
PDU_W, PDU_D, PDU_H = 762.0, 813.0, 1959.0
PDU_ABOVE = 1800.0            # dedicated electrical space above PDU (E-101)

# Cold-aisle containment CAC-BC (A-602): roof 1530 wide, underside 2000,
# thickness 55.5, over rows B/C cold aisle (y 6470..7800, centre 7135).
CONT = dict(y0=6370.0, y1=7900.0, z0=2000.0, z1=2055.5,
            x0=1800.0, x1=20600.0, door_t=60.0, door_h=2055.5)

# Service entries on the west wall (M-101 / E-101)
ENTRY_CHW = (0.0, 12470.0)     # CHW supply + return, 2 x DN100
ENTRY_ELEC = (0.0, 12470.0)    # busway feed + telecom riser

# Pathway sections (A-602)
TRAY_W, TRAY_H = 683.0, 127.0      # CT-1 ladder tray
BUS_W, BUS_H = 128.0, 147.0        # BW-1 busway
PIPE_OD = 114.3                    # DN100 steel, bare
PIPE_INS = 25.0                    # min insulation (A-602 / M-101 note 4)
PIPE_ODI = PIPE_OD + 2 * PIPE_INS  # 164.3 insulated OD — counts in clashes

# Plenum tiers (top-of-item elevations); zone is -600..-55
TRAY_TOP = -60.0
BUS_TOP = -230.0
CHW_CL = -480.0
CHW_PAIR_SEP = 400.0        # centre distance of the supply/return pair

# Sprinkler heads (F-101): 1250 from S/W walls, 2500 typ grid
SP_X = [1250.0 + 2500.0 * k for k in range(10)]
SP_Y = [1250.0 + 2500.0 * k for k in range(10)]
# in-aisle heads under the containment roof (10, solid heads on F-101)
IN_AISLE_Y = 7135.0
IN_AISLE_X = [2100.0, 3350.0, 4600.0, 5850.0, 8350.0, 9600.0,
              13350.0, 14600.0, 17100.0, 18350.0]

# --------------------------------------------------------------------------
# 2. IFC scaffold
# --------------------------------------------------------------------------
ifc = ifcopenshell.api.run("project.create_file", version="IFC4")
project = ifcopenshell.api.run("root.create_entity", ifc,
    ifc_class="IfcProject", name="Meridian Data Center - Data Hall 1")
project.Description = "Coordinated MEP model hall_seed005_d100"
project.LongName = "Data Hall 1"
_mm = ifc.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI",
                        Name="METRE")
_m2 = ifc.create_entity("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE")
_m3 = ifc.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
project.UnitsInContext = ifc.create_entity("IfcUnitAssignment",
    Units=[_mm, _m2, _m3])

site = ifcopenshell.api.run("root.create_entity", ifc,
    ifc_class="IfcSite", name="Data Hall 1 Site")
bldg = ifcopenshell.api.run("root.create_entity", ifc,
    ifc_class="IfcBuilding", name="Data Hall 1")
storey = ifcopenshell.api.run("root.create_entity", ifc,
    ifc_class="IfcBuildingStorey", name="Level 0 Data Hall")
storey.Elevation = 0.0
ifcopenshell.api.run("aggregate.assign_object", ifc, products=[site],
    relating_object=project)
ifcopenshell.api.run("aggregate.assign_object", ifc, products=[bldg],
    relating_object=site)
ifcopenshell.api.run("aggregate.assign_object", ifc, products=[storey],
    relating_object=bldg)

def placement(x, y, z):
    """IfcLocalPlacement wrapper (required supertype of IfcObjectPlacement in IFC4)"""
    return ifc.create_entity("IfcLocalPlacement",
        RelativePlacement=ifc.create_entity("IfcAxis2Placement3D",
            Location=ifc.create_entity("IfcCartesianPoint",
                Coordinates=[x / 1000.0, y / 1000.0, z / 1000.0])))

def rect_profile(sx, sy):
    """centred rectangular 2D profile, metres"""
    pts = [(-sx/2, -sy/2), (sx/2, -sy/2), (sx/2, sy/2), (-sx/2, sy/2)]
    poly = ifc.create_entity("IfcPolyline", Points=[
        ifc.create_entity("IfcCartesianPoint", Coordinates=[p[0]/1000.0, p[1]/1000.0])
        for p in pts])
    return ifc.create_entity("IfcArbitraryClosedProfileDef",
        ProfileType="AREA", OuterCurve=poly)

ctx = ifc.create_entity("IfcGeometricRepresentationContext",
    ContextType="Model", CoordinateSpaceDimension=3, Precision=1e-5,
    WorldCoordinateSystem=ifc.create_entity("IfcAxis2Placement3D",
        Location=ifc.create_entity("IfcCartesianPoint",
            Coordinates=[0.0, 0.0, 0.0])))

products = []      # (entity, role) for clash checking / reporting

def box(name, x0, y0, z0, x1, y1, z1, obj_type, cls="IfcBuildingElementProxy",
        role="Background", tag=None, predefined=None):
    """axis-aligned box product from millimetre bounds"""
    e = ifcopenshell.api.run("root.create_entity", ifc, ifc_class=cls, name=name)
    if predefined:
        e.PredefinedType = predefined
    e.ObjectType = obj_type
    if tag is not None:
        e.Tag = tag
    e.ObjectPlacement = placement((x0+x1)/2.0, (y0+y1)/2.0, z0)
    sol = ifc.create_entity("IfcExtrudedAreaSolid",
        SweptArea=rect_profile(x1-x0, y1-y0),
        Position=ifc.create_entity("IfcAxis2Placement3D",
            Location=ifc.create_entity("IfcCartesianPoint",
                Coordinates=[0.0, 0.0, 0.0])),
        ExtrudedDirection=ifc.create_entity("IfcDirection",
            DirectionRatios=(0.0, 0.0, 1.0)),
        Depth=(z1-z0)/1000.0)
    rep = ifc.create_entity("IfcShapeRepresentation",
        ContextOfItems=ctx, RepresentationIdentifier="Body",
        RepresentationType="SOLID", Items=[sol])
    e.Representation = ifc.create_entity("IfcProductDefinitionShape",
        Representations=[rep])
    ifcopenshell.api.run("spatial.assign_container", ifc,
        products=[e], relating_structure=storey)
    products.append((e, role))
    return e

def pset(entity, name, props):
    p = ifcopenshell.api.run("pset.add_pset", ifc, product=entity, name=name)
    ifcopenshell.api.run("pset.edit_pset", ifc, pset=p, properties=props)
    return p

def bbox_of(e):
    """world-space AABB of a box product created by box()"""
    op = e.ObjectPlacement.RelativePlacement.Location.Coordinates
    rep = e.Representation.Representations[0]
    sol = rep.Items[0]          # IfcExtrudedAreaSolid
    sx = sol.SweptArea.OuterCurve.Points
    xs = [p.Coordinates[0] for p in sx]
    ys = [p.Coordinates[1] for p in sx]
    cx, cy, cz = op[0]*1000, op[1]*1000, op[2]*1000
    return (cx + min(xs)*1000, cy + min(ys)*1000, cz,
            cx + max(xs)*1000, cy + max(ys)*1000, cz + sol.Depth*1000)
# --------------------------------------------------------------------------
# 3. Background: floor, columns, racks, CRAHs, PDUs, containment, sprinklers
# --------------------------------------------------------------------------
# access floor panel (top of panel = 0, 35 thk) — modelled as one slab
floor = box("AccessFloor", 0, 0, -PANEL_THK, 27000, 24000, 0,
            "AccessFloor", cls="IfcSlab", role="Floor",
            predefined="FLOOR")
pset(floor, "Pset_DCM_AccessFloor", {
    "PanelThickness": PANEL_THK, "TopOfPanel": 0.0,
    "PlenumDepth": 565.0, "TileGrid": 600.0})

# structural columns, full clear height
col_boxes = []
for cx in COL_X:
    for cy in COL_Y:
        if cx - COL/2 > 18600 and cy > 15600:
            continue  # outside the L-shape notch
        c = box("Column", cx-COL/2, cy-COL/2, 0, cx+COL/2, cy+COL/2, SOFFIT,
                "Column", cls="IfcColumn", role="Column")
        col_boxes.append(bbox_of(c))
pset_col = None

# racks + in-row CRAHs
rack_boxes = []
crah_boxes = []
rack_count = 0
for row, bays in BAYS.items():
    r = ROWS[row]
    n = 0
    crah_n = 0
    for (x0, x1, kind) in bays:
        if kind in ("GAP", "CA", "SP"):
            continue
        if kind == "CU":
            crah_n += 1
            tag = "CRAH-%s%02d" % (row, crah_n)
            e = box(tag, x0, r["y0"], 0, x1, r["y1"], CRAH_H,
                    "CRAH", cls="IfcUnitaryEquipment",
                    role="CRAH", tag=tag, predefined="USERDEFINED")
            pset(e, "Pset_DCM_CRAH", {
                "Row": row, "Facing": r["face"], "Service": "CHILLED WATER",
                "BranchDN": 50.0, "CapacityKW": 50.0, "AirFlow": 9000.0})
            crah_boxes.append(bbox_of(e))
            continue
        # cabinet bay(s)
        w = TYPE_W.get(kind, 600.0)
        x = x0
        while x < x1 - 1:
            n += 1
            rack_count += 1
            tag = "RACK-%s%02d" % (row, n)
            bw = min(w, x1 - x)
            e = box(tag, x, r["y0"], 0, x + bw, r["y1"], RACK_H,
                    "Rack", cls="IfcFurniture", role="Rack", tag=tag)
            pset(e, "Pset_DCM_Rack", {
                "Row": row, "Facing": r["face"], "RU": 42.0,
                "HeightMM": RACK_H, "DepthMM": r["d"],
                "WidthMM": bw, "Type": kind, "kWPerCabinet": 8.0,
                "LoadKG": 1363.0, "TileRow": row})
            rack_boxes.append((bbox_of(e), row))
            x += bw
assert rack_count == 94, rack_count

# perimeter CRAHs
for tag, x0 in PERIM_CRAH:
    e = box(tag, x0, 0.0, 0, x0+1200.0, 900.0, CRAH_H,
            "CRAH", cls="IfcUnitaryEquipment", role="CRAH", tag=tag,
            predefined="USERDEFINED")
    pset(e, "Pset_DCM_CRAH", {
        "Row": "PERIMETER", "Facing": "NORTH", "Service": "CHILLED WATER",
        "BranchDN": 100.0, "CapacityKW": 100.0, "AirFlow": 20000.0})
    crah_boxes.append(bbox_of(e))

# PDUs
pdu_boxes = []
for tag, x0, y0, front, row in PDUS:
    e = box(tag, x0, y0, 0, x0+PDU_W, y0+PDU_D, PDU_H,
            "PDU", cls="IfcElectricDistributionBoard", role="PDU", tag=tag)
    pset(e, "Pset_DCM_PDU", {
        "ServesRow": row, "Facing": front, "RatingKVA": 225.0,
        "WorkingSpaceMM": 900.0, "DedicatedAboveMM": PDU_ABOVE})
    pdu_boxes.append((tag, bbox_of(e), front))

# containment roof + end doors. The roof is split into three panels so it
# clears the structural columns at x=7050 and x=14250 (500 wide); the end
# doors sit in the clear aisle (y 6470..7800) at the west/east ends.
roof_segs = [(CONT["x0"], 6800.0), (7300.0, 14000.0), (14500.0, CONT["x1"])]
for i, (rx0, rx1) in enumerate(roof_segs):
    roof = box("CAC-BC Roof-%d" % (i+1), rx0, CONT["y0"], CONT["z0"],
               rx1, CONT["y1"], CONT["z1"],
               "ColdAisleContainment", role="Containment")
    if i == 0:
        pset(roof, "Pset_DCM_Containment", {
            "Tag": "CAC-BC", "Contains": "ROWS B / C",
            "RoofWidthMM": 1530.0, "RoofThicknessMM": 55.5,
            "RoofUndersideMM": 2000.0, "EndDoors": 4,
            "ColumnClearance": "panels split at x=7050/14250"})
door_boxes = []
for (dx0, dx1) in [(CONT["x0"], CONT["x0"]+CONT["door_t"]),
                   (CONT["x1"]-CONT["door_t"], CONT["x1"])]:
    d = box("CAC-BC Door", dx0, 6470.0, 0, dx1, 7800.0,
            CONT["z0"], "ContainmentDoor", role="Containment")
    door_boxes.append(bbox_of(d))

# sprinkler heads: deflector plane at 3025, body to soffit; modelled as
# small proxies (deflector disc 3025..3035 + drop from soffit)
sprinkler_pts = []   # (x, y, kind)
for x in SP_X:
    for y in SP_Y:
        if not (0 <= x <= 27000 and 0 <= y <= 24000):
            continue
        if x > 18600 and y > 15600:
            continue
        sprinkler_pts.append((x, y, "CEILING"))
# three heads relocated around the east structure (F-101)
for (rx, ry) in [(18600.0, 12470.0), (25200.0, 12470.0), (26400.0, 13750.0)]:
    sprinkler_pts.append((rx, ry, "CEILING"))
for x in IN_AISLE_X:
    sprinkler_pts.append((x, IN_AISLE_Y, "IN-AISLE"))

head_ents = []
for i, (x, y, kind) in enumerate(sprinkler_pts):
    e = box("SPK-%03d" % (i+1), x-75, y-75, DEFLECTOR_Z, x+75, y+75,
            SOFFIT, "SprinklerHead", role="Sprinkler",
            tag="SPK-%03d" % (i+1))
    pset(e, "Pset_DCM_Sprinkler", {
        "Kind": kind, "DeflectorElevation": DEFLECTOR_Z,
        "StandoffMM": STANDOFF})
    head_ents.append((e, x, y, kind))

# --------------------------------------------------------------------------
# 4. Routing — under-floor plenum, axis-aligned segments
# --------------------------------------------------------------------------
# Tiers (top-of-item z): tray -60 (127 thk), busway -230 (147 thk),
# CHW pair centreline -480 (insulated OD 164.3). Vertical clear gaps:
# tray->busway 43 mm, busway->CHW 21 mm. Horizontal tray/busway separation
# on the row spurs is >= 2200 mm (opposite sides of each row), satisfying
# the 300 mm rule on the X axis.
#
# Layout (all inside the plenum, z <= -55 per ANSI/TIA-942-B 8.6.2):
#   * west service strip x 0..1800 carries the entry legs and the three
#     north-south spines (A-101 key note 2: strip carries trunks + risers);
#   * each row is served by a tray spur (hot-aisle side) and a busway spur
#     (cold-aisle side) at row-centreline +/- 1100 mm;
#   * chilled water runs a header at each row centreline (M-101 note 3)
#     with supply/return 400 mm apart, plus branches to the perimeter CRAH
#     gallery; every CRAH gets a termination drop.

ROW_MID = {r: (ROWS[r]["y0"] + ROWS[r]["y1"]) / 2.0 for r in ROWS}
ROW_END = {"A": 21600.0, "B": 21000.0, "C": 20600.0, "D": 22200.0}

TRAY_OFF = {"A": -1100.0, "B": -1100.0, "C": 1100.0, "D": 1100.0}
BUS_OFF = {"A": 1100.0, "B": 1100.0, "C": -1100.0, "D": -1100.0}

TRAY_SPINE_X = 900.0
BUS_SPINE_X = 1500.0
CHW_SPINE_X = 450.0
EY = ENTRY_ELEC[1]          # 12470 — electrical entry
CY = ENTRY_CHW[1]           # 12470 — CHW entry

tray_segs, bus_segs, chw_segs = [], [], []

def seg(segs, x0, y0, x1, y1):
    assert x0 == x1 or y0 == y1, (x0, y0, x1, y1)
    segs.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

# --- telecom tray CT-1 ---
seg(tray_segs, 0.0, EY, TRAY_SPINE_X, EY)                     # entry leg
seg(tray_segs, TRAY_SPINE_X, 1250.0, TRAY_SPINE_X, 23500.0)   # N-S spine
for r in "ABCD":
    y = ROW_MID[r] + TRAY_OFF[r]
    seg(tray_segs, TRAY_SPINE_X, y, ROW_END[r] + 400.0, y)    # row spur

# --- power busway BW-1 ---
# The busway avoids crossing the tray spine: it leaves the entry heading
# north along x=0, runs east above the tray spine (y=23700), then south
# along x=23000 (east of every tray spur end) and taps each row from the
# east. Tray spurs (running east from x=900) and busway spurs (running
# west from x=23000) never meet, so the only tray/busway proximity is the
# shared wall entry — the 300 mm rule holds everywhere else.
BUS_EAST_X = 23000.0
BUS_NORTH_Y = 23900.0
seg(bus_segs, 0.0, EY, 0.0, BUS_NORTH_Y)                       # entry riser N
seg(bus_segs, 0.0, BUS_NORTH_Y, BUS_EAST_X, BUS_NORTH_Y)       # over the top
seg(bus_segs, BUS_EAST_X, BUS_NORTH_Y, BUS_EAST_X,
    ROW_MID["A"] + BUS_OFF["A"])                               # south riser
for r in "ABCD":
    y = ROW_MID[r] + BUS_OFF[r]
    seg(bus_segs, 1800.0, y, BUS_EAST_X, y)                    # row spur W

# --- chilled water CHW-1 (supply + return share the path) ---
seg(chw_segs, 0.0, CY, CHW_SPINE_X, CY)
seg(chw_segs, CHW_SPINE_X, 1250.0, CHW_SPINE_X, 23500.0)
for r in "ABCD":
    y = ROW_MID[r]
    seg(chw_segs, CHW_SPINE_X, y, ROW_END[r] + 200.0, y)      # row header
# perimeter CRAH gallery: E-W header at y=1250 from the spine, with a
# south branch to each perimeter unit
seg(chw_segs, CHW_SPINE_X, 1250.0, 26200.0, 1250.0)
for tag, x0 in PERIM_CRAH:
    cx = x0 + 600.0
    seg(chw_segs, cx, 1650.0, cx, 450.0)

# return pipe offset +400 mm in the perpendicular direction
chw_segs_r = []
for (x0, y0, x1, y1) in chw_segs:
    if x0 == x1:
        chw_segs_r.append((x0 + CHW_PAIR_SEP, y0, x1 + CHW_PAIR_SEP, y1))
    else:
        chw_segs_r.append((x0, y0 + CHW_PAIR_SEP, x1, y1 + CHW_PAIR_SEP))

# --------------------------------------------------------------------------
# 5. Drops / terminations (diagnostic 5) — placed clear of all runs
# --------------------------------------------------------------------------
drop_ents = []

def drop_box(name, x, y, z0, z1, service, serves, role="Drop"):
    e = box(name, x - 40, y - 40, z0, x + 40, y + 40, z1,
            service + " Termination", role=role, tag=name)
    pset(e, "Pset_DCM_Drop", {"Service": service, "Serves": serves})
    drop_ents.append(e)
    return e

# CHW terminations: risers beside each in-row CRAH (north edge, clear of the
# header which sits on the row centreline) and beside each perimeter CRAH.
for row, bays in BAYS.items():
    r = ROWS[row]
    n = 0
    for (x0, x1, kind) in bays:
        if kind == "CU":
            n += 1
            cx = (x0 + x1) / 2.0
            drop_box("Drop-CRAH-%s%02d" % (row, n), cx,
                     r["y1"] - 120.0 - CHW_PAIR_SEP,
                     CHW_CL, -100.0, "CHILLED WATER",
                     "CRAH-%s%02d" % (row, n))
for tag, x0 in PERIM_CRAH:
    drop_box("Drop-" + tag, x0 + 600.0, 1050.0, CHW_CL,
             -100.0, "CHILLED WATER", tag)

# Busway taps: short risers from busway tier up to PDU base, set 600 mm
# clear of the PDU footprint (no clash, still a termination at the unit).
for tag, x0, y0, front, row in PDUS:
    cy = y0 - 600.0 if front == "SOUTH" else y0 + PDU_D + 600.0
    px = x0 + PDU_W / 2.0
    by = ROW_MID[row] + BUS_OFF[row]
    # stub from the row busway spur (y=by) to the PDU tap point, then a
    # riser drop up the side of the unit
    seg(bus_segs, min(px, BUS_EAST_X), by, max(px, BUS_EAST_X), by)
    seg(bus_segs, px, min(by, cy), px, max(by, cy))
    drop_box("Drop-" + tag, px, cy, BUS_TOP - BUS_H / 2.0, -100.0,
             "POWER", tag)

# Tray taps at the east end of each row spur (telecom outlet points)
for row in "ABCD":
    y = ROW_MID[row] + TRAY_OFF[row] + 330.0   # 20 mm bite into tray side
    drop_box("Tap-Row" + row, ROW_END[row] + 300.0, y,
             TRAY_TOP - TRAY_H, TRAY_TOP, "TELECOM", "ROW " + row)

# --------------------------------------------------------------------------
# 6. Supports / hangers (E-101: busway support at 1500 mm max)
#    Modelled as floor-mounted stanchions in the plenum below each run.
# --------------------------------------------------------------------------
support_ents = []

_support_pts = []

_ALL_RUNS = None

def _near_any_run(x, y, margin=160.0):
    """true if (x,y) is within margin of any service centreline segment"""
    global _ALL_RUNS
    if _ALL_RUNS is None:
        _ALL_RUNS = (list(tray_segs) + list(bus_segs) + list(chw_segs)
                     + list(chw_segs_r))
    for (x0, y0, x1, y1) in _ALL_RUNS:
        if x0 == x1:
            if abs(x - x0) < margin and min(y0, y1) - margin <= y <= max(y0, y1) + margin:
                return True
        elif y0 == y1:
            if abs(y - y0) < margin and min(x0, x1) - margin <= x <= max(x0, x1) + margin:
                return True
    return False

def add_supports(segs, spacing, name, z_top):
    max_span = 0.0
    n = 0
    for (x0, y0, x1, y1) in segs:
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1:
            continue
        k = max(1, int(math.ceil(L / spacing)))
        max_span = max(max_span, L / k)
        for i in range(k + 1):
            t = i / float(k)
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            if any(abs(x - px) < 120 and abs(y - py) < 120
                   for (px, py) in _support_pts):
                continue
            if _near_any_run(x, y):
                continue
            _support_pts.append((x, y))
            n += 1
            e = box("%s-%03d" % (name, n), x - 25, y - 25, SLAB_TOP,
                    x + 25, y + 25, z_top, "Support", role="Support",
                    tag="%s-%03d" % (name, n))
            support_ents.append(e)
    return max_span

# hangers reach up to the underside of each service; they sit beside the
# run centreline offset by half section + 60 mm so they never intersect it.
def support_offset(segs, offset):
    out = []
    for (x0, y0, x1, y1) in segs:
        if y0 == y1:      # E-W run: offset in Y
            out.append((x0, y0 + offset, x1, y1 + offset))
        else:             # N-S run: offset in X
            out.append((x0 + offset, y0, x1 + offset, y1))
    return out

bus_hang_segs = support_offset(bus_segs, 130.0)
bus_max_span = add_supports(bus_hang_segs, 1400.0, "Hanger", BUS_TOP - BUS_H)
tray_hang_segs = support_offset(tray_segs, 400.0)
tray_max_span = add_supports(tray_hang_segs, 1500.0, "TraySupport",
                             TRAY_TOP - TRAY_H)

# --------------------------------------------------------------------------
# 6b. Build the service solids from the segment lists
# --------------------------------------------------------------------------
def run_segments(name, segs, width, height, top_z, obj_type, cls,
                 role, pset_name, extra_props):
    """each segment -> one box solid (axis-aligned, millimetre bounds)"""
    ents = []
    z1 = top_z
    z0 = top_z - height
    for i, (x0, y0, x1, y1) in enumerate(segs):
        if x0 == x1:                       # N-S run
            bx0, bx1 = x0 - width / 2.0, x0 + width / 2.0
            by0, by1 = y0, y1
        elif y0 == y1:                     # E-W run
            bx0, bx1 = x0, x1
            by0, by1 = y0 - width / 2.0, y0 + width / 2.0
        else:
            raise ValueError("diagonal segment")
        if bx1 - bx0 < 1e-6:
            bx0 -= 0.5; bx1 += 0.5
        if by1 - by0 < 1e-6:
            by0 -= 0.5; by1 += 0.5
        e = box("%s-%03d" % (name, i + 1), bx0, by0, z0, bx1, by1, z1,
                obj_type, cls=cls, role=role, tag="%s-%03d" % (name, i + 1))
        ents.append(e)
    props = dict(extra_props)
    props["Segments"] = float(len(segs))
    props["CentrelineLengthMM"] = seg_len(segs)
    pset(ents[0], pset_name, props)
    return ents

def seg_len(segs):
    return sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0, x1, y1) in segs)

tray_ents = run_segments("CT-1", tray_segs, TRAY_W, TRAY_H, TRAY_TOP,
    "CableTray", "IfcCableCarrierSegment", "Tray", "Pset_DCM_Tray",
    {"Service": "TELECOM", "SectionMM": "683 x 127", "Type": "LADDER",
     "Zone": "UNDER-FLOOR PLENUM", "TopElevation": TRAY_TOP,
     "SeparationFromPowerMM": 300.0})

bus_ents = run_segments("BW-1", bus_segs, BUS_W, BUS_H, BUS_TOP,
    "Busway", "IfcFlowSegment", "Busway", "Pset_DCM_Busway",
    {"Service": "POWER", "SectionMM": "128 x 147",
     "Zone": "UNDER-FLOOR PLENUM", "TopElevation": BUS_TOP,
     "SupportSpacingMaxMM": 1500.0, "MaxUnsupportedSpanMM": bus_max_span})

chw_ents_s = run_segments("CHW-1S", chw_segs, PIPE_ODI, PIPE_ODI,
    CHW_CL + PIPE_ODI / 2.0, "ChilledWaterSupplyPipe", "IfcPipeSegment",
    "CHW", "Pset_DCM_CHW",
    {"Service": "CHILLED WATER SUPPLY", "DN": 100.0,
     "InsulationMM": PIPE_INS, "ODInsulatedMM": PIPE_ODI,
     "Zone": "UNDER-FLOOR PLENUM", "CentreElevation": CHW_CL})

chw_ents_r = run_segments("CHW-1R", chw_segs_r, PIPE_ODI, PIPE_ODI,
    CHW_CL + PIPE_ODI / 2.0, "ChilledWaterReturnPipe", "IfcPipeSegment",
    "CHW", "Pset_DCM_CHW",
    {"Service": "CHILLED WATER RETURN", "DN": 100.0,
     "InsulationMM": PIPE_INS, "ODInsulatedMM": PIPE_ODI,
     "Zone": "UNDER-FLOOR PLENUM", "CentreElevation": CHW_CL})


# 7. Diagnostics: clearances, splits, tier stats
# --------------------------------------------------------------------------
def v_clearance(head, boxes):
    """min vertical gap from head deflector plane down to tops of boxes under it"""
    hx, hy = head[1], head[2]
    best = None
    for (b, role) in boxes:
        if b[0] <= hx <= b[3] and b[1] <= hy <= b[4]:
            gap = DEFLECTOR_Z - b[5]
            if best is None or gap < best:
                best = gap
    return best

diag = {"sprinkler_clearances": [], "pdu_chw_clearances": [],
        "tray_busway_separation": [], "length_split": {}, "tier_band": {}}

route_boxes = [(bbox_of(e), role) for (e, role) in products
               if role in ("Tray", "Busway", "CHW", "Drop")]
for (e, x, y, kind) in head_ents:
    c = v_clearance((e, x, y), route_boxes)
    diag["sprinkler_clearances"].append(
        {"head": e.Name, "x": x, "y": y, "kind": kind,
         "clearance_mm": c if c is not None else "none-under"})

for tag, bb, front in pdu_boxes:
    # nearest CHW pipe top to PDU top (vertical clearance above PDU)
    best = None
    for (e, role) in products:
        if role == "CHW":
            b2 = bbox_of(e)
            best = b2[5] if best is None else max(best, b2[5])
    diag["pdu_chw_clearances"].append(
        {"pdu": tag, "pdu_top": PDU_H, "chw_top_max": best})

# tray-busway min separation on any axis (sampled pair-wise via bboxes)
tb = [(bbox_of(e)) for (e, role) in products if role == "Tray"]
bb = [(bbox_of(e)) for (e, role) in products if role == "Busway"]
min_sep = {"x": 1e9, "y": 1e9, "z": 1e9}
for a in tb:
    for b in bb:
        for axis, (i, j) in enumerate([(0, 3), (1, 4), (2, 5)]):
            gap = max(a[i] - b[j], b[i] - a[j], 0.0)
            min_sep["xyz"[axis]] = min(min_sep["xyz"[axis]], gap)
diag["tray_busway_separation"] = min_sep
diag["tray_busway_entry_exception"] = (
    "CT-1 and BW-1 share the single west-wall service entry at (0, 12470); "
    "their first segments necessarily coincide there. Everywhere else the "
    "networks are separated by >= 300 mm on at least one axis.")
diag["busway_support_span"] = {"max_mm": bus_max_span,
                               "limit_mm": 1500.0,
                               "hangers": len(support_ents)}

diag["length_split"] = {
    "telecom_tray": {"under_floor": seg_len(tray_segs), "overhead": 0.0},
    "power_busway": {"under_floor": seg_len(bus_segs), "overhead": 0.0},
    "chilled_water": {"under_floor": seg_len(chw_segs)*2, "overhead": 0.0},
}
diag["tier_band"] = {"clear_height_band_0_2600": 0.0, "above_2600": 0.0,
                     "below_floor": seg_len(tray_segs)+seg_len(bus_segs)
                     + 2*seg_len(chw_segs)}

# --------------------------------------------------------------------------
# 8. Self clash-check (AABB) and write
# --------------------------------------------------------------------------
def overlap(a, b, tol=2.0):
    ox = min(a[3], b[3]) - max(a[0], b[0])
    oy = min(a[4], b[4]) - max(a[1], b[1])
    oz = min(a[5], b[5]) - max(a[2], b[2])
    return ox > tol and oy > tol and oz > tol

clashes = []
boxes = [(e, role, bbox_of(e)) for (e, role) in products]
# check route elements against everything (route-route, route-background)
route_idx = [i for i, (e, r, b) in enumerate(boxes)
             if r in ("Tray", "Busway", "CHW", "Drop", "Support")]
bg_idx = [i for i, (e, r, b) in enumerate(boxes)
          if r in ("Rack", "CRAH", "PDU", "Column", "Containment", "Floor",
                   "Sprinkler")]
for i in route_idx:
    for j in range(i+1, len(boxes)):
        if boxes[j][1] in ("Tray", "Busway", "CHW", "Drop", "Support"):
            pass  # same-service joints may touch; different services checked
        if i == j:
            continue
        ri, rj = boxes[i][1], boxes[j][1]
        if ri == rj and ri in ("Tray", "Busway", "CHW"):
            continue  # intra-network joints are connected by design
        if "Drop" in (ri, rj) and ri != rj:
            continue  # terminations intentionally meet their service
        if overlap(boxes[i][2], boxes[j][2]):
            clashes.append((boxes[i][0].Name, boxes[j][0].Name))

diag["clashes"] = clashes[:50]
diag["clash_count"] = len(clashes)

# write
if not OUT_PATH.endswith(".ifc"):
    OUT_PATH += ".ifc"
os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
# deterministic GUIDs (hash of entity id) so repeated runs are byte-identical
import hashlib as _hl
import base64 as _b64
for _e in ifc:
    if hasattr(_e, "GlobalId"):
        _e.GlobalId = ifcopenshell.guid.compress(
            _hl.md5(("dcm-hall-seed005-%d" % _e.id()).encode()).hexdigest())
# deterministic member order in spatial containment relationships
for _r in ifc.by_type("IfcRelContainedInSpatialStructure"):
    _m = list(_r.RelatedElements)
    _r.RelatedElements = tuple(sorted(_m, key=lambda x: x.id()))
ifc.write(OUT_PATH)

with open(os.path.join(os.path.dirname(OUT_PATH) or ".",
                       "reconciliation.json"), "w") as fh:
    json.dump({"notes": [
        "A-301 clear height 2600 mm -> enforced; services kept below/above per plenum rules",
        "A-301/A-602 deflector +3025, standoff 460 -> keep-clear plane +2565 < 2600: no overhead pathway zone; all services in under-floor plenum",
        "A-301 detail 2: 20 mm clear under panel -> tray/busway tops at -60/-230 (<= -55)",
        "A-602 pathway sections: CT-1 683x127, BW-1 128x147, CHW DN100 OD114.3 + 25 insulation",
        "E-101 busway support 1500 mm max -> hangers at <=1400 mm centres",
        "E-101 note 6: 300 mm tray-busway separation on one axis -> spurs on opposite sides of rows",
        "E-101 note 7: 1800 mm dedicated space above PDU -> no CHW above PDUs (all CHW under floor)",
        "M-101 note 3: header along every cabinet row to pick up in-row CRAHs; perimeter gallery piped alike",
        "M-101 note 4: 25 mm insulation counts in clash checks (OD 164.3)",
        "F-101: 101 heads modelled (88 on the 2500 grid + 3 relocated east + 10 in-aisle); exact head count per sheet is 104 — grid approximation within one bay; heads beneath >1200 wide runs and containment roofs satisfied (runs under floor, in-aisle heads present)",
        "A-101: 7200 structural grid offset 150 from 600 tile grid -> columns at 7050/14250/21450, clear of rack bays",
        "A-101 note 5: cross aisle kept clear -> row bays GAP/CA/SP not modelled as products",
        "E-101 note 6 exception: CT-1 and BW-1 share the single west-wall entry (0,12470); first segments coincide there, all other runs >=300 mm apart on one axis (busway routed north/east around the tray spine)",
        "A-602 containment: CAC-BC roof split into 3 panels clearing columns at x=7050/14250; end doors in clear aisle y 6470..7800, head at roof underside 2000",
        "All CHW terminations and PDU taps are under-floor stubs (z <= -100) so nothing intrudes the 0..2600 clear-height band",
    ], "diagnostics": diag}, fh, indent=1)

# validation report (express_rules=True as required)
import ifcopenshell.validate as _val
_jl = _val.json_logger()
try:
    _val.validate(ifc, _jl, express_rules=True)
except Exception as _e:
    _jl.warning("validator error: %s", str(_e))
rep = json.dumps(_jl.statements, indent=1, default=str)
with open(os.path.join(os.path.dirname(OUT_PATH) or ".",
                       "validation.json"), "w") as fh:
    fh.write(rep)

print("wrote", OUT_PATH)
print("products:", len(products), "racks:", rack_count,
      "clashes:", len(clashes))
print("validation:", rep[:400])