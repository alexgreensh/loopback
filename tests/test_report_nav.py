"""Alex, 2026-12-20: the report needs a section menu, folded reference blocks, and the person's own site link only
when they set one ("a lot more readable and scrollable"; never hardcode one person's site for every user)."""
import os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'loopback', 'scripts'))
import build_report, report_nav  # noqa: E402

GROUPS = [('intent', 'Intent'), ('context', 'Context'), ('discovery', 'Discovery'),
          ('orchestration', 'Orchestration'), ('steering', 'Steering'), ('verification', 'Verification')]


def fixture():
    habit = {'id': 'T01', 'name': 'Clear intent', 'strict': 0.8, 'system': 0.8, 'enough': True,
             'trend': {'early': 0.7, 'mid': 0.8, 'late': 0.9}}
    groups = [{'id': i, 'name': n, 'tagline': 'what it covers', 'habits': [dict(habit)], 'strict': 0.8, 'system': 0.8,
               'late': 0.9, 'late_system': 0.9, 'late_n': 40, 'early': 0.7, 'early_n': 40} for i, n in GROUPS]
    flow = {'episodes': 120, 'looped_back': 0.4, 'orchestrated': 0.2, 'independent_check': 0.5, 'self_check': 0.6}
    agg = {'episodes': 120, 'sessions': 60, 'span_days': 300, 'snapshot': False, 'groups': groups, 'flow': flow,
           'flow_late': flow, 'periods': {'early': ['2026-01-01', '2026-04-01'], 'mid': ['2026-04-01', '2026-08-01'],
                                          'late': ['2026-08-01', '2026-11-30']}, 'via': {'system': 3, 'other-session': 1}}
    months = [f'2026-{m:02d}' for m in range(1, 12)]
    typed = {'label': 'Messages you typed', 'kind': 'volume', 'values': dict.fromkeys(months, 300), 'better': None, 'unit': '',
             'label_based': False, 'handcheck': 'n/a', 'source': 'session logs'}
    proof = {'window': ['2026-01', '2026-11'], 'months': months, 'metrics': {'typed': typed}, 'notes': []}
    meta = {'tools': ['claude-code'], 'sessions': 60, 'scored_sessions': 60, 'coverage': 'all', 'cloud_in': 0}
    narr = {'role': 'both', 'name': 'Sam', 'headline': 'Your agents now start most of your work.',
            'headline_example': {'text': 'One real task.', 'evidence': []}, 'story': 'A year of agents.',
            'strengths': [], 'recs': []}
    return meta, proof, agg, narr


def build(site=None):
    meta, proof, agg, narr = fixture()
    with tempfile.TemporaryDirectory() as d:
        build_report.WORK_DIR = d
        return build_report.page(meta, proof, agg, narr, {'checked': 15, 'agreed': 13}, 'both', False, False, site)


class ReportNav(unittest.TestCase):
    def test_built_report_has_section_menu_with_every_section(self):
        out = build()
        self.assertIn('class="lb-side"', out)
        self.assertIn('class="lb-drawer"', out)  # phones: top bar with a Sections drawer
        ids = re.findall(r'<h2 id="([^"]+)"', out)
        self.assertIn('how-we-counted', ids)
        self.assertIn('your-next-moves', ids)
        for sid in ids + ['top']:
            self.assertIn(f'href="#{sid}"', out)
        self.assertIn('<main id="top">', out)
        self.assertIn(report_nav.JS[:40], out)

    def test_reference_blocks_are_folded_and_closed(self):
        out = build()
        counted = out[out.index('id="how-we-counted"'):]
        self.assertRegex(counted, r'<details class="fold"><summary>Sources, checks and what was left out</summary><div class="fold-body"><table>')
        self.assertIn('<summary>Why some numbers are missing</summary>', counted)
        self.assertNotIn('<details class="fold" open', out)
        self.assertNotRegex(out, r'</h2>\s*<table>')  # the sources table never sits open under its heading

    def test_site_link_only_when_configured(self):
        self.assertNotIn('class="lb-site', build())
        out = build('https://sam.example.org')
        self.assertEqual(out.count('class="lb-site '), 2)  # sidebar and phone bar
        self.assertIn('href="https://sam.example.org"', out)
        self.assertIn('>sam.example.org<', out)

    def test_site_comes_from_flag_then_narrative_then_meta(self):
        self.assertIsNone(report_nav.site_url(None, {}, {}))
        self.assertEqual(report_nav.site_url(None, {'site': 'sam.example.org'}, {}), 'https://sam.example.org')
        self.assertEqual(report_nav.site_url(None, {}, {'site': 'https://m.example.org'}), 'https://m.example.org')
        self.assertEqual(report_nav.site_url('https://f.example.org', {'site': 'https://n.example.org'}), 'https://f.example.org')

    def test_unsafe_site_is_refused(self):
        for bad in ('javascript:alert(1)', 'https://x.org/"><script>', 'not a site'):
            with self.assertRaises(SystemExit):
                report_nav.site_url(bad)

    def test_no_site_is_hardcoded_in_the_nav_module(self):
        src = open(report_nav.__file__, encoding='utf-8').read()
        self.assertNotIn('alexgreenshpun', src)


    def test_hand_added_metric_without_its_fields_names_the_fix(self):
        meta, proof, agg, narr = fixture()
        proof['metrics']['parallel_all'] = {'label': 'Agents at once', 'kind': 'context', 'values': {}}
        with self.assertRaises(SystemExit) as cm:
            build_report.guards('.', proof, agg, narr, {'checked': 15, 'agreed': 13}, True)
        self.assertIn('parallel_all', str(cm.exception))


if __name__ == '__main__':
    unittest.main()
