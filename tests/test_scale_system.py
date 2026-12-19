"""Alex, 2026-12-19: never coach a practice the person's own system already runs; count background agents."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'loopback', 'scripts'))
import scale, scale_personal  # noqa: E402

CHECK = dict(signal='first_time', habit='T23', title='Have agents check each other.')


class SystemPractice(unittest.TestCase):
    def test_low_rate_but_system_runs_it_is_hidden(self):
        by = {'first_time': dict(rung=2)}
        self.assertFalse(scale.already(CHECK, 3, by, {'T23': 0.55}, {'system': {'T23': scale.SYS_PRACTICE - 1}}))
        self.assertTrue(scale.already(CHECK, 3, by, {'T23': 0.55}, {'system': {'T23': scale.SYS_PRACTICE}}))

    def test_system_runs_counts_sessions_and_delegates_once(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'system_gates.json'), 'w') as fh:
                json.dump({'sessions': {'a': {'review': ['07-01T10:00'], 'desc': {}}, 'b': {'done_brief': ['07-01T11:00']}}}, fh)
            with open(os.path.join(d, 'delegate_links.json'), 'w') as fh:
                json.dump({'gates': {'a': [{'kind': 'review'}], 'c': [{'kind': 'self_check'}]}}, fh)
            self.assertEqual(scale_personal.system_runs(d), {'T23': 1, 'T06': 1, 'T25': 1})

    def test_swarm_counts_background_agents(self):
        months = ['2026-09', '2026-10', '2026-11']
        M = {'parallel': {'values': dict.fromkeys(months, 8)}, 'parallel_all': {'values': dict.fromkeys(months, 12)}}
        r = scale._recent(M.get('parallel_all'), months) or scale._recent(M.get('parallel'), months)
        self.assertEqual(r[-1][1], 12)


if __name__ == '__main__':
    unittest.main()
