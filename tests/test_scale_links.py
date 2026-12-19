"""Tests for delegate-session credit, model adoption, personal-only moves and cutoff sensitivity. Standard library only:
    python3 -m unittest discover -s tests
"""
import json, os, re, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'loopback', 'scripts'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import delegate_links as dl, model_adoption, scale, scale_moves, scale_sensitivity, system_gates  # noqa: E402
from test_scale import ALEX, CHAT, res_from  # noqa: E402

BRIEF = ('You are the reviewer for this change. Read the diff in the working tree and list every bug you find, worst first. '
         'Check the error handling, the file locking and the retry logic. Do not edit anything. Report findings only, with file and line.')


def parent(pid, start='2026-07-01T10:00:00', end='2026-07-01T12:00:00', cwd='/w/proj/a/b/c'):
    return {'id': pid, 'start': start, 'end': end, 'cwd': cwd}


def delegate(did, brief=BRIEF, start='2026-07-01T10:30:00', cwd='/w/proj/a/b/c'):
    return {'id': did, 'tool': 'codex', 'start': start, 'typed': [(start, brief)], 'cwd': cwd}


DID = '0a1b2c3d-1111-2222-3333-444455556666'


class LinksDelegatesToTheirParent(unittest.TestCase):
    def test_exact_id_next_to_launch_command(self):
        ev = [('2026-07-01T10:29:50', 'cmd', 'codex exec "do the thing"', dl.norm('codex exec "do the thing"'))]
        L = dl.link({DID: delegate(DID, brief='short')}, {'p': parent('p')}, {'p': (ev, {}, {DID: '2026-07-01T10:31:00'})})
        self.assertEqual((L[DID]['method'], L[DID]['conf'], L[DID]['parent']), ('id', 0.97, 'p'))

    def test_late_id_mention_is_not_an_id_link(self):
        # a debugging session that greps logs two hours later mentions the id too; that is not who launched it
        ev = [('2026-07-01T10:29:50', 'cmd', 'ls', 'ls')]
        L = dl.link({DID: delegate(DID, brief='short')}, {'p': parent('p')}, {'p': (ev, {}, {DID: '2026-07-01T12:30:00'})})
        self.assertNotIn(DID, L)

    def test_brief_text_in_parent_command(self):
        cmd = f"outsourcerer.sh run -- '{BRIEF}'"
        L = dl.link({DID: delegate(DID)}, {'p': parent('p')}, {'p': ([('2026-07-01T10:29:00', 'cmd', cmd, dl.norm(cmd))], {}, {})})
        self.assertEqual((L[DID]['method'], L[DID]['conf']), ('brief', 0.9))
        self.assertGreaterEqual(L[DID]['conf'], dl.CREDIT)

    def test_two_parents_that_fit_equally_are_not_credited(self):
        cmd = f"outsourcerer.sh run -- '{BRIEF}'"
        ev = [('2026-07-01T10:29:00', 'cmd', cmd, dl.norm(cmd))]
        L = dl.link({DID: delegate(DID)}, {'p': parent('p'), 'q': parent('q')}, {'p': (ev, {}, {}), 'q': (list(ev), {}, {})})
        self.assertEqual(L[DID]['conf'], 0.6); self.assertLess(L[DID]['conf'], dl.CREDIT)

    def test_time_and_folder_alone_is_never_credited(self):
        ev = [('2026-07-01T10:29:30', 'cmd', 'codex exec -', 'codex exec')]
        L = dl.link({DID: delegate(DID, brief='Something unrelated to any parent text at all, long enough to chunk into passages.')},
                    {'p': parent('p')}, {'p': (ev, {}, {})})
        self.assertEqual(L[DID]['method'], 'time'); self.assertLess(L[DID]['conf'], dl.CREDIT)


class ClassifiesBriefsByTheirRole(unittest.TestCase):
    def test_reviewer_role_in_the_opening(self):
        self.assertIn('review', dl.classify(BRIEF))

    def test_review_word_deep_in_a_build_brief_is_not_a_reviewer(self):
        b = 'Build the export feature. ' + 'Add the new screen and wire the buttons to the store. ' * 15 + 'Then review the output with the user.'
        self.assertNotIn('review', dl.classify(b))

    def test_one_line_test_prompt_counts_as_nothing(self):
        self.assertEqual(dl.classify('review the proposal deck and tell me if it is good'), [])

    def test_implementer_fixing_review_findings_is_not_a_reviewer(self):
        b = 'You are the implementer. A review gauntlet found these problems; fix each one. ' + 'Details follow. ' * 20
        self.assertNotIn('review', dl.classify(b))

    def test_done_section_and_self_check(self):
        b = BRIEF.replace('You are the reviewer for this change.', 'Fix the parser.') + '\nDone when: all tests pass.\nRun the test suite before you report.'
        self.assertEqual(set(dl.classify(b)) & {'done_brief', 'self_check'}, {'done_brief', 'self_check'})


class DelegateGatesCountForTheParentAsk(unittest.TestCase):
    def test_reviewer_in_another_tool_flips_a_miss_labelled_by_your_system(self):
        d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
        try:
            os.makedirs(os.path.join(d, 'packets'))
            with open(os.path.join(d, 'packets', 'batch-01.md'), 'w') as fh: fh.write('=== SESSION claude-code:s1 start x\n[07-01T10:00] PERSON: fix it\n')
            with open(os.path.join(d, 'delegate_links.json'), 'w') as fh: json.dump({'gates': {'s1': [{'kind': 'review', 'ts': '07-01T10:30', 'tool': 'codex', 'conf': 0.9}]}}, fh)
            eps = [{'ep': 's1-1', 's': 's1', 'turns': 1, 't': {'T23': {'d': 'missed', 'why': 'no check'}}}]
            changed = system_gates.apply(d, eps)
            r = eps[0]['t']['T23']
            self.assertEqual((r['d'], r['via'], r['sys_gate']), ('applied', 'system', 'delegate:review'))
            self.assertIn('done by your system', r['why'])
            self.assertEqual(changed, {'T23': 1, 'from_delegates': 1})
        finally:
            shutil.rmtree(d)

    def test_gate_days_after_a_long_episode_starts_is_not_its_check(self):
        self.assertFalse(system_gates.near('11-08T20:52', ('11-06T19:33', '11-06T19:33')))
        self.assertTrue(system_gates.near('11-06T20:04', ('11-06T19:33', None)))
        self.assertTrue(system_gates.near('11-06T20:04', None))


class ModelAdoption(unittest.TestCase):
    def test_launch_dates_from_table_and_from_id_suffix(self):
        self.assertEqual(model_adoption.released('claude-opus-5'), '2026-07-24')
        self.assertEqual(model_adoption.released('gpt-5-2025-08-07'), '2025-08-07')

    def test_unmeasured_model_speed_shows_no_model_move(self):
        mv = ' '.join(m['title'] for m in scale.moves(res_from(ALEX)))
        self.assertNotIn('new model', mv)

    def test_fast_adopter_is_not_told_to_try_new_models(self):
        mv = ' '.join(m['title'] for m in scale.moves(res_from({**ALEX, 'model_lag': 0})))
        self.assertNotIn('Try each new model', mv)

    def test_slow_adopter_is_told(self):
        res = res_from({**ALEX, 'model_lag': 45})
        self.assertIn('Try each new model the week it ships, on a few real tasks you have done before, and switch when it wins.',
                      [m['title'] for m in scale.moves(res, n=9)])

    def test_no_early_access_move_since_logs_cannot_show_it(self):
        for v in (0, 20, 45):
            self.assertFalse(any('early tester' in m['title'] or 'before it launches' in m['title'] for m in scale.moves(res_from({**ALEX, 'model_lag': v}), n=9)))

    def test_four_digit_suffix_has_no_year_so_stays_unknown(self):
        self.assertIsNone(model_adoption.released('o3-0416', '2026-05-01T00:00:00'))
        self.assertEqual(model_adoption.family('gpt-5.1-codex-max'), 'gpt-5.1-codex-max')


class MovesStayPersonal(unittest.TestCase):
    TEAM = re.compile(r'\b(team|teach|hire|colleague|coworker|employee|company|staff|manager|someone|other people)\b', re.I)

    def test_no_move_needs_anyone_else(self):
        for bank in scale_moves.BANK:
            for m in bank:
                text = f"{m['title']} {m['frees']} {m.get('done', '')}"
                bad = self.TEAM.findall(text.replace('team of about ten agents', 'group of agents'))
                self.assertFalse(bad, f'"{m["title"]}" reaches beyond the person: {bad}')

    def test_team_of_agents_move_hidden_once_teams_are_routine(self):
        res = {**res_from({**ALEX, 'swarm': 3}), 'personal': {'team': True}}
        self.assertFalse(any('team of about ten agents' in m['title'] for m in scale.moves(res, n=9)))

    def test_steered_job_named_from_their_data(self):
        m = next(m for m in scale_moves.BANK[4] if m.get('detail') == 'steered')
        res = {'personal': {'steered': {'words': 'building new features', 'msgs_per_task': 9.7, 'share': 27}}}
        self.assertIn('building new features', scale.detail(m, res))
        self.assertEqual(scale.detail(m, {'personal': {}}), '')


class CutoffsAreStable(unittest.TestCase):
    def check(self, values):
        res = res_from(values)
        rows = scale_sensitivity.run(res)
        self.assertGreater(len(rows), 15)
        self.assertTrue(all(r[2] == rows[0][2] for r in rows), [(r[0], r[1]) for r in rows if r[2] != rows[0][2]])
        same = sum(set(r[3]) == set(rows[0][3]) for r in rows)
        self.assertGreaterEqual(same / len(rows), 0.8)

    def test_power_user_step_holds_within_ten_points(self):
        self.check({**ALEX, 'model_lag': 0})

    def test_chat_user_step_holds_within_ten_points(self):
        self.check(CHAT)


if __name__ == '__main__':
    unittest.main()
