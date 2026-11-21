"""National Book Foundation archive, identity, and reload regressions."""

import copy
import json
import unittest
from unittest.mock import patch

from awards import cache_control
from awards.engine import lookup_awards
from awards.formatter import format_award_result
from awards.qualifier import QualificationDecision
from awards.sources import national_book_awards as nba


class NationalBookAwardsTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(nba, '_records', None))
        self.enterContext(patch.object(nba, '_reload_requested', True))

    def test_engine_returns_official_2026_winner_offline(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('network access')):
            report = lookup_awards(
                'Centroeuropa', 'Vicente Luis Mora & Rahul Bery',
                enabled_source_keys=[nba.SOURCE_KEY],
            )
        self.assertEqual(report.failures, ())
        assessment, = report.assessments
        result = assessment.result
        self.assertEqual(
            format_award_result(result),
            'Winner - 2026 National Book Award - Translated Literature',
        )
        self.assertIs(assessment.qualification.decision, QualificationDecision.QUALIFIES)
        self.assertIsNone(result.rank)
        self.assertEqual(result.work_author, 'Vicente Luis Mora')
        self.assertEqual(result.source_details, ('Translated by Rahul Bery',))
        self.assertEqual(result.source_name, 'National Book Foundation')
        self.assertEqual(result.source_url, 'https://www.nationalbook.org/awards2026/winners/')

    def test_only_exact_title_and_actual_authors_match(self):
        for author in ('Vicente Luis Mora', 'Rahul Bery & Vicente Luis Mora'):
            with self.subTest(author=author):
                self.assertEqual(len(nba.lookup('Centroeuropa', author)), 1)
        for title, author in (
            ('Centroeuropa II', 'Vicente Luis Mora'),
            ('Centroeuropa: Another Work', 'Vicente Luis Mora'),
            ('Centroeuropa', 'Rahul Bery'),
            ('Centroeuropa', 'Vicente Mora'),
            ('Centroeuropa', 'Vicente Luis Mora & Someone Else'),
            ('Centroeuropa', 'Vicente Luis Mora & Rahul Bery & Someone Else'),
            ('James', 'Henry James'),
            ('The Fight of Our Lives: AIDS in America', 'David Levithan'),
            ('Now I Surrender', 'Álvaro Enrigue'),
        ):
            with self.subTest(title=title, author=author):
                self.assertEqual(nba.lookup(title, author), [])

    def test_finalist_qualifies_under_award_policy_without_ordinal(self):
        report = lookup_awards('Ghostroots', '’Pemi Aguda', enabled_source_keys=[nba.SOURCE_KEY])
        finalist, = report.assessments
        self.assertEqual(finalist.result.status, 'Finalist')
        self.assertIsNone(finalist.result.rank)
        self.assertIs(finalist.qualification.decision, QualificationDecision.QUALIFIES)

    def test_archive_covers_each_supported_year_and_category(self):
        records = nba._parse_archive(json.loads(nba._read_archive()))
        self.assertEqual(len(records), 225)
        self.assertEqual({record.result.award_year for record in records}, set(range(2018, 2027)))
        self.assertEqual({record.result.category for record in records}, set(nba.CATEGORIES))
        self.assertEqual(nba.lookup('The Emissary', 'Yoko Tawada')[0].status, 'Winner')
        self.assertFalse(nba.lookup('The Emissary', 'Margaret Mitsutani'))

    def test_stale_finalist_and_duplicate_winner_collapse_to_winner(self):
        for stale_first in (True, False):
            archive = json.loads(nba._read_archive())
            slate = archive['slates'][-2]
            winner = slate['records'][0]
            stale = {
                **winner, 'status': 'Finalist',
                'source_url': 'https://www.nationalbook.org/2026-national-book-award-finalists-announced/',
            }
            slate['records'].insert(0 if stale_first else len(slate['records']), stale)
            slate['records'].append(copy.deepcopy(winner))
            with patch.object(nba, '_read_archive', return_value=json.dumps(archive)):
                nba._reset_runtime_state()
                result, = nba.lookup('Centroeuropa', 'Vicente Luis Mora & Rahul Bery')
            self.assertEqual(result.status, 'Winner')
            self.assertEqual(result.source_url, winner['source_url'])

    def test_invalid_archive_cannot_replace_last_known_good(self):
        good = nba.lookup('Centroeuropa', 'Vicente Luis Mora')
        last_good_archive = nba._records
        for problem in ('missing work', 'missing annual slate', 'missing source URL', 'no winner'):
            with self.subTest(problem=problem):
                archive = json.loads(nba._read_archive())
                slates = archive['slates']
                if problem == 'missing work':
                    slates[0]['records'].pop()
                elif problem == 'missing annual slate':
                    slates.pop()
                elif problem == 'missing source URL':
                    del slates[0]['source_url']
                else:
                    slates[-2]['records'][0]['status'] = 'Finalist'
                with patch.object(nba, '_read_archive', return_value=json.dumps(archive)):
                    self.assertTrue(cache_control.refresh_award_source_cache(nba.SOURCE_KEY))
                    self.assertEqual(nba.lookup('Centroeuropa', 'Vicente Luis Mora'), good)
                    self.assertIs(nba._records, last_good_archive)

    def test_corrupt_or_unreadable_archive_uses_warm_cache(self):
        good = nba.lookup('Centroeuropa', 'Vicente Luis Mora')
        for failure in (dict(side_effect=OSError('missing ZIP member')), dict(return_value=b'{')):
            with patch.object(nba, '_read_archive', **failure) as read:
                nba._reset_runtime_state()
                self.assertEqual(nba.lookup('Centroeuropa', 'Vicente Luis Mora'), good)
                read.assert_called_once_with()

    def test_cold_cache_failure_is_reported_and_can_recover(self):
        with patch.object(nba, 'get_resources', return_value=None, create=True):
            report = lookup_awards('Centroeuropa', 'Vicente Luis Mora',
                                   enabled_source_keys=[nba.SOURCE_KEY])
        self.assertEqual(report.assessments, ())
        failure, = report.failures
        self.assertEqual(failure.source_name, 'National Book Awards')
        self.assertEqual(failure.error_type, 'NationalBookAwardsSourceError')
        self.assertEqual(len(nba.lookup('Centroeuropa', 'Vicente Luis Mora')), 1)
