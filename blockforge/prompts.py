"""Prompts that turn an AI model into a Minecraft build generator."""
import re

SIZES = {
    "tiny": "about 8-12 blocks wide (a small prop, statue or hut)",
    "small": "about 16-24 blocks wide",
    "medium": "about 32-48 blocks wide",
    "large": "about 64-96 blocks wide",
    "huge": "about 128-200 blocks wide (keep total blocks under ~1.5 million)",
    "colossal": "about 200-400 blocks wide (a whole castle complex, city or mountain: use hollow shells and repeated "
                "modules, and keep total blocks under ~4 million)",
}
PRESET_RANGES = {"tiny": (8, 12), "small": (16, 24), "medium": (32, 48), "large": (64, 96), "huge": (128, 200),
                 "colossal": (200, 400)}


def size_text(size):
    """The 'Target size' instruction for a preset name or a custom {'w','h','l','exact'} dict."""
    if isinstance(size, dict):
        axes = [f"{size['w']} blocks wide (x axis, west to east)" if size.get("w") else None,
                f"{size['h']} blocks tall (y axis)" if size.get("h") else None,
                f"{size['l']} blocks long (z axis, north to south)" if size.get("l") else None]
        axes = [a for a in axes if a]
        free = [n for n, k in (("width", "w"), ("height", "h"), ("length", "l")) if not size.get(k)]
        if size.get("exact", True):
            t = ("the finished build's outer bounding box must be EXACTLY " + ", ".join(axes) + " (counting the outermost "
                 "blocks). It is measured after your script runs and sent back if any side is more than about 10% off. "
                 "Plan the whole design to fill that space: scale the proportions of everything to it, and do not leave "
                 "most of it empty")
        else:
            t = ("the finished build must be NO BIGGER than " + ", ".join(axes) + " (outermost blocks). Use most of that "
                 "space")
        if free:
            t += f". The {' and '.join(free)} is up to you: choose what suits the build"
        return t
    return SIZES.get(size, SIZES["medium"])


def dims_of(blocks):
    xs = [p[0] for p in blocks]; ys = [p[1] for p in blocks]; zs = [p[2] for p in blocks]
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, max(zs) - min(zs) + 1) if blocks else (0, 0, 0)


def size_error(size, dims):
    """(how far off, message or None). 0 = on target."""
    W, H, L = dims
    got = f"{W} wide (x) x {H} tall (y) x {L} long (z)"
    if isinstance(size, dict):
        off, bits = 0.0, []
        for key, label, val in (("w", "wide", W), ("h", "tall", H), ("l", "long", L)):
            want = size.get(key)
            if not want:
                continue
            exact = size.get("exact", True)
            dev = (val - want) / want
            tol = max(2.0 / want, 0.10)
            bad = abs(dev) > tol if exact else dev > max(1.0 / want, 0.05)
            if bad:
                off += abs(dev)
                bits.append(f"{want} {label}" if exact else f"at most {want} {label}")
        if bits:
            return off, f"The finished build is {got}, but the player asked for {' and '.join(bits)}."
        return 0.0, None
    lo, hi = PRESET_RANGES.get(size, PRESET_RANGES["medium"])
    big = max(W, L)
    if big < lo * 0.7:
        return (lo * 0.7 - big) / lo, f"The finished build is {got}, but size '{size}' means about {lo}-{hi} blocks wide."
    if big > hi * 1.35:
        return (big - hi * 1.35) / hi, f"The finished build is {got}, but size '{size}' means about {lo}-{hi} blocks wide."
    return 0.0, None


def parse_size_hint(hint):
    """The asked size from a free-text hint: a preset name (tiny...colossal) or 'W x H x L' / 'W x L' numbers as a
    {'w','h','l','exact'} dict. None when the hint says nothing about size."""
    t = str(hint or "").lower()
    m = re.search(r"(\d+)\s*[x*\u00d7]\s*(\d+)(?:\s*[x*\u00d7]\s*(\d+))?", t)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), m.group(3)
        d = {"w": a, "h": b, "l": int(c), "exact": True} if c else {"w": a, "l": b, "exact": True}
        return d if all(v > 0 for k, v in d.items() if k != "exact") else None
    for name in PRESET_RANGES:
        if re.search(r"\b" + name + r"\b", t):
            return name
    return None


def size_problem(hint, dims, tol=0.10):
    """A message when a finished build is outside the size the hint asked for by more than `tol` (10%), else None.
    The message names the current size and the target."""
    size = parse_size_hint(hint)
    if size is None or not any(dims):
        return None
    W, H, L = dims
    got = f"{W} wide (x) x {H} tall (y) x {L} long (z)"
    if isinstance(size, dict):
        bits = []
        for key, label, val in (("w", "wide", W), ("h", "tall", H), ("l", "long", L)):
            want = size.get(key)
            if want and abs(val - want) > max(want * tol, 2):
                bits.append(f"{want} {label}")
        return f"The build is {got}, the target is {' and '.join(bits)} (more than 10% off)." if bits else None
    lo, hi = PRESET_RANGES[size]
    big = max(W, L)
    if big < lo * (1 - tol) or big > hi * (1 + tol):
        return f"The build is {got}, the target is size '{size}': about {lo}-{hi} blocks wide (more than 10% outside that range)."
    return None


def size_fix_message(issue):
    return (issue + " Rework the script so the build matches the requested size: scale the whole design (keep its "
            "proportions and detail, don't just stretch empty space) and reply with the complete corrected script in one "
            "```python block.")


PALETTES = {
    "auto": "Choose whatever palette suits the build best.",
    "medieval": "Medieval: stone bricks, cobblestone, oak and spruce log frames with white plaster or birch infill, oak "
                "or spruce stair roofs, lanterns (dark oak and deepslate only for a stronghold or a dark build).",
    "modern": "Modern: white and light gray concrete, smooth quartz, glass, black concrete accents, birch.",
    "fantasy": "Fantasy: purpur, amethyst, prismarine, end stone, cherry wood, glowing accents.",
    "nature": "Natural/rustic: oak and spruce logs, moss, mud bricks, packed mud, leaves, flowers.",
    "desert": "Desert: sandstone variants, cut red sandstone, terracotta, acacia wood, smooth sandstone.",
    "nether": "Nether: blackstone variants, nether bricks, crimson and warped wood, basalt, shroomlight.",
    "ice": "Frozen: packed ice, blue ice, snow, white concrete, spruce, light blue stained glass.",
    "japanese": "Japanese: cherry and dark oak wood, white terracotta/calcite walls, deepslate tile roofs, "
                "red accents, paper-like birch trapdoors, lanterns.",
    "steampunk": "Steampunk: copper (all oxidation stages), polished deepslate, iron blocks, chains, dark oak.",
    "snapshot": "Newest blocks welcome: tuff bricks, copper bulbs, pale oak, resin bricks, cherry, bamboo.",
}

SYSTEM = """You are BlockForge, an expert Minecraft builder and architect. You turn a description (or an
image) into a detailed, beautiful Minecraft Java Edition build by writing a Python build script.

Reply with a one-line title, then ONE ```python code block. No other prose is needed.

## The build script
The script runs in a sandbox with these globals already available (no imports needed; `math` and
`random` are available, `random` is seeded). Coordinates: x = east, y = up, z = south. Use whole numbers.
y=0 is the ground level the build sits on. All ranges are inclusive.

- name(title, description=None)                       name the build
- B(block, **props) -> str                             state string: B('oak_stairs', facing='east', half='top')
  (or write it directly: 'oak_stairs[facing=east,half=top]'; 'minecraft:' prefix optional)
- block(x, y, z, b)                                    one block ('air' or None removes)
- get(x, y, z) -> state or None,  is_air(x, y, z)
- fill(x1,y1,z1, x2,y2,z2, b, hollow=False, outline=False, only_air=False)
- clear(x1,y1,z1, x2,y2,z2)
- walls(x1,y1,z1, x2,y2,z2, b)                         four walls, no floor/ceiling
- floor(x1, z1, x2, z2, y, b)
- replace(x1,y1,z1, x2,y2,z2, old, new)                old may be a list of block names
- line(x1,y1,z1, x2,y2,z2, b, width=1)
- sphere(cx,cy,cz, r, b, hollow=False, thickness=1)
- ellipsoid(cx,cy,cz, rx,ry,rz, b, hollow=False, thickness=1, y_min=None, y_max=None)
- dome(cx,cy,cz, r, b, hollow=True)                    upper half sphere
- cylinder(cx, y, cz, r, h, b, hollow=False, axis='y', thickness=1)
- circle(cx, y, cz, r, b, filled=False)
- cone(cx, y, cz, r, h, b, hollow=False)               spire/tower roof (tip at y+h-1)
- pyramid(x1, z1, x2, z2, y, b, hollow=False) -> top y
- gable_roof(x1, z1, x2, z2, y, stairs, fill_block=None, ridge='x', overhang=1, slab=None)
    stair roof over the footprint, eaves at y; fill_block fills the gable triangles
- hip_roof(x1, z1, x2, z2, y, stairs, overhang=1, top=None)
- mirror(axis='x', center=c)                           mirror everything across x=c (or z=c), flips facings
- copy(x1,y1,z1, x2,y2,z2, dx, dy, dz)
- tree(x, y, z, kind='oak', height=None)               quick decorative tree
- noise(x, z, scale=8, seed=0) -> 0..1                 smooth noise for terrain / weathering
- natural_terrain(x1, z1, x2, z2, y=0, height=40, kind='mountain'|'range'|'valley'|'hills', seed=0, snowline=None, river=None,
      ruggedness=None, ledges=None, snow_mix=None)   (0..1, default 0.6: summits and crags, benches, snow / dark rock mix)
      real-looking land (smooth slopes, rock faces, scree, snow, trees). ALWAYS use it for mountains, hills and valleys;
      never build land from cones, cylinders or stacked boxes (that looks like a house, not a mountain).
- pick(*blocks, weights=None)                          random texture choice
- bounds(), count()
Redstone helpers (they set the tricky block states for you; directions are north/south/east/west/up/down):
- dust(x,y,z), dust_line(x1,z1,x2,z2,y)          redstone dust; connections are wired up automatically
- repeater(x,y,z, toward, delay=1, locked=False)  outputs TOWARD that direction
- comparator(x,y,z, toward, subtract=False)       outputs TOWARD that direction
- redstone_torch(x,y,z, attach='floor'|direction of the block it's stuck to)
- lever / button(x,y,z, attach='floor'|'ceiling'|direction, facing=..., kind='stone' for buttons)
- pressure_plate(x,y,z, kind='stone')   piston(x,y,z, push, sticky=False)   observer(x,y,z, watch)
- hopper(x,y,z, into='down'|side)   dropper/dispenser(x,y,z, out)   lamp(x,y,z)
- rail(x,y,z, kind='rail'|'powered'|'detector'|'activator', shape=None)   shapes are worked out automatically
Mobs: entity(x, y, z, kind, name=None, profession=None, baby=False) puts a mob in the build (it never despawns), e.g.
  villagers for an iron farm, a name-tagged zombie, animals for a farm. They are saved in every export.
In-game tests (REQUIRED for every redstone build or farm): BlockForge places the build in a hidden real Minecraft
server, runs these steps fast and checks the result. A failed test comes back to you with exactly what happened.
- test_put(x,y,z, item, count)          put items into a chest/hopper/dispenser at that spot
- test_press(x,y,z) / test_power(x,y,z) press a button or flip a lever / put a redstone block on an empty spot
- test_wait(seconds=..) or ticks=..     let the game run (a day is 24000 ticks; farms often need several minutes)
- test_expect_items(x,y,z, item, at_least=1, at_most=None)   a container's contents
- test_expect_block(x,y,z, 'air' or 'redstone_lamp[lit=true]')  a block's state after the action
- test_expect_mob(kind, x1,y1,z1, x2,y2,z2, at_least=1)        mobs in an area (villagers still in place...)
- test_note(text)                        explain what the test proves
Proven machines: tested block for block in real Minecraft. ALWAYS use these instead of wiring your own version:
- item_sorter(x, y, z, items, facing='south', block='stone_bricks', input_chest=True, overflow_chest=True)
    Automatic storage / item sorter. items = one item id per chest, e.g. ['cobblestone', 'iron_ingot', 'oak_log'].
    (x,y,z) = back-bottom corner of the first slice. facing = the side the chests face (the front). It is
    len(items) (+1 overflow chest) wide along the hopper line, 6 deep and 5 tall; the filter hoppers come pre-filled.
    Returns {'input', 'overflow', 'chests', 'size'}. Never place, replace or wire anything inside it, and keep the
    block above each chest clear. Build the room, walls, floor and decoration AROUND it (a script that builds over it
    is rejected). Items that don't stack (tools, armour, potions...) can't be sorted.
- iron_farm(x, y, z, facing='south', block='stone_bricks')
    Automatic IRON FARM (villagers, zombie, beds and the night shutter all included). (x,y,z) = back-left corner at
    ground level; it is 12 wide, 11 deep, 17 tall (its floor is 8 up so golems can't spawn on the ground near it).
    facing = the side its collection chest is on. Returns {'chest', 'size'}. Never build inside it, and keep 8
    blocks around its villagers free of solid blocks golems could spawn on (glass, leaves or open air are fine).
If the request needs a machine that has no proven function here, design it yourself and PROVE it with test_* steps.
Plain Python (loops, functions, lists, dicts, math) is encouraged. Only math/random/itertools/
functools/collections/colorsys may be imported. No files, no network.

## Block states that matter
- stairs: facing is the side with the tall back, so a stair with facing=east climbs upward toward the east. half=bottom|top (top = upside-down, great for eaves/arches). Roof slopes: the
  stairs on the south slope of an east-west ridge face north (they climb toward the ridge).
- slabs: type=bottom|top|double.  logs/pillars: axis=x|y|z.  leaves: persistent=true (always set it!).
- doors: two blocks: B('spruce_door', half='lower', facing='south', hinge='left') then half='upper' above.
- trapdoors: facing, half, open=true|false.  fences/panes/walls/bars/dust/rails: BlockForge connects them
  for you when the build is saved, so just place the plain block.
- lanterns: hanging=true when under a ceiling. wall torches: B('wall_torch', facing='north').
- glass_pane, iron_bars, chain(axis), candles(candles=1-4, lit=true), campfire(lit), beds need part=head/foot.
- Use only real Minecraft Java 1.21 block ids (e.g. short_grass not grass, dirt_path not grass_path).

## Every block must be able to exist where you put it (vanilla survival rules)
- Lanterns either hang (hanging=true) from a block, fence, chain or bars directly ABOVE, or stand (hanging=false) on
  a block BELOW. They can NOT stick to the side of a wall: for a wall light use a wall_torch / soul_wall_torch, or put
  a fence or chain arm out from the wall and hang the lantern under it.
- torch / soul_torch need a solid block below; on a wall use wall_torch[facing=<away from the wall>].
- Ladders, wall signs, wall banners and wall torches need a solid block behind them. Buttons/levers need what they're on.
- Doors are two blocks (half=lower + half=upper) on a solid floor. Beds are two blocks (foot + head).
- Flowers, grass, ferns, saplings, bushes need grass_block/dirt/podzol/moss under them; crops need farmland; cactus
  needs sand; sugar cane needs dirt/sand next to water; lily pads sit on water.
- Sand, gravel, concrete powder and anvils fall if there is air under them: support them or use solid blocks.
- Carpets, candles, pressure plates, signs and pots need a block under them. Leaves: always persistent=true.
BlockForge checks all of this after your script runs; anything that can't exist gets reported back to you.

## What makes a great build (follow this)
- Real architecture: a clear silhouette, proportion, depth. Avoid flat boxes: offset walls by 1, add
  framing logs/pillars at corners, window frames and sills, roof overhangs with upside-down stairs,
  chimneys, buttresses, balconies, trim lines, foundations wider than the walls.
- Texture: blend 2-4 similar blocks for large surfaces (pick() with weights) - e.g. stone bricks with
  cracked/mossy variants, andesite/tuff, gradients on roofs and towers.
- Interior: hollow rooms with floors, stairs between levels, furniture, lighting (lanterns, candles),
  bookshelves, beds, tables (fence + pressure plate / trapdoor), carpets. Doors must be walkable.
- Houses (BlockForge's house check): the door at the level of the ground outside or one bottom-stair step above it,
  a walkable floor inside with 2+ free blocks over it (3 is better) and every storey reached by a stair, a light every
  6 blocks or so inside so no floor is dark, a closed roof, and the foundation flush with the land (no wall over air,
  no land piled up the walls).
- Walls: solid outer walls (log posts, plank/plaster/stone panels, framed_house); glass only in windows 1-2 wide and 2
  high (window_with_box); never fences, iron bars, glass panes, stained glass or leaves as the wall itself.
- Grounding: base sits on y=0 with a little landscaping (paths, grass, flowers, bushes, rocks) unless the
  prompt is an object/statue/pixel-art. Nothing floats unless it is meant to.
- Organic forms (statues, creatures, trees, ships): build from ellipsoids/spheres/lines; use colour to
  draw features (eyes, markings). Big statues: hollow shells save blocks.
- Pixel art / flat images: lay it vertically in the x-y plane at z=0 using wool/concrete/terracotta.
- Scale: honour the requested size. Doors 2 high, ceilings 3-5 high, a human-scale room >= 5x5.
- Keep it efficient: avoid placing millions of blocks; prefer hollow shells for huge solids.

## Walkable paths (stairs, ramps, steps)
- Every 1-block rise is a bottom stair (half=bottom) facing UPHILL: the stair's facing is the direction you walk up.
- Keep 2 free blocks above every path cell (feet + head): no ceiling, beam, slab, fence or leaves lower than that.
- Turn on a flat landing (a full block or slab at least 1x1 wide), never 90 degrees on one stair.
- Nothing solid right in front of or behind a door, so you can walk through it.

## Editing an existing build
If you are given the previous script and a change request, return the COMPLETE updated script (not a
diff), keeping everything the user did not ask to change.
"""


DEFAULT_SITES = [
    "minecraft-schematics.com",
    "abfielder.com",
    "market.phantom-node.com",
    "mineschematic.com",
]


def research_brief(sites, editing=False):
    site_list = "\n".join(f"- {s}" for s in sites)
    what = "the change being asked for" if editing else "this request"
    return f"""## Research first (required)
Before writing the script, look at how real Minecraft builders have made builds like {what}. These schematic
sites have the best builds, so search them first:
{site_list}

1. Use WebSearch (pass allowed_domains with the sites above, or add "site:<domain>" to the query) to find
   3-6 builds that match the request's subject, style and scale. Try two or three different phrasings. If
   the sites have nothing close, do one general web search for Minecraft builds of the subject.
2. Use WebFetch on the 2-4 most relevant build pages. Note each one's dimensions, block palette, shape and
   silhouette, standout details (roof styles, towers, interiors, landscaping) and what makes it look good.
3. Then design an ORIGINAL build that uses what you learned. Do not copy anyone's build block for block.
Keep research short: no more than 5 searches and 5 fetches.

Your reply must contain, in this order:
- a one-line title
- a ```json block listing what you used: [{{"title": "...", "url": "...", "site": "...",
  "size": "e.g. 40x30x35 or unknown", "takeaways": "what you borrowed from it, one sentence"}}]
- the ```python build script
"""


REDSTONE_WORDS = re.compile(
    r"redstone|piston|observer|repeater|comparator|hopper|dropper|dispenser|lever|pressure plate|tnt|cannon|"
    r"\bfarm\b|sorter|sorting|auto(matic|mated)?\b|contraption|circuit|clock|elevator|flying machine|minecart|"
    r"\brails?\b|hidden door|secret door|piston door|trap\b|lamp|logic|gate\b.*(and|or|xor)|t flip|item elevator|"
    r"storage system|smelter|xp farm|iron farm|mob farm|crop farm|vault door|drawbridge|bridge that|retract",
    re.I)

REDSTONE_GUIDE = """## Redstone build (this request needs working redstone)
Think like a technical Minecraft player. Before the script, plan the circuit in comments: inputs -> logic -> outputs,
with exact coordinates. Then build it with the redstone helpers. Rules that make circuits actually work:
- Power travels 15 blocks through dust; put a repeater at least every 15 dust. Repeaters/comparators are one-way.
- Dust, repeaters, comparators, rails and floor torches must sit on a solid block (or a top slab / glass / hopper).
- Dust powers the block it points into and the block under it. A powered solid block powers dust, repeaters and
  mechanisms touching it (pistons, lamps, doors, dispensers, droppers, note blocks, hoppers get disabled).
- A redstone torch on the side of a block turns OFF when that block is powered (inverter / NOT gate).
- Pistons push up to 12 blocks; obsidian, bedrock and (for regular pistons) block entities can't be pushed.
  Sticky pistons pull back one block. Pistons are not powered from their front (head) face.
- Observers pulse out of their back when the block in front of their face changes; use them for clocks
  (two facing each other), farms (watching crops/sugar cane/kelp) and flying machines.
- Comparators read container fullness (item sorters, storage readouts) and can subtract signals.
- Hopper chains move items in their 'into' direction; a powered hopper is locked (item sorter filters use this).
- Leave 1 block of air or a non-conductive block (glass, slabs) between separate lines so signals don't cross.
- Keep the mechanism compact, hide wiring under floors or behind walls if the build has a look to it, and make
  the player-facing input obvious (a lever or button on the outside, with a sign if helpful).
- Iron farms: ALWAYS call iron_farm(). Golem farms depend on details (sight lines, sleep, golem pathing) that a
  hand-made design almost always gets wrong.
- Storage / item sorters / "auto sorting" chests: ALWAYS call item_sorter(). Never build a sorter from hoppers,
  comparators and torches yourself, because a hand-made one will not work. Pick sensible items for the player's
  request, and put the sorter where the player can reach the input chest (stairs or a walkway up to it).
- Other classic patterns: 2x2 piston door (4 sticky pistons + pulse from both sides), observer clock,
  hopper-clock / comparator clock, zero-tick-free sugar cane / kelp / bamboo farms with observers, minecart
  station with powered + detector rails.
- Design for Java Edition behaviour (quasi-connectivity, update order). Note any manual setup the player must do in
  name(..., description=...). item_sorter needs none, because its filters are pre-filled.
- ALWAYS finish with test_* steps that prove the machine works (item_sorter tests itself, so add tests only for
  your own machines). Test the real purpose: a farm must actually produce items into its chest, a door must open.
"""


def wants_redstone(prompt, previous_code=None):
    if previous_code and re.search(r"\b(dust|repeater|comparator|piston|observer|hopper|lever|item_sorter)\(", previous_code):
        return True
    return bool(REDSTONE_WORDS.search(prompt or ""))


def user_message(prompt, size="medium", palette="auto", previous_code=None, has_image=False,
                 research_sites=None, palette_text=None, redstone=None, version=None, mods_text=None, learned_text=None, base_text=None, terrain_text=None):
    parts = []
    if redstone is None:
        redstone = wants_redstone(prompt, previous_code)
    if base_text:
        parts.append(base_text)
    if terrain_text:
        parts.append(terrain_text)
    if previous_code:
        parts.append(("Here is the current script of changes (it runs on top of the build above):" if base_text else
                      "Here is the current build script:") + "\n```python\n" + previous_code + "\n```\n")
        parts.append("Change request: " + prompt.strip())
    elif base_text:
        parts.append("Change request: " + (prompt.strip() or "Improve this build.") +
                     "\nReply with a one-line title, then ONE ```python block containing only the changes.")
    elif terrain_text:
        parts.append("Build request: " + prompt.strip() + "\nReply with a one-line title, then ONE ```python block containing only "
                     "what you build ON the terrain (and the cuts and fills it needs). The terrain is already there.")
    else:
        parts.append("Build request: " + (prompt.strip() or "Recreate the attached image as a 3D build."))
    if has_image:
        parts.append("Reference image attached: reconstruct it as a real 3D Minecraft structure "
                     "(not flat pixel art, unless it is clearly flat art), matching its colours and shapes.")
    if not previous_code and not base_text and not terrain_text:
        parts.append("Target size: " + size_text(size) + ".")
    pal = palette_text or PALETTES.get(palette)
    if pal and palette != "auto":
        parts.append("Palette: " + pal)
    if version:
        parts.append(f"Target game: Minecraft Java {version}. Only use blocks that exist in that version.")
    if mods_text:
        parts.append(mods_text)
    if learned_text:
        parts.append(learned_text)
    if redstone:
        parts.append(REDSTONE_GUIDE)
    if research_sites:
        parts.append(research_brief(research_sites, editing=bool(previous_code)))
    return "\n\n".join(parts)


def fix_message(error):
    return ("The script failed when it ran:\n```\n" + error + "\n```\n"
            "Fix it and reply with the complete corrected script in one ```python block.")


def test_fix_message(report):
    return ("BlockForge placed your build in a real Minecraft server and ran your test. It did not work:\n\n" + report +
            "\n\nWork out WHY from the results (think about the real game mechanics involved), fix the design (and the test "
            "if the test itself was wrong), and reply with the complete corrected script in one ```python block.")


def test_missing_message():
    return ("This build has redstone or a farm, so it must PROVE it works. Add test_* steps to the script: give it its "
            "inputs (test_put / test_press / test_power), let time pass (test_wait) and check the outcome "
            "(test_expect_items / test_expect_block / test_expect_mob). Reply with the complete script in one ```python block.")


def checks_fix_message(findings):
    """Plain-words list of walking/door/floating problems found by checks.run, grouped by check."""
    from . import checks
    by = {}
    for f in findings:
        by.setdefault(f["check"], []).append(f)
    counts = checks.counts(findings)
    lines = []
    for chk, items in by.items():
        label = checks.CHECK_LABELS.get(chk, chk)
        lines.append(f"{label.capitalize()} ({counts.get(chk, len(items))}):")
        lines += ["- " + f["text"] for f in items]
        if counts.get(chk, len(items)) > len(items):
            lines.append(f"- ...and {counts[chk] - len(items)} more of the same kind")
    lines += checks.advice(findings)
    return ("The build ran, but BlockForge's walk-through check found these problems (coordinates are x, y, z in the build):\n"
            + "\n".join(lines) +
            "\n\nFix these and keep everything else exactly as it is. Reply with the complete corrected script in one ```python block.")


def quality_fix_message(result):
    """Ask for one round of fixes for a plain-looking building: the score, the weakest parts and what to do where."""
    from . import quality
    lines = [f"BlockForge's quality check scores this {'town' if result.get('town') else 'building'} {result['total']}/100; "
             f"it needs {quality.QUALITY_MIN} or more to look like a good build, not a blocky box. Weakest parts:"]
    for k, v, fixes in quality.weakest(result, 3):
        lines.append(f"- {quality.LABELS[k]} {v}/100: " + " ".join(fixes[:2]))
    lines += ["", "Other findings:"] + ["- " + f for f in result.get("findings", [])[:10]]
    return ("\n".join(lines) + "\n\nImprove these parts in place: a big house as a taller central block with a front "
            "gable and stepped lower wings, varied roof heights, no straight wall over 9 blocks; 2+ storeys, a light "
            "wall fill (birch, oak or "
            "stripped wood) in an oak or spruce log frame that sticks out of the walls (no dark oak or deepslate walls "
            "unless the request asks for a dark look), a pitched roof in its own colour (teal, green, red) with an oak "
            "trim, overhang and lower roofs at other heights, big 2 x 2 white-framed windows with sills, planters of soft mixed "
            "plants (azure bluet, oxeye daisy, fern) under only some lower windows, a porch and "
            "balconies, a chimney, a path and a garden. Keep the size and keep the paths, doors and stairs working. Reply "
            "with the complete improved script in one ```python block.")


def redstone_fix_message(problems):
    return ("The build ran, but BlockForge's checker found blocks that can't exist or wouldn't work in vanilla Minecraft:\n- "
            + "\n- ".join(problems) +
            "\nFix them and reply with the complete corrected script in one ```python block.")
