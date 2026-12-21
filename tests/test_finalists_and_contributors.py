"""Offline regressions for the annual SFWA directory and Nobel credits."""
import unittest
from unittest.mock import patch

from awards.formatter import format_award_result
from awards.sources import nebula, nobel


class ContributorTests(unittest.TestCase):
    def lookup(self, credit):
        prize = nobel._LiteraturePrize(2026, 'received',
            'https://www.nobelprize.org/prizes/literature/2026/carson/facts/', None, 'Test')
        author = nobel._Laureate('1067', 'Anne Carson', ('Anne Carson',), prize)
        with patch.object(nobel, '_get_laureates', return_value=(author,)):
            return nobel.lookup('If Not, Winter: Fragments of Sappho', credit)

    def test_personal_honor_requires_confirmation(self):
        for credit, role in [('Sappho / Anne Carson [trans.]', 'Translator'),
                             ('Sappho & Anne Carson (Translator)', 'Translator'),
                             ('Anne Carson [ed.]', 'Editor')]:
            with self.subTest(credit=credit):
                result, = self.lookup(credit)
                self.assertTrue(result.identity_confirmation_required)
                self.assertFalse(result.is_specifically_cited_work)
                self.assertEqual(result.identity_kind, 'author')
                for template in ('<category>', '<award>'):
                    self.assertEqual(format_award_result(result, template).count(
                        f'[{role}: Anne Carson]'), 1)

    def test_duplicate_keeps_role(self):
        result, = self.lookup('Anne Carson & Anne Carson (editor)')
        self.assertEqual(result.contributor_role, 'Editor')

    def test_regular_credit_and_partial_names(self):
        result, = self.lookup('Anne Carson')
        self.assertIsNone(result.contributor_role)
        self.assertFalse(result.identity_confirmation_required)
        self.assertEqual(self.lookup('Sappho / Carson [trans.]'), [])
        self.assertEqual(list(nobel._contributors('A && B')), [('A & B', None)])


PAGE = """
<main id="finalists-main-stage"><h1>1965 Nebula Award Finalists</h1>
<section class="finalist-category-cluster"><h2 class="finalist-cluster-title">Novel</h2>
<div class="finalist-entry-row is-winner-row">
<a class="winner-badge" href="/nebulas/winners/?yr=1965">★ Winner</a>
<a class="work-title-link" href="/nebulas/works/?work=dune">Dune</a>
<a href="?author=herbert">Frank Herbert</a>
<a href="/nebulas/publishers/?publisher=test">Publisher</a></div>
<div class="finalist-entry-row"><div>
<a class="work-title-link" href="/nebulas/works/?work=test">A &amp; B</a>
<a href="?author=a">First</a><a href="?author=b">Second</a></div></div>
</section></main>
"""


class FinalistTests(unittest.TestCase):
    def test_winner_and_shared_credit(self):
        winner, other = nebula._parse_finalists(PAGE, 1965)
        self.assertEqual((winner.status, winner.work_author), ('Winner', 'Frank Herbert'))
        self.assertEqual((other.status, other.work_title, other.work_author),
                         ('Finalist', 'A & B', 'First and Second'))

    def test_invalid_cycle_or_badge(self):
        for page in ('', PAGE[:-10], PAGE.replace('1965 Nebula', '1966 Nebula'),
                     PAGE.replace('is-winner-row', ''), PAGE.replace('yr=1965', 'yr=1966'),
                     PAGE.replace('Frank Herbert', '')):
            with self.assertRaises(nebula.NebulaSourceError):
                nebula._parse_finalists(page, 1965)

    def test_failed_refresh_keeps_saved_data(self):
        saved = {'best-novel': tuple(nebula._parse_finalists(PAGE, 1965))}
        with patch.object(nebula, '_ram_records_by_category', return_value=None), \
                patch.object(nebula, '_load_persistent_archive', return_value=(saved, {})), \
                patch.object(nebula.cache, 'cache_is_fresh', return_value=False), \
                patch.object(nebula.cache, 'try_claim_stale_refresh', return_value=True), \
                patch.object(nebula.cache, 'note_failure'), \
                patch.object(nebula, '_load_live_archive', side_effect=nebula.NebulaSourceError('bad')), \
                patch.object(nebula, '_install_ram_records'), \
                patch.object(nebula, '_save_persistent_archive') as save:
            self.assertEqual(nebula._get_archive_records(), saved)
            save.assert_not_called()
