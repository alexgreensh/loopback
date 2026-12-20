"""Alex, 2026-12-20: the scale section shows Elad Gil's curve with the person's own stretch highlighted, so a 99%
user sees themselves on the flat start near the straight line and a top 0.1% user sees themselves high up.
    python3 -m unittest discover -s tests
"""
import os, re, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'loopback', 'scripts'))
import scale, scale_curve as C  # noqa: E402
from test_scale import res_from, ALEX, CHAT  # noqa: E402


def placed(lo, hi): return {'placed': True, 'low': lo, 'high': hi, 'point': lo, 'signals': [], 'missing': []}


class Segment(unittest.TestCase):
    def test_99_percent_sits_on_the_flat_start_near_the_straight_line(self):
        t0, t1 = C.segment(placed(0, 0))
        self.assertLess(t1, C.diverge_t())  # before the curve pulls away from the line
        for t in (t0, t1):
            x, y = C.point(t)
            self.assertLess(abs(y - C.line_y(x)), 25)  # close to the dashed 99% line

    def test_top_1_percent_starts_where_the_curve_pulls_away(self):
        t0, t1 = C.segment(placed(2, 2))
        self.assertAlmostEqual(t0, C.diverge_t(), delta=0.08)
        x, y = C.point(t1)
        self.assertLess(y, C.line_y(x))  # above the straight line

    def test_half_to_tenth_percent_sits_high_on_the_steep_part(self):
        t0, t1 = C.segment(placed(3, 4))
        self.assertEqual((t0, t1), (C.BANDS[3][0], C.BANDS[4][1]))
        self.assertLess(C.point(t1)[1], 140)  # near the top of the frame
        self.assertLess(t1, C.LAB_T)  # never at the lab tip

    def test_higher_placement_is_always_higher_on_the_curve(self):
        ys = [C.point(sum(C.segment(placed(r, r))) / 2)[1] for r in range(5)]
        self.assertEqual(ys, sorted(ys, reverse=True))

    def test_not_placed_gives_no_segment(self):
        for res in (None, {}, {'placed': False}, {'placed': True, 'low': None, 'high': 2}):
            self.assertIsNone(C.segment(res))


class Svg(unittest.TestCase):
    def test_svg_has_role_label_title_and_the_name(self):
        s = C.svg(placed(3, 4), 'Alex')
        self.assertIn('role="img"', s)
        label = re.search(r'aria-label="([^"]+)"', s).group(1)
        self.assertIn('top 0.5% to top 0.1%', label)
        self.assertIn('high on the steep part', label)
        self.assertIn('<title>', s)
        self.assertIn('>Alex<', s)

    def test_no_name_says_you(self):
        s = C.svg(placed(0, 0))
        self.assertIn('>You<', s)
        self.assertIn('Your place', s)
        self.assertIn('flat start', s)

    def test_name_is_escaped(self):
        self.assertNotIn('<b>', C.svg(placed(1, 1), '<b>x'))

    def test_uses_report_tokens_not_fixed_colours(self):
        self.assertIn('var(--tape)', C.CSS)
        self.assertNotRegex(C.svg(placed(2, 3)), r'(fill|stroke)="#')

    def test_missing_placement_omits_the_curve(self):
        self.assertEqual(C.figure({'placed': False}), '')
        self.assertEqual(C.figure(None), '')


class InSection(unittest.TestCase):
    def test_section_puts_the_curve_above_the_ladder(self):
        out = scale.section(res_from(ALEX), {'name': 'Alex'})
        self.assertIn('class="sc-curve"', out)
        self.assertLess(out.index('<figure class="sc-curve"'), out.index('<div class="sc-lad"'))

    def test_chat_user_section_also_gets_a_curve(self):
        self.assertIn('class="sc-curve"', scale.section(res_from(CHAT)))

    def test_unplaced_section_has_no_curve_and_does_not_crash(self):
        out = scale.section({'signals': [], 'missing': [], 'placed': False})
        self.assertNotIn('sc-curve', out)


if __name__ == '__main__':
    unittest.main()
