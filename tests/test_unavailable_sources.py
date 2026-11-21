"""Offline coverage for informational unavailable award sources."""

from __future__ import annotations

import unittest

from awards.unavailable_sources import (
    UNAVAILABLE_AWARD_SOURCES,
    UNAVAILABLE_SOURCE_INFO_INDICATOR,
    UnavailableAwardSourceInfo,
    unavailable_award_sources,
    unavailable_source_status_text,
    unavailable_source_tooltip_rich_text,
)

_EXPECTED_TOOLTIP = (
    'The example award has an incomplete archive.\n'
    'Recent results are still being reviewed.\n'
    '\n'
    'The source will be revisited when\n'
    'a complete archive is available.'
)


class UnavailableAwardSourceInfoModelTests(unittest.TestCase):
    def test_rejects_empty_or_untrimmed_fields(self):
        valid = dict(
            display_name='Example Award',
            status='Archive incomplete',
            tooltip=_EXPECTED_TOOLTIP,
        )
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'display_name': ''})
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'display_name': '  Name'})
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'status': ''})
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'status': ' blocked '})
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'tooltip': ''})
        with self.assertRaises(ValueError):
            UnavailableAwardSourceInfo(**{**valid, 'tooltip': '  hint'})


class UnavailableAwardSourceCollectionTests(unittest.TestCase):
    def test_collection_has_no_unavailable_sources(self):
        self.assertIs(unavailable_award_sources(), UNAVAILABLE_AWARD_SOURCES)
        self.assertEqual(unavailable_award_sources(), ())


class UnavailableSourcePresentationTests(unittest.TestCase):
    def test_status_helper_appends_info_indicator_generically(self):
        self.assertEqual(UNAVAILABLE_SOURCE_INFO_INDICATOR, 'ⓘ')
        self.assertEqual(
            unavailable_source_status_text('Archive incomplete'),
            'Archive incomplete  ⓘ',
        )
        self.assertEqual(
            unavailable_source_status_text('Deferred'),
            'Deferred  ⓘ',
        )

    def test_tooltip_helper_wraps_plain_text_as_multiline_rich_text(self):
        html = unavailable_source_tooltip_rich_text(_EXPECTED_TOOLTIP)
        self.assertTrue(html.startswith('<qt>'))
        self.assertTrue(html.endswith('</qt>'))
        self.assertIn('<br>', html)
        self.assertGreaterEqual(html.count('<br>'), 3)
        self.assertIn('example award', html)
        self.assertIn('incomplete archive', html)
        self.assertIn('still being reviewed', html)
        self.assertIn('revisited', html)
        self.assertNotIn('HTTP', html)
        self.assertNotIn('Cursor', html)
        self.assertNotIn('SG-Captcha', html)
        self.assertNotEqual(html, _EXPECTED_TOOLTIP.replace('\n', ' '))

    def test_tooltip_helper_is_source_neutral_and_escapes_html(self):
        html = unavailable_source_tooltip_rich_text(
            'First line of a hint.\n'
            'Second line of a hint.\n'
            '\n'
            'A later paragraph with <tag> & more.'
        )
        self.assertIn('<qt>', html)
        self.assertIn('<br>', html)
        self.assertIn('First line of a hint.', html)
        self.assertIn('A later paragraph with &lt;tag&gt; &amp; more.', html)
        self.assertNotIn('<tag>', html)


if __name__ == '__main__':
    unittest.main()
