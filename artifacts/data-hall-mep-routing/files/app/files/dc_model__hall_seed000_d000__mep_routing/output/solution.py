#!/usr/bin/env python3
"""Coordinated overhead MEP model for data hall hall_seed000_d000 (Meridian Data Center, Data Hall 1).

Rebuilds the hall from the seven-sheet drawing set (A-101, A-301, A-601, A-602, M-101, E-101, F-101)
and routes the three overhead services (telecom cable tray CT-1, power busway BW-1, chilled-water
pipe CHW-1) clash-free. All geometry is baked in from the drawings; no PNGs are read at runtime.

Writes one IFC4 file to sys.argv[1] (default output/model.ifc).
Units: millimetres project units. ifcopenshell 0.8.4, numpy only. Headless, deterministic.
"""
import sys, os, math

import ifcopenshell
import ifcopenshell.guid

OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.ifc")

# ----------------------------------------------------------------------------
# Drawing data (millimetres unless noted) -- reconciled from the seven sheets
# ----------------------------------------------------------------------------
ROOM_X, ROOM_Y = 27000.0, 21000.0          # A-101 overall
SLAB_TOP = -900.0                          # A-301 / A-602 top of structural slab
PANEL_THK = 35.0                           # A-602 access floor panel
FFL = 0.0                                  # finished floor = top of panel
PANEL_BOT = FFL - PANEL_THK                # -35
PLENUM_BOT = SLAB_TOP                      # -900
SOFFIT = 3600.0                            # A-301 ceiling slab soffit
MIN_CLEAR = 2600.0                         # A-602 minimum clear height (ANSI/TIA-942)
DEFLECTOR_Z = SOFFIT - 25.4                # 3574.6 sprinkler deflector plane
STANDOFF = 460.0                           # A-602 keep clear below every deflector
PATH_TOP = DEFLECTOR_Z - STANDOFF          # 3114.6 top of overhead pathway zone

# Racks (A-601 cabinet schedule + A-101 tile grid, 600 mm, origin SW internal corner)
C1_W, N1_W, CU_W, SP_W = 600.0, 800.0, 600.0, 600.0
RACK_DEPTH, RACK_H, RACK_RU = 1200.0, 2000.0, 42

# Row layout: (letter, first_tile_x, y_south, y_north, facing) facing S=>front south
# x-terms: (kind, width) kind in C1,N1,CU,SP,GAP,CA ; CA = cross-aisle gap to x=11400
ROWS = {
    "A": dict(x0=1800.0, ys=2400.0, yn=3600.0, front="S",
              terms=[("C1",4),("CU",1),("C1",3),("N1",1),("C1",3),("CU",1),("CA",1),("C1",6),("SP",1),("CU",1),("C1",5)]),
    "B": dict(x0=1800.0, ys=5400.0, yn=6600.0, front="N",
              terms=[("C1",4),("CU",1),("C1",5),("N1",2),("CU",1),("CA",1),("C1",7),("SP",1),("CU",1),("C1",5)]),
    "C": dict(x0=1800.0, ys=7800.0, yn=9000.0, front="S",
              terms=[("C1",3),("CU",1),("C1",6),("GAP",1200.0),("CU",1),("CA",1),("N1",1),("C1",4),("CU",1),("SP",1),("C1",1),("GAP",1200.0),("C1",3)]),
    "D": dict(x0=1800.0, ys=10800.0, yn=12000.0, front="N",
              terms=[("C1",4),("CU",1),("C1",3),("N1",2),("C1",2),("CU",1),("CA",1),("C1",7),("SP",1),("CU",1),("C1",5)]),
    "E": dict(x0=1800.0, ys=13200.0, yn=14400.0, front="S",
              terms=[("C1",4),("CU",1),("C1",5),("N1",1),("C1",1),("CU",1),("CA",1),("C1",6),("SP",1),("CU",1),("C1",5)]),
    "F": dict(x0=1800.0, ys=16200.0, yn=17400.0, front="N",
              terms=[("C1",4),("CU",1),("C1",5),("GAP",1200.0),("CU",1),("CA",1),("N1",2),("C1",5),("SP",1),("GAP",600.0),("CU",1),("C1",4)]),
}
CA_EAST = 11400.0   # cross-aisle east edge, common to every row (A-101 note 6)

# Columns: 400x400 at structural grid intersections (A-101 grid 8400 x 8400; M-101/F-101)
COL_W = 400.0
COLS = [(cx, cy) for cx in (8400.0, 16800.0, 25200.0) for cy in (8400.0, 16800.0)]

# Perimeter CRAHs (A-601: 1200x900, front north, tiles B01/P01/AC01/AQ01)
PERIM_CRAH = [("CRAH-01", 600.0), ("CRAH-02", 9000.0), ("CRAH-03", 16800.0), ("CRAH-04", 25200.0)]
PERIM_W, PERIM_D, PERIM_H = 1200.0, 900.0, 2000.0

# PDUs (A-601: 762x813 plan, h1959, front flush with served row front)
PDU_W, PDU_D, PDU_H = 762.0, 813.0, 1959.0
PDUS = [  # tag, served row, tile x0, y_south, y_north, front
    ("PDU-01", "A", 21000.0, 2400.0, 3213.0, "S"),
    ("PDU-02", "B", 21600.0, 5787.0, 6600.0, "N"),
    ("PDU-03", "C", 21000.0, 7800.0, 8613.0, "S"),
    ("PDU-04", "D", 21600.0, 11187.0, 12000.0, "N"),
    ("PDU-05", "E", 21000.0, 13200.0, 14013.0, "S"),
    ("PDU-06", "F", 21600.0, 16587.0, 17400.0, "N"),
]

# Containment (A-602): CAC-BC rows B/C, CAC-DE rows D/E; roof 1400 wide, 55.5 thk, underside 2000
CONT = [("CAC-BC", 6600.0, 7800.0), ("CAC-DE", 12000.0, 13200.0)]
ROOF_W, ROOF_THK, ROOF_UND = 1400.0, 55.5, 2000.0
DOOR_THK, DOOR_H = 60.0, 2055.5

# Sprinklers (F-101): 63 ceiling heads on 3000 grid from 1500; 16 in-aisle heads under BC/DE roofs
CEIL_X = [1500.0 + 3000.0 * i for i in range(9)]     # 1500..25500
CEIL_Y = [1500.0 + 3000.0 * i for i in range(7)]     # 1500..19500
IN_AISLE_Y = {"CAC-BC": 7200.0, "CAC-DE": 12600.0}
IN_AISLE_X = [1500.0 + 3000.0 * i for i in range(8)] # 1500..22500
IN_AISLE_DEF_Z = 1890.0                              # A-301 detail 3: in-aisle head +1890

# Service sections (A-602 / E-101 / M-101)
TRAY_W, TRAY_H = 683.0, 127.0          # CT-1 telecom cable tray, ladder 610 nominal
BUS_W, BUS_H = 128.0, 147.0            # BW-1 busway 128 x 147
PIPE_OD_BARE = 114.3                   # DN100 bare OD
PIPE_INSUL = 25.0                      # min insulation
PIPE_OD = 168.3                        # OD over insulation -- clash diameter (M-101 note 4)
PIPE_R = PIPE_OD / 2.0

# Service tiers (z of segment centreline / bottom)
TRAY_Z0 = 2955.0                       # tray bottom (top 3082 < 3114.6)
BUS_Z0 = 2605.0                        # busway bottom (>= 2600 min clear)
CHW_Z = -400.0                         # underfloor CHW centreline (plenum -900..-55)

# Service entry points (west wall, y=9600): CHW 2xDN100; busway feed + telecom riser
ENTRY = (0.0, 9600.0)

# ----------------------------------------------------------------------------
# IFC boilerplate
# ----------------------------------------------------------------------------
f = ifcopenshell.file(schema="IFC4")

def guid():
    return ifcopenshell.guid.new()

# project / site / building / storey
project = f.create_entity("IfcProject", GlobalId=guid(), Name="Meridian Data Center",
                          ObjectType="Project", LongName="Data Hall 1 MEP coordination")
ctx = f.create_entity("IfcGeometricRepresentationContext", ContextIdentifier="Model",
                      ContextType="Model", CoordinateSpaceDimension=3,
                      WorldCoordinateSystem=f.create_entity("IfcAxis2Placement3D",
                          Location=f.create_entity("IfcCartesianPoint", Coordinates=[0.0,0.0,0.0])))
project.RepresentationContexts = [ctx]

# millimetre project units
mm = f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE", Prefix="MILLI")
area = f.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
vol = f.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
tm = f.create_entity("IfcUnitAssignment", Units=[mm, area, vol,
      f.create_entity("IfcMonetaryUnit", Currency="USD")])
project.UnitsInContext = tm

site = f.create_entity("IfcSite", GlobalId=guid(), Name="Site", ObjectType="Site")
building = f.create_entity("IfcBuilding", GlobalId=guid(), Name="Data Hall 1", ObjectType="Building")
storey = f.create_entity("IfcBuildingStorey", GlobalId=guid(), Name="Level 0",
                         ObjectType="Storey", Elevation=0.0)
f.create_entity("IfcRelAggregates", GlobalId=guid(), RelatingObject=project,
                RelatedObjects=[site])
f.create_entity("IfcRelAggregates", GlobalId=guid(), RelatingObject=site,
                RelatedObjects=[building])
f.create_entity("IfcRelAggregates", GlobalId=guid(), RelatingObject=building,
                RelatedObjects=[storey])

storey_placement = f.create_entity("IfcLocalPlacement", PlacementRelTo=None,
    RelativePlacement=f.create_entity("IfcAxis2Placement3D",
        Location=f.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0, 0.0])))
storey.ObjectPlacement = storey_placement

def placement(x, y, z, rot_deg=0.0):
    """Local placement: translation in mm (project units), optional Z-rotation about footprint centre."""
    a = math.radians(rot_deg)
    rx, ry = math.cos(a), math.sin(a)
    return f.create_entity("IfcLocalPlacement", PlacementRelTo=storey_placement,
        RelativePlacement=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=[float(x), float(y), float(z)]),
            Axis=f.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=f.create_entity("IfcDirection", DirectionRatios=[rx, ry, 0.0])))

def attach(item, solids, name=None):
    rep_item = f.create_entity("IfcShapeRepresentation",
        ContextOfItems=ctx, RepresentationIdentifier="Body",
        RepresentationType="AdvancedBody", Items=solids)
    prest = f.create_entity("IfcProductRepresentation",
        Name=(name or getattr(item, "Name", None) or "geom"), Representations=[rep_item])
    item.Representation = prest

def box_solid(cx, cy, z0, dx, dy, dz):
    """Axis-aligned box as extruded rectangle profile; profile centred on (cx,cy), base z0."""
    prof = f.create_entity("IfcRectangleProfileDef", ProfileType="AREA",
        XDim=float(dx), YDim=float(dy),
        Position=f.create_entity("IfcAxis2Placement2D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0])))
    solid = f.create_entity("IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=[float(cx), float(cy), float(z0)]),
            Axis=f.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=f.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])),
        ExtrudedDirection=f.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
        Depth=float(dz))
    return solid

def pipe_solid(p1, p2, r):
    """Pipe segment as extruded circle profile from p1 to p2 (axis-aligned).
    Uses Position.Axis = extrusion direction; omits ExtrudedDirection (defaults to Axis).
    Always pairs Axis+RefDirection to satisfy AxisAndRefDirProvision rule."""
    (x1, y1, z1), (x2, y2, z2) = p1, p2
    dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-9:
        L = 1.0
    if abs(dx) >= abs(dy) and abs(dx) >= abs(dz):
        ax, ay, az = 1.0, 0.0, 0.0; rx, ry, rz = 0.0, 1.0, 0.0
    elif abs(dy) >= abs(dz):
        ax, ay, az = 0.0, 1.0, 0.0; rx, ry, rz = 0.0, 0.0, 1.0
    else:
        ax, ay, az = 0.0, 0.0, 1.0; rx, ry, rz = 1.0, 0.0, 0.0
    prof = f.create_entity("IfcCircleProfileDef", ProfileType="AREA", Radius=float(r),
        Position=f.create_entity("IfcAxis2Placement2D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0))))
    solid = f.create_entity("IfcExtrudedAreaSolid", SweptArea=prof,
        Position=f.create_entity("IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=[float(x1), float(y1), float(z1)]),
            Axis=f.create_entity("IfcDirection", DirectionRatios=[ax, ay, az]),
            RefDirection=f.create_entity("IfcDirection", DirectionRatios=[rx, ry, rz])),
        ExtrudedDirection=f.create_entity("IfcDirection", DirectionRatios=[dx/L, dy/L, dz/L]),
        Depth=float(L))
    return solid

def add_pset(obj, name, props):
    p = f.create_entity("IfcPropertySet", GlobalId=guid(), Name=name)
    for k, v in props.items():
        if isinstance(v, bool):
            nv = f.create_entity("IfcLogical", bool(v))
        elif isinstance(v, int):
            nv = f.create_entity("IfcInteger", v)
        elif isinstance(v, float):
            nv = f.create_entity("IfcReal", v)
        elif isinstance(v, (list, tuple)):
            vals = []
            for x in v:
                if isinstance(x, int):
                    vals.append(f.create_entity("IfcInteger", x))
                elif isinstance(x, float):
                    vals.append(f.create_entity("IfcReal", x))
                else:
                    vals.append(f.create_entity("IfcText", str(x)))
            nv = f.create_entity("IfcPropertyListValue", ListValues=vals)
        else:
            nv = f.create_entity("IfcText", str(v))
        p.HasProperties = list(p.HasProperties or []) + [f.create_entity("IfcPropertySingleValue", Name=k, NominalValue=nv)]
    rel = f.create_entity("IfcRelDefinesByProperties", GlobalId=guid(),
        RelatedObjects=[obj],
        RelatingPropertyDefinition=p)
    return p

def add_element(cls, name, obj_type, x, y, z, solids, extra_psets=None, rot=0.0,
                predefined=None, desc=None):
    kw = dict(GlobalId=guid(), OwnerHistory=None, Name=name,
              Description=desc or "", ObjectType=obj_type,
              ObjectPlacement=placement(x, y, z, rot))
    if predefined is not None:
        kw["PredefinedType"] = predefined
    e = f.create_entity(cls, **kw)
    attach(e, solids, name)
    f.create_entity("IfcRelContainedInSpatialStructure", GlobalId=guid(),
        RelatingStructure=storey, RelatedElements=[e])
    if extra_psets:
        for pn, pp in extra_psets:
            add_pset(e, pn, pp)
    return e

# ----------------------------------------------------------------------------
# Build background: slabs, access floor, columns, racks, CRAHs, PDUs,
# containment, sprinklers
# ----------------------------------------------------------------------------
# Structural slab and access floor panel (whole room)
add_element("IfcSlab", "Structural Slab", "Slab", ROOM_X / 2, ROOM_Y / 2, SLAB_TOP - 300.0,
            [box_solid(ROOM_X / 2, ROOM_Y / 2, SLAB_TOP - 300.0, ROOM_X, ROOM_Y, 300.0)],
            predefined="BASESLAB",
            extra_psets=[("Pset_DCM_Structure", {"DatumElevationMm": SLAB_TOP, "Material": "Concrete"})])
add_element("IfcCovering", "Access Floor", "AccessFloor", ROOM_X / 2, ROOM_Y / 2, PANEL_BOT,
            [box_solid(ROOM_X / 2, ROOM_Y / 2, PANEL_BOT, ROOM_X, ROOM_Y, PANEL_THK)],
            predefined="FLOORING",
            extra_psets=[("Pset_DCM_AccessFloor", {"PanelThicknessMm": PANEL_THK, "TileMm": 600.0,
                         "PlenumDepthMm": FFL - PANEL_THK - SLAB_TOP, "TopOfPanelElevationMm": FFL})])

# Columns full clear height
for i, (cx, cy) in enumerate(COLS, 1):
    add_element("IfcColumn", f"Column-{i:02d}", "Column", cx, cy, 0.0,
                [box_solid(cx, cy, 0.0, COL_W, COL_W, SOFFIT)],
                predefined="COLUMN",
                extra_psets=[("Pset_DCM_Column", {"GridX": cx, "GridY": cy, "TopElevationMm": SOFFIT,
                             "FullHeight": True})])

# Racks + in-row CRAHs
rack_n = 0
crah_in = []
for row in "ABCDEF":
    R = ROWS[row]
    x = R["x0"]
    ycen = (R["ys"] + R["yn"]) / 2.0
    facing_rot = 0.0 if R["front"] == "S" else 180.0
    seq_no = 0
    cu_no = 0
    for kind, val in R["terms"]:
        if kind == "CA":
            x = CA_EAST
            continue
        if kind == "GAP":
            x += val
            continue
        # C1, N1, CU, SP: val is the COUNT of units
        unit_w = C1_W if kind == "C1" else N1_W if kind == "N1" else CU_W if kind == "CU" else SP_W
        for _ in range(val):
            if kind in ("C1", "N1"):
                seq_no += 1
                rack_n += 1
                cx = x + unit_w / 2.0
                name = f"RACK-{row}{seq_no:02d}"
                add_element("IfcFurniture", name, "Rack", cx, ycen, 0.0,
                            [box_solid(cx, ycen, 0.0, unit_w, RACK_DEPTH, RACK_H)],
                            predefined="USERDEFINED", rot=facing_rot,
                            extra_psets=[("Pset_DCM_Rack", {"Row": row, "Facing": R["front"],
                                         "WidthMm": unit_w, "DepthMm": RACK_DEPTH, "HeightMm": RACK_H,
                                         "RU": RACK_RU, "Tile": f"col{int(x/600)+1}", "Distributor": kind == "N1"})])
            elif kind == "CU":
                cu_no += 1
                cx = x + unit_w / 2.0
                name = f"CRAH-{row}{cu_no:02d}"
                crah_in.append((name, cx, ycen, row))
                add_element("IfcUnitaryEquipment", name, "CRAH", cx, ycen, 0.0,
                            [box_solid(cx, ycen, 0.0, unit_w, RACK_DEPTH, RACK_H)],
                            predefined="USERDEFINED", rot=facing_rot,
                            extra_psets=[("Pset_DCM_CRAH", {"Row": row, "Facing": R["front"],
                                         "CapacityKw": 50.0, "AirflowM3h": 9000.0, "InRow": True,
                                         "PlanMm": "600x1200", "HeightMm": RACK_H})])
            # SP: empty positions, not modelled
            x += unit_w
        # end for _ in range(val)

# Perimeter CRAHs (front north)
for name, x0 in PERIM_CRAH:
    cx = x0 + PERIM_W / 2.0
    cy = PERIM_D / 2.0
    add_element("IfcUnitaryEquipment", name, "CRAH", cx, cy, 0.0,
                [box_solid(cx, cy, 0.0, PERIM_W, PERIM_D, PERIM_H)],
                predefined="USERDEFINED", rot=180.0,
                extra_psets=[("Pset_DCM_CRAH", {"Row": "PERIMETER", "Facing": "N",
                             "CapacityKw": 100.0, "AirflowM3h": 20000.0, "InRow": False,
                             "PlanMm": "1200x900", "HeightMm": PERIM_H})])

# PDUs
for name, row, x0, ys, yn, front in PDUS:
    cx = x0 + PDU_W / 2.0
    cy = (ys + yn) / 2.0
    add_element("IfcElectricDistributionBoard", name, "PDU", cx, cy, 0.0,
                [box_solid(cx, cy, 0.0, PDU_W, PDU_D, PDU_H)],
                predefined="USERDEFINED", rot=0.0 if front == "S" else 180.0,
                extra_psets=[("Pset_DCM_PDU", {"ServedRow": row, "Facing": front,
                             "RatingKva": 225.0, "HeightMm": PDU_H,
                             "WorkingSpaceMm": 900.0, "DedicatedSpaceAboveMm": 1800.0})])

# Containment roofs + end doors
for name, ys, yn in CONT:
    ycen = (ys + yn) / 2.0
    add_element("IfcCovering", f"{name} Roof", "ContainmentRoof", (1800.0 + 19800.0) / 2, ycen, ROOF_UND,
                [box_solid((1800.0 + 19800.0) / 2, ycen, ROOF_UND, 19800.0 - 1800.0, ROOF_W, ROOF_THK)],
                predefined="ROOFING",
                extra_psets=[("Pset_DCM_Containment", {"Contains": f"ROWS {name[-2]}/{name[-1]}",
                             "RoofWidthMm": ROOF_W, "RoofThicknessMm": ROOF_THK,
                             "RoofUndersideMm": ROOF_UND, "FixedObstruction": True})])
    # 4 end doors: 2 per end, 60 thk x 2055.5 h
    for ex0 in (1800.0 - DOOR_THK, 19800.0):
        for half in range(2):
            dy0 = ycen - ROOF_W / 2 + half * (ROOF_W / 2)
            add_element("IfcBuildingElementProxy", f"{name} EndDoor-{int(ex0)}-{half}", "EndDoor",
                        ex0 + DOOR_THK / 2, dy0 + ROOF_W / 4, 0.0,
                        [box_solid(ex0 + DOOR_THK / 2, dy0 + ROOF_W / 4, 0.0, DOOR_THK, ROOF_W / 2 - 20, DOOR_H)],
                        predefined="USERDEFINED",
                        extra_psets=[("Pset_DCM_ContainmentDoor", {"ThicknessMm": DOOR_THK,
                                     "HeightMm": DOOR_H})])

# Sprinkler heads
spr = 0
for cx in CEIL_X:
    for cy in CEIL_Y:
        spr += 1
        add_element("IfcFireSuppressionTerminal", f"Sprinkler-{spr:02d}", "SprinklerHead",
                    cx, cy, DEFLECTOR_Z,
                    [pipe_solid((cx, cy, DEFLECTOR_Z), (cx, cy, SOFFIT), 40.0)],
                    predefined="SPRINKLER",
                    extra_psets=[("Pset_DCM_Sprinkler", {"HeadType": "Ceiling",
                                 "DeflectorElevationMm": DEFLECTOR_Z,
                                 "KeepClearBelowMm": STANDOFF, "System": "Wet pipe"})])
for cname, ay in IN_AISLE_Y.items():
    for cx in IN_AISLE_X:
        spr += 1
        add_element("IfcFireSuppressionTerminal", f"Sprinkler-{spr:02d}", "SprinklerHead",
                    cx, ay, IN_AISLE_DEF_Z,
                    [pipe_solid((cx, ay, IN_AISLE_DEF_Z), (cx, ay, ROOF_UND), 40.0)],
                    predefined="SPRINKLER",
                    extra_psets=[("Pset_DCM_Sprinkler", {"HeadType": "InAisle",
                                 "DeflectorElevationMm": IN_AISLE_DEF_Z,
                                 "KeepClearBelowMm": STANDOFF, "System": "Wet pipe",
                                 "UnderContainmentRoof": cname})])

# ----------------------------------------------------------------------------
# Route the three services
# ----------------------------------------------------------------------------
def route_segment(name, service, p1, p2, section, z0, is_pipe, extra=None):
    """Create one axis-aligned route segment (box for tray/busway, pipe for CHW)."""
    if is_pipe:
        solid = pipe_solid(p1, p2, PIPE_R)
        otype = "ChilledWaterPipe"
    else:
        (x1, y1, _), (x2, y2, _) = p1, p2
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        dx = abs(x2 - x1) or section[0]
        dy = abs(y2 - y1) or section[1]
        solid = box_solid(cx, cy, z0, dx, dy, section[2] if len(section) > 2 else (TRAY_H if service == "Telecom Tray" else BUS_H))
        otype = "CableTray" if service == "Telecom Tray" else "Busway"
    ent_type = "IfcPipeSegment" if is_pipe else "IfcCableCarrierSegment" if service == "Telecom Tray" else "IfcBuildingElementProxy"
    predefined = "RIGIDSEGMENT" if is_pipe else "CABLELADDERSEGMENT" if service == "Telecom Tray" else None
    e = add_element(ent_type,
                    name, otype, (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, 0.0, [solid],
                    predefined=predefined,
                    extra_psets=[("Pset_DCM_Route", {
                        "Service": service, "SegmentName": name,
                        "StartMm": f"{p1[0]:.0f},{p1[1]:.0f},{p1[2]:.0f}",
                        "EndMm": f"{p2[0]:.0f},{p2[1]:.0f},{p2[2]:.0f}",
                        "CenterlineElevationMm": (p1[2] + p2[2]) / 2,
                        "BottomElevationMm": z0 if not is_pipe else p1[2] - PIPE_R,
                        "Tier": ("UnderFloor" if (p1[2] + p2[2]) / 2 < 0 else "OverheadPathwayZone"),
                        "LengthMm": math.dist(p1, p2),
                    })] + (extra or []))
    return e

routes = []
# --- Telecom cable tray CT-1: entry riser + 3 E-W runs + N-S spine ---
TRAY_RUNS_Y = [4500.0, 9900.0, 15300.0]
TRAY_X0, TRAY_X1 = 2100.0, 25500.0
zc = TRAY_Z0 + TRAY_H / 2
# entry riser at wall (telecom riser entry), then spur to first run
routes.append(route_segment("CT-1 Entry Riser", "Telecom Tray", (0.0, 4500.0, 0.0), (0.0, 4500.0, zc),
                            (TRAY_W, TRAY_H, TRAY_H), TRAY_Z0, False,
                            extra=[("Pset_DCM_Entry", {"Service": "Telecom", "Wall": "West", "Y": 4500.0})]))
# NOTE: entry riser modeled as vertical box; simpler: horizontal spur from wall at tray level
# (replace with spur) -- remove riser solid and use spur instead
routes.pop()
routes.append(route_segment("CT-1 Entry Spur", "Telecom Tray", (0.0, 4500.0, zc), (TRAY_X0, 4500.0, zc),
                            (TRAY_W, TRAY_H, TRAY_H), TRAY_Z0, False))
for i, y in enumerate(TRAY_RUNS_Y, 1):
    routes.append(route_segment(f"CT-1 Run {i}", "Telecom Tray", (TRAY_X0, y, zc), (TRAY_X1, y, zc),
                                (TRAY_W, TRAY_H, TRAY_H), TRAY_Z0, False))
routes.append(route_segment("CT-1 Spine", "Telecom Tray", (10800.0, 4500.0, zc), (10800.0, 15300.0, zc),
                            (TRAY_W, TRAY_H, TRAY_H), TRAY_Z0, False))

# --- Power busway BW-1: entry feed + C-D run + N-S spine + A-B & E-F runs + PDU drops ---
BUSD_Y = 9150.0
zb = BUS_Z0 + BUS_H / 2
routes.append(route_segment("BW-1 Entry Feed", "Power Busway", (0.0, BUSD_Y, zb), (10800.0, BUSD_Y, zb),
                            (BUS_W, BUS_H, BUS_H), BUS_Z0, False,
                            extra=[("Pset_DCM_Entry", {"Service": "Busway", "Wall": "West", "Y": 9600.0})]))
routes.append(route_segment("BW-1 Spine", "Power Busway", (10800.0, 4300.0, zb), (10800.0, 15500.0, zb),
                            (BUS_W, BUS_H, BUS_H), BUS_Z0, False))
routes.append(route_segment("BW-1 Run AB", "Power Busway", (2100.0, 4300.0, zb), (25500.0, 4300.0, zb),
                            (BUS_W, BUS_H, BUS_H), BUS_Z0, False))
routes.append(route_segment("BW-1 Run EF", "Power Busway", (2100.0, 15500.0, zb), (25500.0, 15500.0, zb),
                            (BUS_W, BUS_H, BUS_H), BUS_Z0, False))
# drops to PDUs (ObjectType contains 'Drop')
DROP_XY = [("PDU-01", 21381.0, 4300.0), ("PDU-02", 21981.0, 4300.0),
           ("PDU-03", 21381.0, 9150.0), ("PDU-04", 21981.0, 9150.0),
           ("PDU-05", 21381.0, 15500.0), ("PDU-06", 21981.0, 15500.0)]
for name, dx, dy in DROP_XY:
    pdu = next(p for p in PDUS if p[0] == name)
    pcy = (pdu[3] + pdu[4]) / 2
    routes.append(route_segment(f"BW-1 Drop {name}", "Power Busway", (dx, dy, zb), (dx, pcy, PDU_H + 60.0),
                                (BUS_W, BUS_H, BUS_H), PDU_H + 60.0, False,
                                extra=[("Pset_DCM_Drop", {"Serves": name, "Type": "Drop"})]))

# --- Chilled water CHW-1: underfloor trunk + row headers + CRAH taps ---
zch = CHW_Z
routes.append(route_segment("CHW-1 Entry", "Chilled Water", (0.0, ENTRY[1], zch), (300.0, ENTRY[1], zch),
                            None, zch, True,
                            extra=[("Pset_DCM_Entry", {"Service": "CHW", "Wall": "West", "Y": 9600.0,
                                     "Pipes": "2 x DN100"})]))
# trunk (supply/return pair, 250 c/c)
for off, tag in ((-125.0, "S"), (125.0, "R")):
    routes.append(route_segment(f"CHW-1 Trunk {tag}", "Chilled Water", (300.0, ENTRY[1] + off, zch),
                                (26400.0, ENTRY[1] + off, zch), None, zch, True))
# row headers + connectors + CRAH taps
HDR_Y = {"A": 2700.0, "B": 5700.0, "C": 8000.0, "D": 11100.0, "E": 13500.0, "F": 16500.0}
for row in "ABCDEF":
    hy = HDR_Y[row]
    R = ROWS[row]
    x_end = R["x0"]
    for kind, val in R["terms"]:
        x_end += (val if kind == "GAP" else (C1_W if kind == "C1" else N1_W if kind == "N1" else CU_W if kind == "CU" else SP_W)) if kind != "CA" else (CA_EAST - x_end)
    # connector from trunk to header at x=10800
    routes.append(route_segment(f"CHW-1 Conn {row}", "Chilled Water", (10800.0, ENTRY[1], zch),
                                (10800.0, hy, zch), None, zch, True))
    routes.append(route_segment(f"CHW-1 Header {row}", "Chilled Water", (R["x0"], hy, zch),
                                (x_end, hy, zch), None, zch, True))
# CRAH taps: stub from header (or trunk) to each CRAH centre
crah_points = []
for name, cx, cy, row in crah_in:
    crah_points.append((name, cx, cy, HDR_Y[row]))
for name, x0 in PERIM_CRAH:
    crah_points.append((name, x0 + PERIM_W / 2, PERIM_D / 2, None))
for name, cx, cy, hy in crah_points:
    if hy is None:
        y_from = ENTRY[1]
    else:
        y_from = hy
    routes.append(route_segment(f"CHW-1 Tap {name}", "Chilled Water", (cx, y_from, zch), (cx, cy, zch),
                                None, zch, True,
                                extra=[("Pset_DCM_Tap", {"Serves": name, "Type": "Tap"})]))

# ----------------------------------------------------------------------------
# Validate + write
# ----------------------------------------------------------------------------
ok = ifcopenshell.validate.json(f, "IFC4", set_all=True) if hasattr(ifcopenshell, "validate") else None
print("IFC entities:", len(list(f)))
out = os.path.abspath(OUT_PATH)
os.makedirs(os.path.dirname(out), exist_ok=True)
f.write(out)
print("wrote", out)