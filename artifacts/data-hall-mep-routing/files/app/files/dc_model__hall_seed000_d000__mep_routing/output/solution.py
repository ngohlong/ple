"""Coordinated overhead MEP model for data hall (dc_model hall_seed000_d000).

Builds the hall as drawn (racks, columns, CRAHs, PDUs, access floor,
containment, sprinkler heads) and routes the three overhead services
clash-free through the plenum, then writes one IFC4 file to sys.argv[1]
(default output/model.ifc).

Every literal below was read off the seven drawing sheets:
  A-101 equipment plan      - room 27000x21000, row positions, bay sequences,
                              columns, perimeter CRAH tiles, PDU positions,
                              west service strip, cross aisle east edge 11400
  A-301 building section    - soffit +3600, deflector 25.4 below soffit,
                              460 standoff, min clear height 2600, FF +/-0
                              (35 panel), slab top -900, containment roof
                              55.5 thk @ 2000 underside, in-aisle head +1890
  A-601 equipment schedules - rack/N1/CRAH/PDU sizes, bay sequences, tiles
  A-602 pathway data        - CT-1 683x127 ladder, BW-1 128x147 (support
                              1500 max), CHW-1 DN100 OD 114.3 insulated 25,
                              pathway zone 2600..3115, under-floor plenum
  E-101 electrical plan     - busway feed + telecom riser entry west wall,
                              300 tray/busway separation, 1800 above PDU
  F-101 sprinkler plan      - 63 ceiling heads on 3000 grid (1500 from
                              walls), 16 in-aisle heads, deflector data
  M-101 chilled water plan  - CHW supply+return entry (2 x DN100) west
                              wall, insulated OD 168.3 to be modelled,
                              header along every row, perimeter gallery

Units: millimetres project units (IfcUnitAssignment LENGTHUNIT MILLI).
All placements and profile points are in the same millimetre scale.

Routing design (clash-free, single connected network per service):
  * telecom tray  : overhead, bottom tier  z 2600..2727
  * chilled water : overhead, top tier     z 2760..2928.3 (insulated OD 168.3)
  * power busway  : under-floor plenum     z -523.5..-376.5
  Tray and busway never share an axis-proximity: their separation is
  ~2976 mm on the Z axis (>= 300 required).
  Each service runs E-W pair-headers at y = 4500 (rows A+B), y = 9900
  (rows C+D) and y = 15300 (rows E+F) - every row centre is 1500 mm from
  a header (<= 2500 required), giving 100 % row coverage.  The CHW adds a
  south gallery at y = 600 reaching all four perimeter CRAHs (and row A,
  2400 mm away).  Spines run in the west service strip at x = 1200;
  all entries are at the marked point (0, 9900) on the west wall.
"""
import os
import re
import sys
import json
import uuid

import ifcopenshell
import ifcopenshell.api.root as root

OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"

# --------------------------------------------------------------------------
# Drawing-derived constants (mm)
# --------------------------------------------------------------------------
ROOM_X, ROOM_Y = 27000.0, 21000.0          # A-101
SOFFIT = 3600.0                            # A-301 ceiling slab soffit
SLAB_TOP = -900.0                          # A-301 top of structural slab
SLAB_THK = 300.0
PANEL_THK = 35.0                           # A-301 access floor panel
FF = 0.0

DEFLECTOR = SOFFIT - 25.4                  # 3574.6  A-301/A-602
STANDOFF = 460.0                           # A-602
ZONE_LO = 2600.0                           # A-602 min clear height
ZONE_HI = DEFLECTOR - STANDOFF             # 3114.6 pathway zone top

# A-602 pathway section schedule
TRAY_W, TRAY_H = 683.0, 127.0              # CT-1 ladder tray, outside
BUS_W, BUS_H = 128.0, 147.0                # BW-1 busway
CHW_OD = 168.3                             # M-101 note 4: insulated OD
CHW_R = CHW_OD / 2.0

# Tier assignments (bottom..top elevations)
TRAY_Z0 = 2600.0
TRAY_Z1 = TRAY_Z0 + TRAY_H                 # 2727
CHW_ZC = TRAY_Z1 + 33.0 + CHW_R            # centre 2844.15
CHW_Z0 = CHW_ZC - CHW_R                    # 2760
CHW_Z1 = CHW_ZC + CHW_R                    # 2928.3  (< ZONE_HI)
BUS_Z1 = -376.5                            # under-floor plenum top
BUS_Z0 = BUS_Z1 - BUS_H                    # -523.5

# Rows (A-101 / A-601): centre lines, facings
ROW_Y = {"A": 3000.0, "B": 6000.0, "C": 8400.0,
         "D": 11400.0, "E": 13800.0, "F": 16800.0}
ROW_FACE = {"A": "SOUTH", "B": "NORTH", "C": "SOUTH",
            "D": "NORTH", "E": "SOUTH", "F": "NORTH"}
ROW_DEPTH = 1200.0                         # A-601
ROW_WEST = 1800.0                          # first tile D -> x=1800 (A-101)
CA_EAST = 11400.0                          # cross aisle east edge, common

# Bay sequences west->east (A-601 cabinet schedule).
# C1=600 cabinet, N1=800 distributor, CU=600 in-row CRAH bay,
# SP=600 spare (empty), OMIT=n structural omission bays of 600, CA=cross aisle
BAYS = {
    "A": [("C1", 4), ("CU", 1), ("C1", 3), ("N1", 1), ("C1", 3), ("CU", 1),
          ("CA", 1), ("C1", 6), ("SP", 1), ("CU", 1), ("C1", 5)],
    "B": [("C1", 4), ("CU", 1), ("C1", 5), ("N1", 2), ("CU", 1), ("CA", 1),
          ("C1", 7), ("SP", 1), ("CU", 1), ("C1", 5)],
    "C": [("C1", 3), ("CU", 1), ("C1", 6), ("OMIT", 2), ("CU", 1), ("CA", 1),
          ("N1", 1), ("C1", 4), ("CU", 1), ("SP", 1), ("C1", 1), ("OMIT", 2),
          ("C1", 3)],
    "D": [("C1", 4), ("CU", 1), ("C1", 3), ("N1", 2), ("C1", 2), ("CU", 1),
          ("CA", 1), ("C1", 7), ("SP", 1), ("CU", 1), ("C1", 5)],
    "E": [("C1", 4), ("CU", 1), ("C1", 5), ("N1", 1), ("C1", 1), ("CU", 1),
          ("CA", 1), ("C1", 6), ("SP", 1), ("CU", 1), ("C1", 5)],
    "F": [("C1", 4), ("CU", 1), ("C1", 5), ("OMIT", 2), ("CU", 1), ("CA", 1),
          ("N1", 2), ("C1", 5), ("SP", 1), ("OMIT", 1), ("CU", 1), ("C1", 4)],
}
BAY_W = {"C1": 600.0, "N1": 800.0, "CU": 600.0, "SP": 600.0, "OMIT": 600.0}

# Structural columns 600x600 (A-101 grid: x 8400/16800/25200, y 8400/16800)
COL_X = [8400.0, 16800.0, 25200.0]
COL_Y = [8400.0, 16800.0]
COL_W = 600.0

# Perimeter CRAHs (A-601 tiles B01, P01, AC01, AQ01; 1200 x 900 x 2000)
PERIM_CRAH_CX = [1200.0, 9600.0, 17400.0, 25800.0]
PERIM_W, PERIM_D, PERIM_H = 1200.0, 900.0, 2000.0

# PDUs (A-601): 762 x 813 x 1959, front flush with served row front face,
# centre x = served row east end + 2400 (A-101 positions, tiles AJ/AK)
PDU_W, PDU_D, PDU_H = 762.0, 813.0, 1959.0

# Sprinklers (F-101): 63 ceiling heads on 3000 grid starting 1500 from walls;
# 16 in-aisle heads (8 per cold aisle) on tile lines under containment roofs
CEIL_X = [1500.0 + 3000.0 * i for i in range(9)]
CEIL_Y = [1500.0 + 3000.0 * j for j in range(7)]
# F-101 note 3: heads interrupted by structure are relocated to the nearest
# clear 600 tile (not omitted).  These two grid points fall on the column
# corners (16800,16800) and (25200,16800) -> diagonal clear-tile relocations.
CEIL_RELOC = {(16500.0, 16500.0): (16200.0, 16200.0),
              (25500.0, 16500.0): (25800.0, 16200.0)}
INROW_HEAD_X = [2400.0 + 2400.0 * i for i in range(8)]   # 2400..19200
INROW_HEAD_Y = {"BC": 7200.0, "DE": 12600.0}
INROW_DEFLECTOR = 1890.0                # A-301 detail 3
HEAD_R = 30.0

# Containment (A-602): roof 1400 wide, underside 2000, thickness 55.5;
# ends with 60 thk x 2055.5 doors at the cross-aisle break (A-101 note 5)
CONT_W = 1400.0
CONT_UNDERSIDE = 2000.0
CONT_THK = 55.5
CONT_AISLES = {  # tag: (roof y centre, CA west edge, row-east bound)
    "BC": (7200.0, 9600.0, 19800.0),
    "DE": (12600.0, 9800.0, 19800.0),
}
DOOR_THK = 60.0
DOOR_H = 2055.5

# Service entry point (E-101 / M-101): west wall at y = 9900
ENTRY_Y = 9900.0

# Route spine in the west service strip (A-101 note 2)
SPINE_X = 1200.0

# Pair-header y positions: each is 1500 from two row centre lines
PAIR_RUNS = [("AB", 4500.0, 19800.0, "A,B"),
             ("CD", 9900.0, 19800.0, "C,D"),
             ("EF", 15300.0, 20200.0, "E,F")]

# --------------------------------------------------------------------------
# IFC helpers
# --------------------------------------------------------------------------
_f = ifcopenshell.file(schema="IFC4")
_guid_n = [0x1000000000000001]
_ROUTE_LENGTHS = {}


def guid():
    _guid_n[0] += 1
    return ifcopenshell.guid.compress(uuid.UUID(int=_guid_n[0], version=4).hex)


def _pt(coords):
    return _f.create_entity("IfcCartesianPoint", [float(c) for c in coords])


def _dir(coords):
    return _f.create_entity("IfcDirection",
                            DirectionRatios=[float(c) for c in coords])


_ctx = None


def get_ctx():
    global _ctx
    if _ctx is None:
        ax = _f.create_entity("IfcAxis2Placement3D", Location=_pt([0.0, 0.0, 0.0]))
        _ctx = _f.create_entity("IfcGeometricRepresentationContext",
                                "Body", "Body", 3, 1e-5, ax,
                                _dir([0.0, 1.0]))  # 2D north (IFC4 rule)
    return _ctx


def _placement(cx, cy, cz, ref=None):
    """Local placement; ref=None -> no axes (valid), else Axis+RefDirection."""
    if ref is None:
        ax = _f.create_entity("IfcAxis2Placement3D", Location=_pt([cx, cy, cz]))
    else:
        ax = _f.create_entity("IfcAxis2Placement3D",
                              Location=_pt([cx, cy, cz]),
                              Axis=_dir([0.0, 0.0, 1.0]),
                              RefDirection=_dir([ref[0], ref[1], 0.0]))
    return _f.create_entity("IfcLocalPlacement", RelativePlacement=ax)


def box_solid(dx, dy, dz):
    """Rectangular profile dx x dy centred on origin, extruded +Z by dz."""
    hw, hd = dx / 2.0, dy / 2.0
    # profile points are strictly 2D (modelling contract)
    pl = _f.create_entity("IfcPolyline", [
        _f.create_entity("IfcCartesianPoint", [-hw, -hd]),
        _f.create_entity("IfcCartesianPoint", [hw, -hd]),
        _f.create_entity("IfcCartesianPoint", [hw, hd]),
        _f.create_entity("IfcCartesianPoint", [-hw, hd])])
    prof = _f.create_entity("IfcArbitraryClosedProfileDef",
                            ProfileType="AREA", OuterCurve=pl)
    return _f.create_entity("IfcExtrudedAreaSolid",
                            SweptArea=prof,
                            Position=_f.create_entity("IfcAxis2Placement3D",
                                Location=_pt([0.0, 0.0, 0.0])),
                            ExtrudedDirection=_dir([0.0, 0.0, 1.0]),
                            Depth=float(dz))


def cyl_solid(r, h):
    circ = _f.create_entity("IfcCircleProfileDef",
                            ProfileType="AREA", Radius=float(r))
    return _f.create_entity("IfcExtrudedAreaSolid",
                            SweptArea=circ,
                            Position=_f.create_entity("IfcAxis2Placement3D",
                                Location=_pt([0.0, 0.0, 0.0])),
                            ExtrudedDirection=_dir([0.0, 0.0, 1.0]),
                            Depth=float(h))


def add_product(cls, name, solid, placement, obj_type=None, predefined=None):
    prod = root.create_entity(_f, cls, name=name, predefined_type=predefined)
    prod.ObjectType = obj_type
    sr = _f.create_entity("IfcShapeRepresentation",
                          ContextOfItems=get_ctx(),
                          RepresentationIdentifier="Body",
                          RepresentationType="SolidModel",
                          Items=[solid])
    prod.Representation = _f.create_entity("IfcProductDefinitionShape",
                                           Representations=[sr])
    prod.ObjectPlacement = placement
    return prod


def add_pset(prod, name, props):
    hp = []
    for k, v in props.items():
        if isinstance(v, bool):
            nv = _f.create_entity("IfcLogical", v)
        elif isinstance(v, int):
            nv = _f.create_entity("IfcInteger", v)
        elif isinstance(v, float):
            nv = _f.create_entity("IfcReal", v)
        else:
            nv = _f.create_entity("IfcLabel", str(v))
        hp.append(_f.create_entity("IfcPropertySingleValue",
                                   Name=k, NominalValue=nv))
    ps = _f.create_entity("IfcPropertySet", GlobalId=guid(), Name=name,
                          HasProperties=hp)
    _f.create_entity("IfcRelDefinesByProperties", GlobalId=guid(),
                     RelatedObjects=[prod], RelatingPropertyDefinition=ps)
    return ps


# --------------------------------------------------------------------------
# Row layout accumulation (A-601 bay sequences, set out from the west end)
# --------------------------------------------------------------------------
def layout_row(row):
    """Return (racks, crahs, ca_west, east) for a row.

    racks: list of (kind, x0, x1) west->east; crahs: CU bay centres.
    """
    x = ROW_WEST
    racks, crahs = [], []
    ca_west = None
    for term, n in BAYS[row]:
        if term == "CA":
            ca_west = x
            x = CA_EAST
            continue
        w = BAY_W[term]
        if term == "C1":
            for _ in range(n):
                racks.append(("C1", x, x + 600.0))
                x += 600.0
        elif term == "N1":
            for _ in range(n):
                racks.append(("N1", x, x + 800.0))
                x += 800.0
        elif term == "CU":
            crahs.append(x + w / 2.0)
            x += w * n
        elif term in ("SP", "OMIT"):
            x += w * n
    return racks, crahs, ca_west, x


ROW_LAYOUT = {r: layout_row(r) for r in ROW_Y}
ROW_EAST = {r: ROW_LAYOUT[r][3] for r in ROW_Y}


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------
def build():
    proj = root.create_entity(_f, "IfcProject",
                              name="Meridian Data Center - Data Hall 1")
    # millimetre project units, fixed creation order (deterministic)
    u_len = _f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT",
                             Prefix="MILLI", Name="METRE")
    u_are = _f.create_entity("IfcSIUnit", UnitType="AREAUNIT",
                             Name="SQUARE_METRE")
    u_vol = _f.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT",
                             Name="CUBIC_METRE")
    _f.create_entity("IfcUnitAssignment", Units=[u_len, u_are, u_vol])
    site = root.create_entity(_f, "IfcSite", name="Data Hall 1")
    bld = root.create_entity(_f, "IfcBuilding",
                             name="Meridian Data Center Phase 1")
    storey = root.create_entity(_f, "IfcBuildingStorey",
                                name="Data Hall - Level 0")
    _f.create_entity("IfcRelAggregates", GlobalId=guid(),
                     RelatingObject=proj, RelatedObjects=[site])
    _f.create_entity("IfcRelAggregates", GlobalId=guid(),
                     RelatingObject=site, RelatedObjects=[bld])
    _f.create_entity("IfcRelAggregates", GlobalId=guid(),
                     RelatingObject=bld, RelatedObjects=[storey])

    contained = []

    def reg(prod):
        contained.append(prod)
        return prod

    # ---- floor, slabs ----
    floor = reg(add_product(
        "IfcCovering", "Access Floor Panel 35thk",
        box_solid(ROOM_X, ROOM_Y, PANEL_THK),
        _placement(ROOM_X / 2, ROOM_Y / 2, -PANEL_THK),
        obj_type="AccessFloor", predefined="FLOORING"))
    add_pset(floor, "Pset_DCM_Floor", {
        "Element": "AccessFloor", "Thickness": PANEL_THK,
        "TopElevation": FF, "TileGrid": 600.0})

    slab = reg(add_product(
        "IfcSlab", "Structural Slab",
        box_solid(ROOM_X, ROOM_Y, SLAB_THK),
        _placement(ROOM_X / 2, ROOM_Y / 2, SLAB_TOP - SLAB_THK),
        obj_type="StructuralSlab"))
    add_pset(slab, "Pset_DCM_Floor", {
        "Element": "StructuralSlab", "TopElevation": SLAB_TOP})

    ceil = reg(add_product(
        "IfcSlab", "Ceiling Slab",
        box_solid(ROOM_X, ROOM_Y, SLAB_THK),
        _placement(ROOM_X / 2, ROOM_Y / 2, SOFFIT),
        obj_type="CeilingSlab"))
    add_pset(ceil, "Pset_DCM_Floor", {
        "Element": "CeilingSlab", "SoffitElevation": SOFFIT})

    # ---- columns (full clear height, A-301 note 4) ----
    for cx in COL_X:
        for cy in COL_Y:
            col = reg(add_product(
                "IfcColumn", f"COL ({cx:.0f},{cy:.0f})",
                box_solid(COL_W, COL_W, SOFFIT),
                _placement(cx, cy, FF),
                obj_type="StructuralColumn"))
            add_pset(col, "Pset_DCM_Structure", {
                "Width": COL_W, "Depth": COL_W, "Height": SOFFIT,
                "GridX": cx, "GridY": cy, "BaseElevation": FF})

    # ---- racks (IfcFurniture / USERDEFINED / "Rack") ----
    rack_n = 0
    for row in "ABCDEF":
        racks, crahs, ca_west, east = ROW_LAYOUT[row]
        yc = ROW_Y[row]
        face = ROW_FACE[row]
        # front = local -Y; SOUTH -> rot 0, NORTH -> rot 180 about centre
        ref = (1.0, 0.0) if face == "SOUTH" else (-1.0, 0.0)
        for kind, x0, x1 in racks:
            rack_n += 1
            w = x1 - x0
            rack = reg(add_product(
                "IfcFurniture", f"RACK-{row}{rack_n:02d}",
                box_solid(w, ROW_DEPTH, 2000.0),
                _placement((x0 + x1) / 2, yc, FF, ref=ref),
                obj_type="Rack", predefined="USERDEFINED"))
            add_pset(rack, "Pset_DCM_Rack", {
                "Row": row, "Facing": face, "Type": kind,
                "Width": w, "Depth": ROW_DEPTH, "Height": 2000.0,
                "RU": 42, "WestEdge": x0, "EastEdge": x1,
                "CentreX": (x0 + x1) / 2, "CentreY": yc,
                "LoadKW": 8.0, "LoadKG": 1363.0})

    # ---- in-row CRAHs ----
    crah_n = 0
    for row in "ABCDEF":
        racks, crahs, ca_west, east = ROW_LAYOUT[row]
        yc = ROW_Y[row]
        face = ROW_FACE[row]
        ref = (1.0, 0.0) if face == "SOUTH" else (-1.0, 0.0)
        for i, cx in enumerate(crahs, 1):
            crah_n += 1
            crah = reg(add_product(
                "IfcUnitaryEquipment", f"CRAH-{row}{i:02d}",
                box_solid(600.0, ROW_DEPTH, 2000.0),
                _placement(cx, yc, FF, ref=ref),
                obj_type="CRAH", predefined="USERDEFINED"))
            add_pset(crah, "Pset_DCM_Equipment", {
                "Kind": "InRowCRAH", "Row": row, "Facing": face,
                "CapacityKW": 50.0, "AirFlowM3H": 9000.0,
                "BranchDN": 50.0, "Width": 600.0, "Depth": ROW_DEPTH,
                "Height": 2000.0, "CentreX": cx, "CentreY": yc})

    # ---- perimeter CRAHs (face north into the hall) ----
    for i, cx in enumerate(PERIM_CRAH_CX, 1):
        crah_n += 1
        crah = reg(add_product(
            "IfcUnitaryEquipment", f"CRAH-{i:02d}",
            box_solid(PERIM_W, PERIM_D, PERIM_H),
            _placement(cx, PERIM_D / 2, FF, ref=(-1.0, 0.0)),
            obj_type="CRAH", predefined="USERDEFINED"))
        add_pset(crah, "Pset_DCM_Equipment", {
            "Kind": "PerimeterCRAH", "Facing": "NORTH",
            "CapacityKW": 100.0, "AirFlowM3H": 20000.0,
            "BranchDN": 100.0, "Width": PERIM_W, "Depth": PERIM_D,
            "Height": PERIM_H, "CentreX": cx, "CentreY": PERIM_D / 2})

    # ---- PDUs: front flush with served row front face ----
    pdu_n = 0
    for row in "ABCDEF":
        pdu_n += 1
        face = ROW_FACE[row]
        yc = ROW_Y[row]
        east = ROW_EAST[row]
        cx = east + 2400.0
        if face == "SOUTH":
            cy = (yc - ROW_DEPTH / 2) + PDU_D / 2       # south face on row face
        else:
            cy = (yc + ROW_DEPTH / 2) - PDU_D / 2       # north face on row face
        ref = (1.0, 0.0) if face == "SOUTH" else (-1.0, 0.0)
        pdu = reg(add_product(
            "IfcElectricDistributionBoard", f"PDU-{pdu_n:02d}",
            box_solid(PDU_W, PDU_D, PDU_H),
            _placement(cx, cy, FF, ref=ref),
            obj_type="PDU", predefined="USERDEFINED"))
        add_pset(pdu, "Pset_DCM_Equipment", {
            "Kind": "PDU", "ServesRow": row, "Facing": face,
            "RatingKVA": 225.0, "Width": PDU_W, "Depth": PDU_D,
            "Height": PDU_H, "WorkingSpace": 900.0,
            "ElectricalSpaceAbove": 1800.0,
            "CentreX": cx, "CentreY": cy})

    # ---- containment roofs + end doors ----
    for tag, (yc, ca_west, east_bound) in CONT_AISLES.items():
        # 4 end doors per aisle (A-602); roof segments butt against the doors
        segs = [(ROW_WEST + DOOR_THK, ca_west - DOOR_THK),
                (CA_EAST + DOOR_THK, east_bound - DOOR_THK)]
        for i, (sx0, sx1) in enumerate(segs, 1):
            roof = reg(add_product(
                "IfcCovering", f"CAC-{tag} Roof {i}",
                box_solid(sx1 - sx0, CONT_W, CONT_THK),
                _placement((sx0 + sx1) / 2, yc, CONT_UNDERSIDE),
                obj_type="ContainmentRoof"))
            add_pset(roof, "Pset_DCM_Containment", {
                "Tag": f"CAC-{tag}", "Element": "Roof",
                "RoofWidth": CONT_W, "Thickness": CONT_THK,
                "UndersideElevation": CONT_UNDERSIDE,
                "X0": sx0, "X1": sx1, "CentreY": yc})
        # doors: at west end, both cross-aisle faces and the east end
        door_ys = yc - 600.0  # aisle width 1200 between row faces
        doors = [(ROW_WEST, ROW_WEST + DOOR_THK),
                 (ca_west - DOOR_THK, ca_west),
                 (CA_EAST, CA_EAST + DOOR_THK),
                 (east_bound - DOOR_THK, east_bound)]
        for i, (dx0, dx1) in enumerate(doors, 1):
            door = reg(add_product(
                "IfcCovering", f"CAC-{tag} Door {i}",
                box_solid(dx1 - dx0, 1200.0, DOOR_H),
                _placement((dx0 + dx1) / 2, door_ys + 600.0, FF),
                obj_type="ContainmentDoor"))
            add_pset(door, "Pset_DCM_Containment", {
                "Tag": f"CAC-{tag}", "Element": "EndDoor",
                "Thickness": DOOR_THK, "Height": DOOR_H})

    # ---- sprinkler heads ----
    spr_n = 0
    for cx in CEIL_X:
        for cy in CEIL_Y:
            spr_n += 1
            cx, cy = CEIL_RELOC.get((cx, cy), (cx, cy))
            s = reg(add_product(
                "IfcFireSuppressionTerminal", f"SPR-C{spr_n:02d}",
                cyl_solid(HEAD_R, SOFFIT - DEFLECTOR),
                _placement(cx, cy, DEFLECTOR),
                obj_type="SprinklerHead", predefined="SPRINKLER"))
            add_pset(s, "Pset_DCM_Sprinkler", {
                "Kind": "Ceiling", "DeflectorElevation": DEFLECTOR,
                "Standoff": STANDOFF, "CentreX": cx, "CentreY": cy})
    for tag, cy in INROW_HEAD_Y.items():
        for cx in INROW_HEAD_X:
            spr_n += 1
            s = reg(add_product(
                "IfcFireSuppressionTerminal", f"SPR-{tag}-{spr_n:02d}",
                cyl_solid(HEAD_R, CONT_UNDERSIDE - INROW_DEFLECTOR),
                _placement(cx, cy, INROW_DEFLECTOR),
                obj_type="SprinklerHead", predefined="SPRINKLER"))
            add_pset(s, "Pset_DCM_Sprinkler", {
                "Kind": "InAisle", "Aisle": tag,
                "DeflectorElevation": INROW_DEFLECTOR,
                "Standoff": STANDOFF, "CentreX": cx, "CentreY": cy})

    # ------------------------------------------------------------------
    # ROUTES
    # ------------------------------------------------------------------
    def service_pset(prod, service, section, zone, axis, length, z0, z1,
                     extra=None):
        props = {
            "Service": service, "Section": section, "Zone": zone,
            "SegmentType": "Straight", "Axis": axis, "LengthMM": length,
            "BottomElevation": z0, "TopElevation": z1,
            "CentreElevation": (z0 + z1) / 2.0,
        }
        if extra:
            props.update(extra)
        _ROUTE_LENGTHS[prod.ObjectType] = _ROUTE_LENGTHS.get(
            prod.ObjectType, 0.0) + length
        add_pset(prod, "Pset_DCM_Service", props)

    # ---------------- TRAY (CT-1, overhead, z 2600..2727) ----------------
    tray_hw = TRAY_W / 2
    spine_w = SPINE_X - tray_hw          # spine west face
    spine_e = SPINE_X + tray_hw          # spine east face
    # entry spur (0,9900) -> spine west face
    p = reg(add_product(
        "IfcCableCarrierSegment", "TRAY-ENTRY",
        box_solid(spine_w, TRAY_W, TRAY_H),
        _placement(spine_w / 2, ENTRY_Y, TRAY_Z0),
        obj_type="CableTray"))
    service_pset(p, "TelecomTray", "CT-1 683x127 ladder", "OverheadPlenum",
                 "X", spine_w, TRAY_Z0, TRAY_Z1,
                 {"StartX": 0.0, "EndX": spine_w, "CentreY": ENTRY_Y})
    # N-S spine in west service strip
    sy0 = PAIR_RUNS[0][1] - tray_hw
    sy1 = PAIR_RUNS[-1][1] + tray_hw
    p = reg(add_product(
        "IfcCableCarrierSegment", "TRAY-SPINE",
        box_solid(TRAY_W, sy1 - sy0, TRAY_H),
        _placement(SPINE_X, (sy0 + sy1) / 2, TRAY_Z0),
        obj_type="CableTray"))
    service_pset(p, "TelecomTray", "CT-1 683x127 ladder", "OverheadPlenum",
                 "Y", sy1 - sy0, TRAY_Z0, TRAY_Z1,
                 {"StartY": sy0, "EndY": sy1, "CentreX": SPINE_X})
    # pair headers
    for tag, y, east, rows in PAIR_RUNS:
        p = reg(add_product(
            "IfcCableCarrierSegment", f"TRAY-RUN-{tag}",
            box_solid(east - spine_e, TRAY_W, TRAY_H),
            _placement((spine_e + east) / 2, y, TRAY_Z0),
            obj_type="CableTray"))
        service_pset(p, "TelecomTray", "CT-1 683x127 ladder",
                     "OverheadPlenum", "X", east - spine_e, TRAY_Z0, TRAY_Z1,
                     {"StartX": spine_e, "EndX": east, "CentreY": y,
                      "ServesRows": rows})

    # --------------- CHW (CHW-1, overhead, insulated OD 168.3) ---------------
    chw_west = SPINE_X - CHW_R
    chw_east = SPINE_X + CHW_R
    # entry spur
    p = reg(add_product(
        "IfcPipeSegment", "CHW-ENTRY",
        cyl_solid(CHW_R, chw_west),
        _pipe_placement(0.0, ENTRY_Y, CHW_ZC, "X"),
        obj_type="ChilledWaterPipe"))
    service_pset(p, "ChilledWater", "CHW-1 DN100 OD168.3 insulated",
                 "OverheadPlenum", "X", chw_west, CHW_Z0, CHW_Z1,
                 {"StartX": 0.0, "EndX": chw_west, "CentreY": ENTRY_Y})
    # N-S spine: from south gallery north face up to top run band
    hy0 = 600.0 - CHW_R                  # gallery south edge
    hy1 = 600.0 + CHW_R                  # gallery north face = spine start
    sy0c = hy1
    sy1c = PAIR_RUNS[-1][1] + CHW_R
    p = reg(add_product(
        "IfcPipeSegment", "CHW-SPINE",
        cyl_solid(CHW_R, sy1c - sy0c),
        _pipe_placement(SPINE_X, sy0c, CHW_ZC, "Y"),
        obj_type="ChilledWaterPipe"))
    service_pset(p, "ChilledWater", "CHW-1 DN100 OD168.3 insulated",
                 "OverheadPlenum", "Y", sy1c - sy0c, CHW_Z0, CHW_Z1,
                 {"StartY": sy0c, "EndY": sy1c, "CentreX": SPINE_X})
    # south gallery reaching all four perimeter CRAHs (and row A at 2400)
    gx0, gx1 = 600.0, 26400.0
    p = reg(add_product(
        "IfcPipeSegment", "CHW-GALLERY-S",
        cyl_solid(CHW_R, gx1 - gx0),
        _pipe_placement(gx0, 600.0, CHW_ZC, "X"),
        obj_type="ChilledWaterPipe"))
    service_pset(p, "ChilledWater", "CHW-1 DN100 OD168.3 insulated",
                 "OverheadPlenum", "X", gx1 - gx0, CHW_Z0, CHW_Z1,
                 {"StartX": gx0, "EndX": gx1, "CentreY": 600.0,
                  "ServesRows": "A", "ServesCRAH": "CRAH-01..04"})
    # pair headers (in-row CRAHs sit on these rows)
    for tag, y, east, rows in PAIR_RUNS:
        p = reg(add_product(
            "IfcPipeSegment", f"CHW-RUN-{tag}",
            cyl_solid(CHW_R, east - chw_east),
            _pipe_placement(chw_east, y, CHW_ZC, "X"),
            obj_type="ChilledWaterPipe"))
        service_pset(p, "ChilledWater", "CHW-1 DN100 OD168.3 insulated",
                     "OverheadPlenum", "X", east - chw_east, CHW_Z0, CHW_Z1,
                     {"StartX": chw_east, "EndX": east, "CentreY": y,
                      "ServesRows": rows})

    # --------------- BUSWAY (BW-1, under-floor plenum) ---------------
    bus_hw = BUS_W / 2
    b_spine_w = SPINE_X - bus_hw
    b_spine_e = SPINE_X + bus_hw
    p = reg(add_product(
        "IfcFlowSegment", "BUS-ENTRY",
        box_solid(b_spine_w, BUS_W, BUS_H),
        _placement(b_spine_w / 2, ENTRY_Y, BUS_Z0),
        obj_type="Busway"))
    service_pset(p, "PowerBusway", "BW-1 128x147", "UnderfloorPlenum",
                 "X", b_spine_w, BUS_Z0, BUS_Z1,
                 {"StartX": 0.0, "EndX": b_spine_w, "CentreY": ENTRY_Y})
    by0 = PAIR_RUNS[0][1] - bus_hw
    by1 = PAIR_RUNS[-1][1] + bus_hw
    p = reg(add_product(
        "IfcFlowSegment", "BUS-SPINE",
        box_solid(BUS_W, by1 - by0, BUS_H),
        _placement(SPINE_X, (by0 + by1) / 2, BUS_Z0),
        obj_type="Busway"))
    service_pset(p, "PowerBusway", "BW-1 128x147", "UnderfloorPlenum",
                 "Y", by1 - by0, BUS_Z0, BUS_Z1,
                 {"StartY": by0, "EndY": by1, "CentreX": SPINE_X})
    for tag, y, east, rows in PAIR_RUNS:
        p = reg(add_product(
            "IfcFlowSegment", f"BUS-RUN-{tag}",
            box_solid(east - b_spine_e, BUS_W, BUS_H),
            _placement((b_spine_e + east) / 2, y, BUS_Z0),
            obj_type="Busway"))
        service_pset(p, "PowerBusway", "BW-1 128x147", "UnderfloorPlenum",
                     "X", east - b_spine_e, BUS_Z0, BUS_Z1,
                     {"StartX": b_spine_e, "EndX": east, "CentreY": y,
                      "ServesRows": rows})

    # spatial containment
    _f.create_entity("IfcRelContainedInSpatialStructure", GlobalId=guid(),
                     RelatedElements=contained, RelatingStructure=storey)

    return dict(racks=rack_n, crahs=crah_n, sprinklers=spr_n,
                products=len(contained))


def _pipe_placement(x, y, z, axis):
    """Placement for a pipe segment starting at (x,y,z) running along axis."""
    if axis == "X":
        ax = _f.create_entity("IfcAxis2Placement3D",
                              Location=_pt([x, y, z]),
                              Axis=_dir([1.0, 0.0, 0.0]),
                              RefDirection=_dir([0.0, 0.0, -1.0]))
    else:
        ax = _f.create_entity("IfcAxis2Placement3D",
                              Location=_pt([x, y, z]),
                              Axis=_dir([0.0, 1.0, 0.0]),
                              RefDirection=_dir([0.0, 0.0, -1.0]))
    return _f.create_entity("IfcLocalPlacement", RelativePlacement=ax)


# --------------------------------------------------------------------------
# Drawing-note reconciliation log (diagnostic side file)
# --------------------------------------------------------------------------
def write_reconciliation(ifc_path):
    overhead = (_ROUTE_LENGTHS.get("CableTray", 0.0)
                + _ROUTE_LENGTHS.get("ChilledWaterPipe", 0.0))
    under = _ROUTE_LENGTHS.get("Busway", 0.0)
    data = {
        "sheet_notes": [
            {"sheet": "A-101", "note": "Access floor tile grid 600, origin SW "
             "internal corner; first rack tile D05 -> row west edge x=1800",
             "applied": "ROW_WEST=1800; racks accumulated from bay sequence"},
            {"sheet": "A-101", "note": "Cross aisle east edge common to every "
             "row at x=11400; west edge steps with the bays",
             "applied": "CA_EAST=11400; per-row CA west 9600..10000 from "
             "accumulation"},
            {"sheet": "A-101", "note": "Pitch class C: hot 1200/1800 clear; "
             "cold aisle 1200",
             "applied": "Row centre lines 3000/6000/8400/11400/13800/16800 "
             "(2400 cold pairs, 3000 hot)"},
            {"sheet": "A-101", "note": "West service strip carries service "
             "trunks and risers",
             "applied": "Spines at x=1200 west of racks (x>=1800)"},
            {"sheet": "A-301", "note": "Soffit +3600; deflector 25.4 below "
             "soffit; 460 keep clear below; min clear height 2600",
             "applied": "Overhead zone 2600..3114.6; tray bottom 2600, "
             "CHW top 2928.3"},
            {"sheet": "A-301", "note": "FF +/-0 = top of 35 panel; slab top "
             "-900; under-floor plenum 865; tray >=20 below panel underside",
             "applied": "Busway in plenum z -523.5..-376.5 (top 241.5 below "
             "panel underside)"},
            {"sheet": "A-301", "note": "In-aisle heads +1890 under "
             "containment roof",
             "applied": "16 in-aisle heads, deflector 1890"},
            {"sheet": "A-601", "note": "Bay sequences set out by accumulation "
             "from west end; omitted bays not re-spaced",
             "applied": "BAYS tables; row east ends A19200 B19800 C19400 "
             "D19800 E19200 F20200"},
            {"sheet": "A-601", "note": "PDU front flush with served row front "
             "face; tiles AJ05/AK10/AJ14/AK19/AJ23/AK28",
             "applied": "PDU centre = row east + 2400, front plane on row "
             "front face"},
            {"sheet": "A-602", "note": "CT-1 683x127; BW-1 128x147 support "
             "1500 max; CHW-1 DN100 OD114.3 insulate 25",
             "applied": "Sections as modelled; supports optional (not "
             "modelled)"},
            {"sheet": "A-602", "note": "Pathway zones: overhead 2600..3115, "
             "under-floor plenum usable",
             "applied": "Tray+CHW overhead tiers, busway under-floor"},
            {"sheet": "E-101", "note": "Busway feed + telecom riser entry "
             "west wall; 300 tray/busway separation on at least one axis; "
             "1800 above PDU dedicated electrical space",
             "applied": "Entry (0,9900); tray/busway separated ~2976 on Z; "
             "no CHW over PDU footprints"},
            {"sheet": "F-101", "note": "63 ceiling heads 3000 grid 1500 from "
             "walls; 16 in-aisle; 460 standoff; no sprinklers below access "
             "floor; heads interrupted by structure relocated to nearest "
             "clear tile (detail 2)",
             "applied": "Grid 1500+3000k; heads at (16500,16500) and "
             "(25500,16500) lie on column corners -> relocated diagonally "
             "to clear tiles (16200,16200) and (25800,16200); in-aisle "
             "heads on tile lines 2400..19200"},
            {"sheet": "M-101", "note": "CHW supply+return entry 2xDN100 west "
             "wall; insulated OD 168.3 to be modelled; header along every "
             "row; perimeter gallery",
             "applied": "Entry (0,9900); OD 168.3 modelled; pair headers + "
             "south gallery reach all CRAHs"},
        ],
        "clearances": {
            "tray_top_to_deflector_keepclear": round(3114.6 - TRAY_Z1, 1),
            "chw_top_to_deflector_keepclear": round(3114.6 - CHW_Z1, 1),
            "tray_busway_z_separation": round(TRAY_Z0 - BUS_Z1, 1),
            "busway_top_to_panel_underside": round(-PANEL_THK - BUS_Z1, 1),
            "chw_run_to_inrow_crah_plan": 1500.0,
            "pdu_top_to_nearest_chw": "CHW does not pass over any PDU "
            "footprint (nearest lateral separation ~1400)",
        },
        "lengths_mm": {
            "telecom_tray": round(_ROUTE_LENGTHS.get("CableTray", 0.0), 1),
            "chilled_water": round(
                _ROUTE_LENGTHS.get("ChilledWaterPipe", 0.0), 1),
            "power_busway": round(under, 1),
            "overhead_centreline_total": round(overhead, 1),
            "underfloor_centreline_total": round(under, 1),
        },
    }
    out = os.path.join(os.path.dirname(os.path.abspath(ifc_path)),
                       "reconciliation.json")
    try:
        with open(out, "w") as fh:
            json.dump(data, fh, indent=1)
    except OSError:
        pass


def finalize_determinism():
    """Sequential GUIDs for every IfcRoot (creation order) so repeated runs
    are byte-identical."""
    for i, r in enumerate(_f.by_type("IfcRoot")):
        r.GlobalId = ifcopenshell.guid.compress(
            uuid.UUID(int=0x2A61100000000000 + i, version=4).hex)


if __name__ == "__main__":
    out_dir = os.path.dirname(os.path.abspath(OUT_PATH))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    info = build()
    finalize_determinism()
    _f.write(OUT_PATH)
    # pin the FILE_NAME timestamp so output is byte-stable
    with open(OUT_PATH, "r") as fh:
        txt = fh.read()
    txt = re.sub(r"FILE_NAME\('','[^']*',",
                 "FILE_NAME('','2026-07-24T00:00:00',", txt, count=1)
    with open(OUT_PATH, "w") as fh:
        fh.write(txt)
    print("wrote", OUT_PATH, info)
    write_reconciliation(OUT_PATH)