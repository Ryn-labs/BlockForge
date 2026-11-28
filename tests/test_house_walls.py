"""The wall check of the house check (house._walls): proven houses and patterns have solid walls, a wall of fences, iron
bars, glass panes or stained glass fails with the right kind, a veranda railing and a glass build that was asked for
do not, the findings name the side, the % and the coordinates, and every caller can pass the request."""
import time
import unittest
from unittest import mock

from tests import _env  # noqa: F401
from blockforge import checks, examples, house, patterns as P, sandbox, selfimprove

SITE = "site(-14, -14, 26, 26, 0)\n"
WALLS = {"see_through_wall", "wrong_glass"}


def framed(extra="", floors=1, storey=5):
    """A 13 x 9 framed house (floor y 0, walls x 0..12, z 0..8), a door in the south wall and a gable roof."""
    top = floors * (storey + 1)
    return (P.framed_house(0, 0, 12, 8, 1, floors=floors, storey=storey) + P.doorway(6, 1, 8, "south")
            + P.gable_roof_trim(0, 0, 12, 8, top + 1) + extra)


NORTH = "fill(1, 1, 0, 11, 4, 0, '{}')\n"                      # the north wall's panels between the corner posts
VERANDA = ("fill(-1, 0, 9, 13, 0, 12, 'spruce_planks')\n"     # a covered deck along the south wall, 1-high railing
           "for x in (-1, 13):\n  fill(x, 1, 12, x, 5, 12, 'oak_log')\n"
           "fill(-1, 6, 9, 13, 6, 12, 'spruce_slab')\n"
           "fill(0, 1, 12, 12, 1, 12, 'oak_fence')\nblock(6, 1, 12, 'air')\n"
           "fill(-1, 1, 9, -1, 1, 11, 'oak_fence')\nfill(13, 1, 9, 13, 1, 11, 'oak_fence')\n")
WINDOWS = (P.window_with_box(2, 2, 8, "south", width=2) + P.window_with_box(9, 2, 8, "south", width=2, planter=False)
           + P.window_with_box(0, 2, 3, "west", width=2) + "".join(f"fill({x}, 2, 0, {x}, 3, 0, 'glass_pane')\n"
                                                                     for x in (3, 9)))
# a 9 x 7 framed house (posts at x 0, 4, 8) with two 3 x 2 windows in the north wall: glass there is fine (a window
# is no wall even when the windows are over 25% of a short wall), fences there are a lattice wall
SMALL = (P.framed_house(0, 0, 8, 6, 1, storey=4) + P.doorway(4, 1, 6, "south") + P.gable_roof_trim(0, 0, 8, 6, 6)
         + "fill(1, 2, 0, 3, 3, 0, '{0}')\nfill(5, 2, 0, 7, 3, 0, '{0}')\n")

# (name, script, request, wall kinds that must be found; empty = no wall finding)
CALIBRATION = [
    ("framed house", SITE + framed(), None, set()),
    ("framed house with framed windows", SITE + framed(WINDOWS), None, set()),
    ("cottage (gable house shell)", SITE + P.gable_roof_house_shell(0, 0, 8, 6, 0, 5), None, set()),
    ("manor_layout", SITE + P.manor_layout(0, 1, 0), None, set()),
    ("manor_layout on stilts", SITE + P.manor_layout(0, 1, 0, stilts=True), None, set()),
    ("veranda with a fence railing", SITE + framed(VERANDA), None, set()),
    ("balcony with a fence railing", SITE + framed(P.balcony(2, 6, 9, "south", length=5, door=True), floors=2), None,
     set()),
    ("bay windows", SITE + framed(P.bay_window(6, 1, 0, "north", width=5, storey=5)), None, set()),
    ("small house, two 3 x 2 glass windows", SITE + SMALL.format("glass_pane"), None, set()),
    ("small house, two 3 x 2 fence lattices", SITE + SMALL.format("dark_oak_fence"), None, {"see_through_wall"}),
    ("1 x 3 glass slit in a stone wall", SITE + framed("fill(1, 1, 0, 11, 4, 0, 'stone_bricks')\nfill(5, 1, 0, 5, 3, 0, 'glass_pane')\n"),
     None, set()),
    ("2 x 3 glass in a stone wall", SITE + framed("fill(1, 1, 0, 11, 4, 0, 'stone_bricks')\nfill(5, 1, 0, 6, 3, 0, 'glass_pane')\n"),
     None, {"see_through_wall"}),
    ("fence walls", SITE + framed(NORTH.format("oak_fence")), None, {"see_through_wall"}),
    ("fence posts with gaps", SITE + framed("".join(f"fill({x}, 1, 0, {x}, 5, 0, 'oak_fence')\n" for x in range(1, 12, 2))),
     None, {"see_through_wall"}),
    ("iron-bar wall", SITE + framed("fill(12, 1, 1, 12, 4, 7, 'iron_bars')\n"), None, {"see_through_wall"}),
    ("wall of glass panes", SITE + framed(NORTH.format("glass_pane")), None, {"see_through_wall"}),
    ("wall of glass blocks", SITE + framed("fill(0, 1, 1, 0, 4, 7, 'glass')\n"), None, {"see_through_wall"}),
    ("wall of cobblestone walls", SITE + framed("fill(0, 1, 1, 0, 5, 7, 'cobblestone_wall')\n"), None,
     {"see_through_wall"}),
    ("wall of leaves", SITE + framed("fill(0, 1, 1, 0, 5, 7, 'oak_leaves[persistent=true]')\n"), None,
     {"see_through_wall"}),
    ("stained-glass wall", SITE + framed(NORTH.format("white_stained_glass_pane")), None, {"wrong_glass"}),
    ("tall stained window 3 wide 3 high", SITE + framed("fill(5, 1, 0, 7, 3, 0, 'blue_stained_glass')\n"), None,
     {"wrong_glass"}),
    ("greenhouse request", SITE + framed(NORTH.format("glass") + "fill(0, 1, 1, 0, 4, 7, 'glass')\n"),
     "a small greenhouse", set()),
    ("modern glass villa", SITE + framed(NORTH.format("glass_pane")), "Modern villa by the lake", set()),
    ("conservatory", SITE + framed(NORTH.format("glass_pane")), "manor with a conservatory", set()),
    ("chapel with stained glass", SITE + framed(NORTH.format("red_stained_glass_pane")), "village chapel", set()),
    ("chapel with fence walls", SITE + framed(NORTH.format("oak_fence")), "village chapel", {"see_through_wall"}),
    ("tea house with fence walls", SITE + framed(NORTH.format("bamboo_fence")), "japanese tea house",
     {"see_through_wall"}),
]


def wall_kinds(blocks, request=None):
    return {f[0] for f in house.findings(blocks, request=request)} & WALLS


class Calibration(unittest.TestCase):
    def test_solid_houses_pass_and_see_through_walls_fail_with_the_right_kind(self):
        for name, code, request, want in CALIBRATION:
            with self.subTest(name):
                got = wall_kinds(sandbox.run_safe(code)[0], request)
                self.assertEqual(got, want, name)

    def test_example_builds_have_solid_walls(self):
        for name in examples.EXAMPLES:
            with self.subTest(name):
                self.assertEqual(wall_kinds(sandbox.run_safe(examples.code(name))[0]), set())

    def test_the_wall_patterns_build_solid_walls(self):
        """Every pattern that builds walls or windows, on a framed house: no wall finding."""
        parts = {
            "window_with_box 2 x 2": P.window_with_box(2, 2, 8, "south", width=2, height=2),
            "window_with_box 3 x 2": P.window_with_box(5, 2, 8, "south", width=3, height=2, planter=False),
            "window": P.window(3, 1, 0, "north", wall="birch_planks") + P.window(9, 1, 0, "north", wall="birch_planks"),
            "bay_window 3": P.bay_window(6, 1, 0, "north", width=3, storey=5),
            "bay_window 5 deep": P.bay_window(6, 1, 0, "north", width=5, depth=2, storey=5),
            "framed_wall": P.framed_wall(0, 4, 0, 4, 1, 5, "west"),
            "porch": P.porch(6, 1, 8, "south", width=5, depth=3),
        }
        for name, code in parts.items():
            with self.subTest(name):
                self.assertEqual(wall_kinds(sandbox.run_safe(SITE + framed(code))[0]), set())


class Requests(unittest.TestCase):
    def test_glass_asked_reads_the_request(self):
        self.assertEqual(house.glass_asked("a big Greenhouse"), "all")
        self.assertEqual(house.glass_asked("glass-roofed conservatory"), "all")
        self.assertEqual(house.glass_asked("MODERN house"), "all")
        self.assertEqual(house.glass_asked("aquarium"), "all")
        self.assertEqual(house.glass_asked("an observatory tower"), "all")
        self.assertEqual(house.glass_asked("gothic cathedral"), "stained")
        self.assertIsNone(house.glass_asked("medieval cottage"))
        self.assertIsNone(house.glass_asked("A small cottage with glass windows on every side"))
        self.assertEqual(house.glass_asked("a house with glass walls"), "all")
        self.assertIsNone(house.glass_asked(None))
        self.assertIsNone(house.glass_asked(""))

    def test_checks_run_takes_the_request_and_defaults_to_checking(self):
        b, _ = sandbox.run_safe(SITE + framed(NORTH.format("glass_pane")))
        self.assertTrue({f["check"] for f in checks.run(b)} & WALLS)
        self.assertFalse({f["check"] for f in checks.run(b, request="greenhouse")} & WALLS)
        self.assertTrue({f["check"] for f in checks.run(b, request="a cottage")} & WALLS)

    def test_assess_passes_its_prompt(self):
        b, _ = sandbox.run_safe(SITE + framed(NORTH.format("glass_pane")))
        self.assertIn("see_through_wall", selfimprove.assess(b, with_quality=False)["by_check"])
        self.assertNotIn("see_through_wall", selfimprove.assess(b, with_quality=False, prompt="greenhouse")["by_check"])


class Words(unittest.TestCase):
    def test_finding_names_the_side_the_percent_the_cells_and_the_fix(self):
        b, _ = sandbox.run_safe(SITE + framed(NORTH.format("oak_fence")))
        f = [x for x in checks.run(b) if x["check"] == "see_through_wall"]
        self.assertEqual(len(f), 1)
        t = f[0]["text"]
        self.assertIn("north side of the building at x 1..11", t)
        self.assertRegex(t, r"\d+% of its \d+ wall cells \(x 1\.\.11, z 0, y 0\.\.6\) are oak_fence")
        self.assertIn("patch 11 wide and 4 high from (1, 1, 0)", t)
        self.assertIn("make the wall from solid blocks - frame posts of logs, panels of planks/plaster/stone - and keep "
                      "glass to windows of 1-2 wide and 2 high", t)
        self.assertIn("window_with_box", t)
        self.assertEqual(f[0]["at"], [1, 1, 0])

    def test_wrong_glass_says_stained_glass_is_for_small_windows_and_gets_the_wall_advice(self):
        b, _ = sandbox.run_safe(SITE + framed(NORTH.format("white_stained_glass_pane")))
        found = checks.run(b)
        f = [x for x in found if x["check"] == "wrong_glass"]
        self.assertEqual(len(f), 1)
        self.assertIn("stained or tinted glass is for small windows", f[0]["text"])
        self.assertIn(checks.WALL_ADVICE, checks.advice(found))
        self.assertIn("wrong glass wall 1", checks.summary(found))
        for p in ("framed_house", "window_with_box", "manor_layout"):
            self.assertIn(p, checks.WALL_ADVICE)
            self.assertTrue(hasattr(P, p), p)

    def test_every_wall_kind_has_a_label_and_a_mistake_type(self):
        from blockforge import mistake_stats
        for k in checks.WALL_CHECKS:
            self.assertIn(k, checks.CHECK_LABELS)
            self.assertEqual(mistake_stats.CHECK_MAP.get(k), "house")

    def test_clean_house_adds_no_wall_advice(self):
        found = checks.run(sandbox.run_safe(SITE + framed(WINDOWS))[0])
        self.assertNotIn(checks.WALL_ADVICE, checks.advice(found))


class Speed(unittest.TestCase):
    def test_the_wall_check_adds_little_to_a_big_house(self):
        """A 60 x 60 house of 7 storeys with a 30-high glass wall: the wall part takes under 0.1 s of the house check
        (the whole check stays under half a second, test_house.Speed), and a build with no see-through block skips it."""
        b, _ = sandbox.run_safe(P.framed_house(0, 0, 59, 59, 1, floors=7, storey=4) + P.doorway(30, 1, 59, "south")
                                + "fill(1, 1, 0, 58, 30, 0, 'glass_pane')\n")
        spent, real = [], house._walls

        def timed(*a, **k):
            t0 = time.perf_counter()
            r = real(*a, **k)
            spent.append(time.perf_counter() - t0)
            return r
        with mock.patch.object(house, "_walls", timed):
            runs = []
            for _ in range(3):
                del spent[:]
                got = house.findings(b)
                runs.append(sum(spent))
        self.assertTrue({f[0] for f in got} & WALLS)
        self.assertLess(min(runs), 0.1)
        B = house._Build(sandbox.run_safe(SITE + framed())[0], None)
        self.assertFalse(B.see)


if __name__ == "__main__":
    unittest.main()
