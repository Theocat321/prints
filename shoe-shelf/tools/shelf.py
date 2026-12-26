"""Raised shoe shelf, 500 wide x 400 deep x 200 tall, printed in pieces on a 220 x 215 bed.

Side profile (X = width, Z = height) is a hollow box section extruded along the depth (Y):

    +---------------------------- top beam (24 mm deep box) ----------------------------+
    | L piece (leg + 208 mm of top) |<-dovetail-> middle (84 mm) <-dovetail->| L piece  |
    | leg (16 mm box)                                                       leg          |

Depth is split in two halves of 200 mm. All four L pieces are the same part (left/right and
front/back are the same piece turned round) and both middles are the same part.
Front and back halves join with printed plugs pushed into the hollow cells, plus glue.
"""
import trimesh
from manifold3d import CrossSection, Manifold

WIDTH = 500.0
HEIGHT = 200.0
HALF_DEPTH = 200.0      # two halves -> 400 mm deep
T = 1.2                 # wall thickness (3 lines at 0.4 mm)
LEG_W = 16.0            # leg box thickness (X)
BEAM_H = 24.0           # top beam box depth (Z)
BEAM_Z = HEIGHT - BEAM_H
L_SPAN = 208.0          # each L piece covers x = 0..208 of the top
MID_LEN = WIDTH - 2 * L_SPAN   # 84 mm between socket faces
CAP = 2.0               # solid cap on the outer face of each half

# dovetail: narrow at the joint face, wide at the tip
DT_ROOT, DT_TIP, DT_LEN = 10.0, 15.0, 9.0
CLEAR = 0.25            # per side, sliding fit
END_BLOCK = 15.0        # solid block at the end of the L top that holds the socket

PLUG = (13.2, 21.2, 40.0)  # fits leg cells (13.6 wide) and top cells (21.6 tall)


def poly(pts):
    """CrossSection from a polygon in either winding."""
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    return CrossSection([pts if area > 0 else pts[::-1]])


def rect(x0, z0, x1, z1):
    return CrossSection.square((x1 - x0, z1 - z0)).translate((x0, z0))


def l_outline():
    """Filled outline of the L (used for the outer cap)."""
    gus = poly([(LEG_W, BEAM_Z - 50), (LEG_W + 50, BEAM_Z), (LEG_W, BEAM_Z)])
    return rect(0, 0, LEG_W, HEIGHT) + rect(0, BEAM_Z, L_SPAN, HEIGHT) + gus


def dovetail(x_face, direction, clear=0.0):
    """Trapezoid with its narrow end on x_face, widening in `direction` (+1 into +x)."""
    zc = BEAM_Z + BEAM_H / 2
    r, t = DT_ROOT / 2 + clear, DT_TIP / 2 + clear
    ln = DT_LEN + (0.5 if clear else 0.0)
    x2 = x_face + direction * ln
    return poly([(x_face, zc - r), (x2, zc - t), (x2, zc + t), (x_face, zc + r)])


def l_profile():
    p = CrossSection()
    # leg skins, bottom cap and cross webs
    p += rect(0, 0, T, HEIGHT) + rect(LEG_W - T, 0, LEG_W, BEAM_Z + T)
    for z in (0.0, 44.0, 88.0, 132.0):
        p += rect(0, z, LEG_W, z + T)
    # top beam skins and webs
    p += rect(0, BEAM_Z, L_SPAN, BEAM_Z + T) + rect(0, HEIGHT - T, L_SPAN, HEIGHT)
    for x in (60.0, 110.0, 160.0):
        p += rect(x, BEAM_Z, x + T, HEIGHT)
    # gusset: diagonal web from leg to beam
    d = 50.0
    gus = poly([(LEG_W - 0.5, BEAM_Z - d), (LEG_W + d, BEAM_Z + 0.5),
                (LEG_W + d - 2.9, BEAM_Z + 0.5), (LEG_W - 0.5, BEAM_Z - d + 2.9)])
    p += gus
    # solid end block with the dovetail socket
    p += rect(L_SPAN - END_BLOCK, BEAM_Z, L_SPAN, HEIGHT)
    p -= dovetail(L_SPAN, -1, CLEAR)
    return p


def mid_profile():
    x0, x1 = L_SPAN, L_SPAN + MID_LEN
    p = rect(x0, BEAM_Z, x1, BEAM_Z + T) + rect(x0, HEIGHT - T, x1, HEIGHT)
    p += rect(x0, BEAM_Z, x0 + 5, HEIGHT) + rect(x1 - 5, BEAM_Z, x1, HEIGHT)
    p += rect((x0 + x1) / 2 - T / 2, BEAM_Z, (x0 + x1) / 2 + T / 2, HEIGHT)
    p += dovetail(x0, -1) + dovetail(x1, +1)
    return p


def mid_outline():
    x0, x1 = L_SPAN, L_SPAN + MID_LEN
    return rect(x0, BEAM_Z, x1, HEIGHT) + dovetail(x0, -1) + dovetail(x1, +1)


def extrude_half(profile, outline, outer_cap_cut=None):
    """Extrude profile along +Y for one depth half, solid cap at y=0 (the outer face)."""
    body = Manifold.extrude(profile, HALF_DEPTH)
    cap_cs = outline if outer_cap_cut is None else outline - outer_cap_cut
    cap = Manifold.extrude(cap_cs, CAP)
    # extrude goes along +Z; turn so profile is X/Z and depth is Y
    return (body + cap).rotate((90, 0, 0)).mirror((0, 1, 0))


def l_piece():
    """In shelf coordinates: x 0..208, y 0..200 (y=0 outer face), z 0..200."""
    return extrude_half(l_profile(), l_outline(), dovetail(L_SPAN, -1, CLEAR))


def mid_piece():
    return extrude_half(mid_profile(), mid_outline())


def plug():
    w, h, ln = PLUG
    return Manifold.cube((w, ln, h))


# --- print orientation -------------------------------------------------------

def l_print():
    """Stand on the outer cap: profile on the bed, depth goes up."""
    m = l_piece().rotate((90, 0, 0))
    b = m.bounding_box()
    return m.translate((-b[0], -b[1], -b[2]))


def mid_print():
    """Lie flat with the shelf top surface on the bed."""
    m = mid_piece().rotate((180, 0, 0))
    b = m.bounding_box()
    return m.translate((-b[0], -b[1], -b[2]))


def endcap_print():
    """Half-depth build: 2 mm L-shaped plate glued over the open front face of the turned-round
    right-hand L (same outline as the L's own solid cap, socket left open). Prints flat."""
    m = Manifold.extrude(l_outline() - dovetail(L_SPAN, -1, CLEAR), CAP)
    b = m.bounding_box()
    return m.translate((-b[0], -b[1], -b[2]))


def plug_print():
    w, h, ln = PLUG
    return Manifold.cube((w, h, ln))  # stands up so its sliding faces are clean walls


def assembled():
    """Whole shelf in shelf coordinates for the review render."""
    lf = l_piece()
    lb = lf.mirror((0, 1, 0)).translate((0, 2 * HALF_DEPTH, 0))
    rf = lf.mirror((1, 0, 0)).translate((WIDTH, 0, 0))
    rb = lb.mirror((1, 0, 0)).translate((WIDTH, 0, 0))
    mf = mid_piece()
    mb = mf.mirror((0, 1, 0)).translate((0, 2 * HALF_DEPTH, 0))
    return [lf, lb, rf, rb, mf, mb]


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)
