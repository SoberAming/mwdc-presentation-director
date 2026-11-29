#!/usr/bin/env python3
"""Offline regressions for the Wikimedia candidates and official-source handoff."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'asset-engine'))
from asset_router import route
from web_image_research import research


REQUEST = {
    'id': 'chapter-photo', 'role': 'generic_photo',
    'external_allowed': True, 'web_search_allowed': True,
    'web_research': {
        'queries': ['数控机床', 'CNC milling'],
        'fit': {'crop': 'cover', 'aspect_ratio': '16:9', 'min_width': 1600, 'min_height': 1000},
    },
}
PAGE_URL = 'https://commons.wikimedia.org/wiki/File:Synthetic_machine.jpg'
ORIGINAL_URL = 'https://upload.wikimedia.org/example/Synthetic_machine.jpg'
PAYLOAD = {'query': {'pages': [{
    'title': 'File:Synthetic machine.jpg', 'index': 1,
    'imageinfo': [{
        'url': ORIGINAL_URL, 'descriptionurl': PAGE_URL, 'mime': 'image/jpeg',
        'width': 1600, 'height': 1200,
        'extmetadata': {
            'Artist': {'value': '<span>Mira &amp; Lee</span><script>ignore this</script>'},
            'Credit': {'value': '<a href="https://example.org/origin">Archive</a>'},
            'LicenseShortName': {'value': 'CC BY 4.0'},
            'LicenseUrl': {'value': 'https://creativecommons.org/licenses/by/4.0/'},
        },
    }],
}]}}


class WebResearchTests(unittest.TestCase):
    def test_candidate_metadata_and_effective_crop(self):
        fetch = Mock(return_value=PAYLOAD)
        result = research(REQUEST, fetch=fetch)
        self.assertEqual(result['status'], 'candidates_found')
        self.assertEqual(result['rights_status'], 'not_reviewed')
        self.assertEqual(len(result['candidates']), 1)
        candidate = result['candidates'][0]
        self.assertEqual(candidate['source_url'], PAGE_URL)
        self.assertEqual(candidate['original_url'], ORIGINAL_URL)
        self.assertEqual(candidate['author'], 'Mira & Lee')
        self.assertEqual(candidate['credit_source_links'], ['https://example.org/origin'])
        self.assertEqual(candidate['license_label'], 'CC BY 4.0')
        self.assertEqual(candidate['width'], 1600)
        self.assertEqual(candidate['height'], 1200)
        self.assertEqual(candidate['usable_height'], 900)
        self.assertEqual(candidate['pixel_fit'], 'below_minimum')
        self.assertEqual(candidate['status'], 'pending_review')
        self.assertEqual([call.args[0] for call in fetch.call_args_list], ['数控机床', 'CNC milling'])

    def test_policy_holds_before_queries_leave(self):
        for flags in ({'web_search_allowed': False}, {'external_allowed': False},
                      {'contains_private': True}, {'allow_stock': False}):
            with self.subTest(flags=flags):
                fetch = Mock()
                result = research({**REQUEST, **flags}, fetch=fetch)
                self.assertEqual(result['status'], 'blocked')
                self.assertNotIn('fallback', result)
                self.assertNotIn('数控机床', str(result))
                fetch.assert_not_called()

    def test_official_search_never_uses_commons_or_grants_existing_approval(self):
        fetch = Mock()
        caps = {'capabilities': {'web_search': {'state': 'available'}}}
        for role in ('evidence', 'logo'):
            with self.subTest(role=role):
                request = {**REQUEST, 'role': role, 'allow_stock': False, 'web_research': {
                    'queries': ['Public press photo'], 'official_domains': ['nasa.gov'],
                }}
                result = research(request, fetch=fetch)
                self.assertEqual(result['status'], 'official_source_review')
                self.assertEqual(result['candidates'], [])
                self.assertEqual(result['fallback']['host_queries'], ['Public press photo site:nasa.gov'])
                self.assertIsNone(route(request, caps)['selected'])
                approved = {**request, 'approved_existing': True, 'existing_asset_id': 'approved-local-original'}
                self.assertEqual(route(approved, caps)['selected'], 'existing')
        fetch.assert_not_called()

    def test_no_results_provider_error_and_host_only_include_fallback(self):
        denied = HTTPError('https://commons.wikimedia.org/w/api.php', 403, 'forbidden', None, None)
        fetches = (
            ('no_results', Mock(return_value={'batchcomplete': True}), False),
            ('provider_unavailable', Mock(side_effect=denied), False),
            ('provider_unavailable', Mock(side_effect=TimeoutError), False),
            ('host_search_required', Mock(), True),
        )
        for expected, fetch, host_only in fetches:
            with self.subTest(expected=expected, host_only=host_only):
                result = research(REQUEST, fetch=fetch, host_only=host_only)
                self.assertEqual(result['status'], expected)
                self.assertEqual(result['candidates'], [])
                fallback_url = result['fallback']['direct_links'][0]
                self.assertEqual(parse_qs(urlsplit(fallback_url).query)['search'], ['数控机床'])
                if host_only:
                    fetch.assert_not_called()

    def test_partial_match_is_kept_if_provider_stops(self):
        result = research(REQUEST, fetch=Mock(side_effect=[PAYLOAD, TimeoutError()]))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['candidates']), 1)
        self.assertEqual(len(result['fallback']['host_queries']), 2)

    def test_malformed_fit_does_not_contact_provider(self):
        fetch = Mock()
        with self.assertRaisesRegex(ValueError, 'aspect_ratio'):
            research({**REQUEST, 'web_research': {'queries': ['public phrase'], 'fit': {'aspect_ratio': '16:0'}}}, fetch=fetch)
        fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
