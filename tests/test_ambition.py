"""Tests for Ambition v2 ("How much bigger your asks got"): plain-English ceiling card and guards."""
import os, sys, tempfile, unittest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'skills', 'loopback', 'scripts'))
sys.path.insert(0, SCRIPTS)
import ambition, build_report  # noqa: E402


def _proof(months, wpm, auto, reuse, att=None):
    return {
        'window': [months[0], months[-1]],
        'months': months,
        'metrics': {
            'work_per_message': {'label': 'Steps per message', 'values': dict(zip(months, wpm)), 'label_based': False, 'handcheck': 'n/a'},
            'autonomy': {'label': 'Started by agents', 'values': dict(zip(months, auto)), 'label_based': False, 'handcheck': 'n/a'},
            'reuse': {'label': 'Saved shortcuts', 'values': dict(zip(months, reuse)), 'label_based': False, 'handcheck': 'n/a'},
            'attention': {'label': 'Agent hours per yours', 'values': dict(zip(months, att or [1.5] * len(months))), 'label_based': False, 'handcheck': 'n/a'},
        },
    }


def _agg(episodes=40, kinds=None, via_sys=0):
    return {
        'episodes': episodes,
        'sessions': 25,
        'dates': ['2026-01-05', '2026-10-20'],
        'groups': [],
        'kinds': kinds or {'writing': 20, 'research': 10},
        'via': {'system': via_sys, 'other-session': 0},
        'flow_late': {'looped_back': 0.25},
    }


class AmbitionPlainWordsAndModes(unittest.TestCase):
    def test_chat_first_nondev_gets_plain_stretch_card(self):
        with tempfile.TemporaryDirectory() as d:
            months = ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06']
            pr = _proof(months, [1.5, 1.8, 2.0, 1.7, 2.1, 1.9], [0, 0, 2, 0, 3, 1], [0, 0, 1, 0, 2, 1])
            res = ambition.compute(d, pr, _agg(30, {'writing': 22, 'research': 8}), role='nondev')
            self.assertTrue(res['ready'])
            self.assertFalse(res['moved_ceiling'])
            self.assertEqual(ambition.check(res, {}), [])
            html_out = ambition.section(res, {})
            self.assertIn('How much bigger your asks got', html_out)
            self.assertIn('designer or analyst', html_out)
            self.assertIn('How we counted this', html_out)
            self.assertNotIn('%', ambition.default_card(res)['headline'])

    def test_power_user_gets_ceiling_moved_and_monday_nudge(self):
        with tempfile.TemporaryDirectory() as d:
            months = ['2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07', '2026-08', '2026-09', '2026-10']
            pr = _proof(
                months,
                [4, 8, 12, 18, 24, 30, 40, 55, 70],
                [5, 15, 30, 45, 60, 72, 80, 88, 93],
                [6, 8, 11, 16, 18, 19, 18, 20, 27],
                [2, 3, 5, 6, 8, 10, 12, 15, 18],
            )
            agg = _agg(86, {'feature-build': 16, 'bug-fix': 20, 'writing': 10, 'research': 8, 'design': 5}, via_sys=24)
            res = ambition.compute(d, pr, agg, role='both')
            self.assertTrue(res['ready'])
            self.assertTrue(res['moved_ceiling'])
            self.assertTrue(res['high_auto'])
            self.assertTrue(res['grew_reuse'])
            self.assertEqual(ambition.check(res, {}), [])
            html_out = ambition.section(res, {})
            self.assertIn('check on it every Monday on its own', html_out)
            self.assertIn('data-k="amb1"', html_out)

    def test_high_early_wpm_who_scaled_autonomy_is_not_called_quick_tasks(self):
        with tempfile.TemporaryDirectory() as d:
            months = ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07', '2026-08', '2026-09', '2026-10']
            pr = _proof(
                months,
                [11, 67, 55, 35, 26, 40, 24, 20, 45, 72],
                [11, 0, 62, 64, 27, 62, 79, 86, 86, 93],
                [0, 10, 4, 12, 18, 21, 19, 18, 20, 27],
                [None, None, 6.0, 4.5, 3.2, 5.4, 5.3, 5.4, 10.1, 13.9],
            )
            res = ambition.compute(d, pr, _agg(86, {'feature-build': 16, 'bug-fix': 20, 'writing': 10}), role='both')
            self.assertTrue(res['moved_ceiling'])
            self.assertTrue(res['high_auto'])
            card = ambition.default_card(res)
            self.assertNotIn('quick tasks', card['headline'])
            self.assertIn('finishing much bigger jobs', card['headline'])
            self.assertEqual(ambition.check(res, {}), [])

    def test_snapshot_shows_honest_note_instead_of_fake_trend(self):
        with tempfile.TemporaryDirectory() as d:
            pr = _proof(['2026-10', '2026-11'], [5, 8], [10, 20], [2, 3])
            res = ambition.compute(d, pr, _agg(12), role='dev')
            self.assertFalse(res['ready'])
            html_out = ambition.section(res, {})
            self.assertIn('Not enough history yet', html_out)
            self.assertNotIn('amb-card', html_out)

    def test_custom_narrative_ambition_renders_and_highlights(self):
        with tempfile.TemporaryDirectory() as d:
            months = ['2026-02', '2026-03', '2026-04', '2026-05']
            pr = _proof(months, [3, 6, 12, 20], [5, 20, 50, 75], [2, 5, 12, 18])
            res = ambition.compute(d, pr, _agg(30), role='both')
            narr = {
                'ambition': {
                    'headline': 'You started with small marketing drafts and ended shipping whole products.',
                    'highlight': 'shipping whole products',
                    'started': 'Your biggest finished jobs took a few hours.',
                    'now': 'You finished a 12-day build without babysitting it.',
                    'systemized': 'You turned repeated asks into saved skills.',
                    'waits': 'Older projects still sit until you nudge them.',
                    'try': 'Tell your agent to check one active project every Monday on its own.',
                }
            }
            self.assertEqual(ambition.check(res, narr), [])
            html_out = ambition.section(res, narr)
            self.assertIn('<span class="tape">shipping whole products</span>', html_out)
            self.assertIn('12-day build', html_out)

    def test_guards_refuse_codeish_tokens_and_analyst_jargon(self):
        bad_code = {'ambition': {'try': 'Run collect.py --sample 96 and check exit code.'}}
        errs_code = ambition.check(None, bad_code)
        self.assertTrue(errs_code)
        self.assertTrue(any('G16' in e for e in errs_code))

        bad_jargon = {'ambition': {'started': 'Your Q1 baseline deliverables were not systemized.'}}
        errs_jargon = ambition.check(None, bad_jargon)
        self.assertTrue(errs_jargon)
        self.assertTrue(any('analyst report' in e for e in errs_jargon))

    def test_nav_menu_includes_ambition_section(self):
        import test_report_nav
        out = test_report_nav.build()
        self.assertIn('How your asks grew', out)
        self.assertIn('id="how-much-bigger-your-asks-got"', out)
        self.assertIn('href="#how-much-bigger-your-asks-got"', out)


if __name__ == '__main__':
    unittest.main()
