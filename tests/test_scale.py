"""Tests for the Elad Gil scale section (skills/loopback/scripts/scale.py). Standard library only:
    python3 -m unittest discover -s tests
"""
import itertools, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'loopback', 'scripts'))
import scale, scale_moves  # noqa: E402


def res_from(values):
    """A placement built from raw signal values, the way compute() builds one."""
    sigs = [scale._sig(k, v, str(v)) for k, v in values.items()]
    for s in sigs:
        others = sorted(x['rung'] for x in sigs if x is not s)
        s['counted'] = min(s['rung'], (others[(len(others) - 1) // 2] if others else s['rung']) + 1)
    rs = sorted(s['counted'] for s in sigs); n = len(rs)
    return {'signals': sigs, 'missing': [], 'placed': True, 'point': rs[(n - 1) // 2], 'low': rs[0], 'high': rs[-1]}


ALEX = {'growth': 6.1, 'first_time': 50.3, 'agentic': 76.9, 'attention': 14.7, 'habits': 83.9, 'agent_started': 91.1, 'swarm': 8}
CHAT = {'first_time': 64, 'agentic': 0.9, 'attention': 0.6, 'habits': 44, 'agent_started': 1, 'swarm': 1}


class NeverAskForWhatTheyAlreadyDo(unittest.TestCase):
    def assert_no_done_moves(self, res):
        by = {s['id']: s for s in res['signals']}
        for m in scale.moves(res):
            r = next(i for i, bank in enumerate(scale_moves.BANK) if m in bank)
            target = min(r + 1, 4)
            s = by.get(m['signal'])
            self.assertFalse(s and s['rung'] >= target, f'"{m["title"]}" asks for {m["signal"]}, already at step {s and s["rung"]}')
            for k, v in (m.get('skip') or {}).items():
                self.assertFalse(by.get(k) and by[k]['rung'] >= v, f'"{m["title"]}" asked although {k} shows it is done')

    def test_high_agent_started_gets_no_orchestrator_or_schedule_move(self):
        res = res_from(ALEX)
        titles = ' '.join(m['title'] for m in scale.moves(res)).lower()
        self.assertNotIn('orchestrator', titles)
        self.assertNotIn('schedule start', titles)
        self.assert_no_done_moves(res)

    def test_orchestrator_move_hidden_whenever_agent_started_over_70(self):
        for point_vals in ({**CHAT, 'agent_started': 92}, {**ALEX, 'swarm': 3, 'attention': 5, 'growth': 3.2, 'agentic': 12}):
            res = res_from(point_vals)
            self.assertFalse(any('orchestrator' in m['title'].lower() for m in scale.moves(res)), point_vals)

    def test_rule_holds_across_a_grid_of_people(self):
        grid = {'first_time': (20, 40, 70), 'agentic': (0.5, 15, 90), 'attention': (0.5, 6, 30), 'habits': (40, 70, 90),
                'agent_started': (0, 50, 95), 'swarm': (1, 5, 12)}
        keys = list(grid)
        for combo in itertools.product(*grid.values()):
            self.assert_no_done_moves(res_from(dict(zip(keys, combo))))


class NeverAskForWhatTheirSystemAlreadyDoes(unittest.TestCase):
    def test_review_move_hidden_when_reviews_already_run(self):
        res = res_from(ALEX); res['habits'] = {'T23': 0.65, 'T05': 0.87, 'T26': 1.0, 'T06': 0.46}
        titles = ' '.join(m['title'] for m in scale.moves(res)).lower()
        self.assertNotIn('check each other', titles)
        self.assertNotIn('when to stop', titles)
        self.assertNotIn('known good answers', titles)
        for m in scale.moves(res):
            self.assertLess(res['habits'].get(m.get('habit'), 0), scale.DONE_HABIT, m['title'])

    def test_review_move_shown_when_reviews_are_rare(self):
        res = res_from(ALEX); res['habits'] = {'T23': 0.2}
        self.assertTrue(any(m.get('habit') == 'T23' for m in scale.moves(res)))


class SystemGatesCount(unittest.TestCase):
    def test_review_agent_inside_episode_flips_a_miss(self):
        import json, shutil, tempfile, system_gates
        d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
        try:
            os.makedirs(os.path.join(d, 'packets'))
            open(os.path.join(d, 'packets', 'batch-01.md'), 'w').write(
                '=== SESSION claude-code:s1 start x\n[07-01T10:00] PERSON: fix it\n[07-01T11:00] PERSON: now the docs\n')
            json.dump({'sessions': {'s1': {'review': ['07-01T10:30'], 'done_gate': ['07-01T12:00']}}}, open(os.path.join(d, 'system_gates.json'), 'w'))
            eps = [{'ep': 's1-1', 's': 's1', 'turns': 1, 't': {'T23': {'d': 'missed', 'why': 'no check'}, 'T06': {'d': 'missed'}}},
                   {'ep': 's1-2', 's': 's1', 'turns': 1, 't': {'T23': {'d': 'missed', 'why': 'no check'}, 'T06': {'d': 'missed'}}}]
            changed = system_gates.apply(d, eps)
            self.assertEqual(eps[0]['t']['T23']['d'], 'applied'); self.assertEqual(eps[0]['t']['T23']['via'], 'system')
            self.assertEqual(eps[0]['t']['T06']['d'], 'missed')   # the done-gate ran in episode 2, not 1
            self.assertEqual(eps[1]['t']['T23']['d'], 'missed')   # the review ran in episode 1, not 2
            self.assertEqual(eps[1]['t']['T06']['d'], 'applied')
            self.assertEqual(changed, {'T23': 1, 'T06': 1})
        finally:
            shutil.rmtree(d)


class NinetyNinePercentPath(unittest.TestCase):
    def test_chat_user_is_placed_and_gets_starter_moves(self):
        res = res_from(CHAT)
        self.assertEqual(res['point'], 0)
        mv = scale.moves(res)
        self.assertTrue(3 <= len(mv) <= 4)
        self.assertTrue(all(m in scale_moves.BANK[0] + scale_moves.BANK[1] for m in mv))

    def test_one_high_signal_cannot_lift_a_chat_user(self):
        res = res_from({**CHAT, 'first_time': 99, 'agent_started': 99})
        self.assertEqual(res['point'], 0)


class PlainWords(unittest.TestCase):
    def test_bank_passes_plain_language_guard(self):
        self.assertEqual(scale.check({'placed': False}, {}), [])

    def test_codeish_moves_are_refused(self):
        narr = {'scale_moves': [{'signal': 'swarm', 'title': 'Run with --parallel 10', 'frees': 'see config.json', 'done': 'exit code 0', 'evidence': []}]}
        self.assertEqual(len([e for e in scale.check({'placed': False}, narr) if 'G16' in e]), 3)

    def test_rank_outside_range_is_refused(self):
        res = res_from(CHAT)
        self.assertTrue(any('G15' in e for e in scale.check(res, {'headline': 'You are in the top 1%.'})))
        self.assertTrue(any('G15' in e for e in scale.check(res, {'headline': 'Top 0.0001% material.'})))


if __name__ == '__main__':
    unittest.main()
