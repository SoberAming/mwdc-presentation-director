#!/usr/bin/env python3
"""Find Wikimedia Commons image candidates or prepare a scoped host search. No image download."""

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import http.client
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


COMMONS_API = 'https://commons.wikimedia.org/w/api.php'
COMMONS_SEARCH = 'https://commons.wikimedia.org/wiki/Special:MediaSearch'
STOCK_ROLES = {'abstract_hero', 'concept_illustration', 'decorative', 'generic_photo'}
OFFICIAL_ROLES = {'evidence', 'logo'}
DOMAIN = re.compile(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*', re.I)
MAX_RESPONSE = 1024 * 1024


class MetadataText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.links = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {'script', 'style'}:
            self.hidden += 1
        elif not self.hidden and tag == 'a':
            url = web_url(dict(attrs).get('href'))
            if url and url not in self.links:
                self.links.append(url)
        elif not self.hidden and tag in {'br', 'div', 'li', 'p', 'td'}:
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if self.hidden and tag in {'script', 'style'}:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def web_url(value):
    if not isinstance(value, str) or not value:
        return None
    if value.startswith('//'):
        value = f'https:{value}'
    if re.search(r'\s', value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme in {'http', 'https'} and parsed.hostname and not (parsed.username or parsed.password):
            return value
    except ValueError:
        pass
    return None


def metadata_info(metadata, name):
    field = metadata.get(name, {})
    value = field.get('value', '') if isinstance(field, dict) else ''
    parser = MetadataText()
    parser.feed(value if isinstance(value, str) else '')
    parser.close()
    return ' '.join(''.join(parser.parts).split())[:600] or None, parser.links[:5]


def parse_research(request):
    brief = request.get('web_research')
    if not isinstance(brief, dict):
        raise ValueError('web_research needs an object with 1–3 public queries')
    queries = brief.get('queries')
    if not isinstance(queries, list) or not 1 <= len(queries) <= 3:
        raise ValueError('web_research.queries needs 1–3 public phrases')
    if any(not isinstance(query, str) or not query.strip() or len(query) > 180 for query in queries):
        raise ValueError('each query must be a nonempty phrase of up to 180 characters')
    queries = list(dict.fromkeys(' '.join(query.split()) for query in queries))

    fit = brief.get('fit', {})
    if not isinstance(fit, dict) or fit.get('crop', 'cover') not in ('cover', 'contain'):
        raise ValueError('web_research.fit needs cover or contain crop')
    minimum = [fit.get(key) for key in ('min_width', 'min_height')]
    if any(value is not None and (type(value) is not int or value < 1) for value in minimum):
        raise ValueError('min_width and min_height must be positive integers')
    aspect = fit.get('aspect_ratio')
    ratio = None
    if aspect is not None:
        parts = re.fullmatch(r'([1-9][0-9]{0,5}):([1-9][0-9]{0,5})', aspect) if isinstance(aspect, str) else None
        if not parts:
            raise ValueError('aspect_ratio must be formatted as two positive integers, e.g. 16:9')
        ratio = int(parts[1]), int(parts[2])
    if 'safe_area' in fit and not isinstance(fit['safe_area'], str):
        raise ValueError('safe_area needs a text description of the protected area')
    return brief, queries, fit, ratio


def dimensions(info, fit, ratio):
    width, height = info.get('width'), info.get('height')
    if not all(type(value) is int and value > 0 for value in (width, height)):
        return {'width': None, 'height': None, 'pixel_fit': 'unknown'}
    usable_width, usable_height = width, height
    if fit.get('crop', 'cover') == 'cover' and ratio:
        horizontal, vertical = ratio
        usable_width = min(width, height * horizontal // vertical)
        usable_height = min(height, width * vertical // horizontal)
    min_width, min_height = fit.get('min_width') or 0, fit.get('min_height') or 0
    pixel_fit = 'unchecked'
    if min_width or min_height:
        pixel_fit = 'meets_minimum' if usable_width >= min_width and usable_height >= min_height else 'below_minimum'
    return {
        'width': width,
        'height': height,
        'usable_width': usable_width,
        'usable_height': usable_height,
        'pixel_fit': pixel_fit,
    }


def parse_candidates(payload, query, fit, ratio):
    if not isinstance(payload, dict) or 'error' in payload:
        raise ValueError('Commons API error')
    response = payload.get('query', {})
    pages = response.get('pages', []) if isinstance(response, dict) else None
    if not isinstance(pages, list) or any(not isinstance(page, dict) for page in pages):
        raise ValueError('Unexpected Commons page list')
    candidates = []
    for page in sorted(pages, key=lambda page: int(page.get('index') or 0)):
        versions = page.get('imageinfo', [])
        if not isinstance(versions, list) or not versions or not isinstance(versions[0], dict):
            continue
        info = versions[0]
        mime = info.get('mime', '')
        source = web_url(info.get('descriptionurl'))
        original = web_url(info.get('url'))
        if not (isinstance(mime, str) and mime.startswith('image/') and source and original):
            continue
        metadata = info.get('extmetadata')
        if not isinstance(metadata, dict):
            metadata = {}
        author, _ = metadata_info(metadata, 'Artist')
        credit, credit_links = metadata_info(metadata, 'Credit')
        license_name, _ = metadata_info(metadata, 'LicenseShortName')
        license_id, _ = metadata_info(metadata, 'License')
        license_url, _ = metadata_info(metadata, 'LicenseUrl')
        attribution, _ = metadata_info(metadata, 'AttributionRequired')
        restrictions, _ = metadata_info(metadata, 'Restrictions')
        candidates.append({
            'title': page.get('title'),
            'query': query,
            'source_url': source,
            'original_url': original,
            'mime': mime,
            **dimensions(info, fit, ratio),
            'author': author,
            'license_label': license_name,
            'license_id': license_id,
            'license_url': web_url(license_url),
            'credit': credit,
            'credit_source_links': credit_links,
            'attribution_hint': attribution,
            'restrictions_hint': restrictions,
            'status': 'pending_review',
        })
    return candidates


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_commons(query, limit, timeout, contact):
    params = {
        'action': 'query', 'generator': 'search', 'gsrsearch': query, 'gsrnamespace': 6,
        'gsrlimit': limit, 'prop': 'imageinfo', 'iiprop': 'url|size|mime|extmetadata',
        'iiextmetadatafilter': 'Artist|Credit|LicenseShortName|License|LicenseUrl|AttributionRequired|Restrictions',
        'format': 'json', 'formatversion': 2, 'maxlag': 5,
    }
    agent = 'MWDCPresentationDirector-ImageResearch/1.9'
    if contact:
        agent += f' ({contact})'
    request = Request(f'{COMMONS_API}?{urlencode(params)}', headers={'User-Agent': agent, 'Accept': 'application/json'})
    with build_opener(NoRedirect).open(request, timeout=timeout) as response:
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError('Commons metadata response exceeds the size limit')
    return json.loads(data)


def official_fallback(brief, queries):
    domains = brief.get('official_domains', [])
    if not isinstance(domains, list) or len(domains) > 3 or any(
        not isinstance(domain, str) or not DOMAIN.fullmatch(domain) for domain in domains
    ):
        raise ValueError('official_domains accepts up to 3 known provider hostnames')
    scopes = [f'site:{domain}' for domain in domains] or ['']
    return {
        'host_queries': [f'{query} {scope}'.strip() for query in queries for scope in scopes],
        'direct_links': [],
    }


def research(request, *, limit=4, timeout=8, contact=None, host_only=False, fetch=fetch_commons):
    role = request.get('role')
    result = {
        'schema_version': '1.0', 'id': request.get('id'), 'role': role,
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'attempts': [], 'candidates': [],
        'rights_status': 'not_reviewed',
    }
    if (not isinstance(role, str) or role not in STOCK_ROLES | OFFICIAL_ROLES
            or (role in STOCK_ROLES and request.get('must_editable') is True)):
        return {**result, 'status': 'not_applicable', 'reason': 'This role uses the existing asset router.'}
    if (request.get('external_allowed') is not True or request.get('web_search_allowed') is not True
            or (request.get('contains_private') is True and request.get('private_transfer_authorized') is not True)
            or (role in STOCK_ROLES and request.get('allow_stock', True) is not True)):
        return {**result, 'status': 'blocked', 'reason': 'Authorized public search input is required.'}

    brief, queries, fit, ratio = parse_research(request)
    result['fit'] = fit
    if role in OFFICIAL_ROLES:
        return {
            **result, 'status': 'official_source_review', 'fallback': official_fallback(brief, queries),
            'next_step': 'Find the accountable original publisher and verify the exact entity, claim or logo version. Record provenance and approval, then route as an approved existing asset. If approval stays unresolved, request the original or mark it missing.',
        }

    result['fallback'] = {
        'host_queries': queries,
        'direct_links': [f'{COMMONS_SEARCH}?{urlencode({"type": "image", "search": query})}' for query in queries],
        'instruction': 'Use host web or image search, or open Commons media search. When matches are sparse, try a shorter public phrase or its other language spelling, then open the matching item page.',
    }
    result['next_step'] = (
        'Open the original source and license pages. Compare relevance, crop and protected area. '
        'Check commercial use, modifications, attribution, third-party rights and embedded deck distribution before recording approval.'
    )
    if host_only:
        return {**result, 'status': 'host_search_required'}

    seen = set()
    for query in queries:
        try:
            candidates = parse_candidates(fetch(query, limit, timeout, contact), query, fit, ratio)
        except HTTPError as error:
            result['attempts'].append({'query': query, 'status': 'http_error', 'http_status': error.code})
            return {**result, 'status': 'partial' if seen else 'provider_unavailable'}
        except (OSError, http.client.HTTPException, ValueError, TypeError) as error:
            result['attempts'].append({'query': query, 'status': 'provider_error', 'error_type': type(error).__name__})
            return {**result, 'status': 'partial' if seen else 'provider_unavailable'}
        result['attempts'].append({'query': query, 'status': 'ok', 'image_hits': len(candidates)})
        for candidate in candidates:
            url = candidate['source_url']
            if url not in seen:
                result['candidates'].append(candidate)
                seen.add(url)
    return {**result, 'status': 'candidates_found' if seen else 'no_results'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requests', type=Path, required=True, help='Asset request object or list from the asset router')
    parser.add_argument('--asset-id', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--limit', type=int, choices=range(1, 9), default=4, help='1–8 search hits per phrase')
    parser.add_argument('--timeout', type=float, default=8, help='Provider socket timeout in seconds (1–20)')
    parser.add_argument('--contact', help='Optional approved public operator contact for the Wikimedia User-Agent')
    parser.add_argument('--host-only', action='store_true', help='Prepare fallback links and terms without contacting Commons')
    args = parser.parse_args()
    if not 1 <= args.timeout <= 20:
        parser.error('--timeout must be between 1 and 20 seconds')
    if args.contact and not re.fullmatch(r'[\x20-\x7e]{1,160}', args.contact):
        parser.error('--contact must be an approved public value of 1–160 printable ASCII characters')
    try:
        loaded = json.loads(args.requests.read_text(encoding='utf-8-sig'))
        requests = loaded if isinstance(loaded, list) else [loaded]
        matches = [request for request in requests if isinstance(request, dict) and request.get('id') == args.asset_id]
        if len(matches) != 1:
            raise ValueError('--asset-id must identify exactly one request')
        result = research(matches[0], limit=args.limit, timeout=args.timeout, contact=args.contact, host_only=args.host_only)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{result['status']}: {len(result['candidates'])} candidate(s)")


if __name__ == '__main__':
    main()
