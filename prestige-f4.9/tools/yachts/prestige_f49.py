"""Prestige F4.9 flybridge motor yacht, 1:75, full hull on a cradle stand.

Geometry lives in f49_geom (calibration and shared shapes), f49_hull (topsides and underbody)
f49_fly (flybridge) and f49_top (salon, swim platform); the stand is generic (yachts.stand).
"""

from dataclasses import dataclass

from manifold3d import Manifold, OpType

from yachts.f49_fly import cushions, fly_visor, flybridge
from yachts.f49_geom import MM_PER_M, x_of
from yachts.f49_hull import DECK_TOP_Z, cockpit_bench, topsides, underbody
from yachts.f49_top import platform, salon
from yachts.stand import stand

SADDLE_X_PX = (410, 790)  # under the salon's aft end and under the windscreen
LAYER_MM = 0.12  # building-process.json layer height
# Topsides: swap to grey on the first layer above the highest deck, so only the sunpad is grey.
SUNPAD_SWAP_MM = (int(DECK_TOP_Z * MM_PER_M / LAYER_MM) + 1) * LAYER_MM

NOTES = """# Prestige F4.9 flybridge, 1:75

## Scale
- 1:75. Hull 13.44 m = 179 mm; with the swim platform 197 mm.

## Sources (refs/)
- Profile and deck plans: Prestige 2026 collection brochure pp.62-63,
  https://app.prestige-yachts.com/uploads/document/26760e5a5fcf6bc0ec40cb476c6eb964.pdf
- Prestige spec: length overall 15.18 m, hull length 13.44 m, beam 4.49 m, draft 1.17 m.
- Photos: photo-sunset.jpg (side on, bimini version), photo-running.jpg (hard top version).

## Modelled
- Full hull on a cradle stand: a charcoal plinth with two saddles cut to the hull bottom.
- Topsides lofted from the profile sheer and stem and the deck plan widths, with a slight flare;
  cockpit well with a grey bench and a table; foredeck sunpad (grey by a filament swap); dark hull bands, the aft shoulder line,
  the gunwale line and the aft vent as 0.6 mm grooves (a black paint pen fills the bands crisply).
- Underbody (grey, like antifouling): slightly convex V, keel sweeping up to the stem foot,
  two IPS pods.
- Salon as one dark piece (the glass).
- Flybridge from the brochure's flybridge plan: grey L-sofa with backrests and a table aft, a
  grey lounger to port, stairwell with steps down to starboard, grey helm seat with backrest and console with a raised
  dash to starboard, radar mast with radome, two satellite domes. The front sweep (raised
  windscreen and coaming) is a separate charcoal piece glued on a thin white lip, as drawn.
- Swim platform as its own piece.

## Assumed
- Flare: waterline 90% of deck width, over the lowest 0.6 m.
- Underbody: canoe body 0.62 m deep, V with no chines or spray rails; pods 0.8 m off centre.
- Stem drawn straight from the waterline to the stem head.

## Omitted
- Rails, bow pulpit and anchor, antenna, windscreen frames, bimini/hard top, tender, cushions,
  propellers, bow thruster.

## Assembly
- Glue the underbody to the topsides on the waterline faces (they match exactly).
- Glue the grey cushions in: the bench on the cockpit floor, the sofa, lounger and helm seat on
  the flybridge floor (0.15 mm fit gap to the coaming).
- Glue the swim platform to the transom, the salon into its pocket, the flybridge on the salon,
  the charcoal sweep onto the flybridge's front lip.
- Set the boat in the saddles; a drop of glue in each if it will be moved around.
"""


Colours = tuple[tuple[float, str], ...]  # (height above the piece's print bottom in mm, filament)
WHITE: Colours = ((0.0, "white"),)
GREY: Colours = ((0.0, "grey"),)
CHARCOAL: Colours = ((0.0, "charcoal"),)


@dataclass(frozen=True)
class Piece:
    name: str
    solid: Manifold  # mm, in place (waterline at z = 0)
    colours: Colours
    upside_down: bool = False  # printed flipped, on its top face


def pieces() -> list[Piece]:
    mm = (MM_PER_M,) * 3
    grey_cushions = [Piece(name, solid.scale(mm), GREY) for name, solid in cushions().items()]
    return [
        Piece("topsides", topsides().scale(mm), ((0.0, "white"), (SUNPAD_SWAP_MM, "grey"))),
        Piece("underbody", underbody().scale(mm), GREY, upside_down=True),
        Piece("cockpit-bench", cockpit_bench().scale(mm), GREY),
        Piece("salon", salon().scale(mm), CHARCOAL),
        Piece("flybridge", flybridge().scale(mm), WHITE),
        Piece("fly-visor", fly_visor().scale(mm), CHARCOAL),
        *grey_cushions,
        Piece("platform", platform().scale(mm), WHITE),
    ]


def base(boat_pieces: list[Piece]) -> Manifold:
    boat = Manifold.batch_boolean([p.solid for p in boat_pieces], OpType.Add)
    bottom = next(p.solid for p in boat_pieces if p.name == "underbody")
    return stand(boat, bottom, tuple(x_of(px) * MM_PER_M for px in SADDLE_X_PX))
