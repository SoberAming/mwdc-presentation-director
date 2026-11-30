"""Gate a representative body-slide review against rendered evidence from the final PPTX."""

import argparse
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'quality'))
from deck_parts import NS, file_sha, presentation, project_file


REVIEWER_TYPES = {'human', 'independent_agent', 'fresh_eye_same_agent'}
CHECKS = ('focus', 'material', 'typography')
BODY_COMPOSITIONS = {'pairs', 'loop', 'sequence', 'bars', 'ledger', 'hub', 'matrix'}
EDITABLE_SHAPES = {f"{{{NS['p']}}}{tag}" for tag in ('sp', 'graphicFrame', 'pic', 'cxnSp', 'grpSp')}


def load_json(path):
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'{path.name}: expected a JSON object')
    return value


def index_rows(rows, count, label):
    if not isinstance(rows, list):
        raise ValueError(f'{label}: expected a list of page records')
    indexed = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f'{label}: expected a page record')
        number = row.get('page')
        if type(number) is not int or not 1 <= number <= count or number in indexed:
            raise ValueError(f'{label}: invalid or repeated page {number!r}')
        indexed[number] = row
    return indexed


def renderer_and_frames(render, digest, count, require_powerpoint):
    if render.get('deck_sha256', render.get('sha256')) != digest:
        raise ValueError('render evidence belongs to another PPTX')
    identity = render.get('renderer')
    name = identity.get('application') if isinstance(identity, dict) else identity
    if not isinstance(name, str) or not name.strip():
        raise ValueError('render evidence must name the application that emitted the images')
    if name.strip().lower() in {'unknown', 'structural', 'structural_only', 'pptx', 'verify_visual_spec.py'}:
        raise ValueError('a structural readback is not a slide render')
    if require_powerpoint and name.strip().lower() != 'microsoft powerpoint':
        raise ValueError(f'Microsoft PowerPoint render required; recorded application: {name}')
    if 'frames' in render:
        frames = index_rows(render['frames'], count, 'render evidence')
    elif isinstance(render.get('pages'), dict):
        rows = []
        for key, entry in render['pages'].items():
            if not isinstance(entry, dict) or not key.isascii() or not key.isdecimal():
                raise ValueError('render evidence has an invalid page record')
            rows.append({**entry, 'page': int(key)})
        frames = index_rows(rows, count, 'render evidence')
    else:
        raise ValueError('render evidence must include rendered image files')
    return name, frames


def check_frame(number, frame, review, directory, aspect):
    relative = frame.get('filename', frame.get('file', frame.get('path')))
    image = project_file(directory, relative)
    actual = file_sha(image)
    if actual != frame.get('sha256') or actual != review.get('frame_sha256'):
        raise ValueError(f'page {number}: the rendered frame or its approval is stale')
    with Image.open(image) as opened:
        width, height = opened.size
        if min(width, height) < 64 or abs(width / height - aspect) > .01:
            raise ValueError(f'page {number}: rendered frame size is inconsistent with the slide')
        opened.verify()
    return image


def focus_object(slide, field, number):
    if 'object' not in field:
        return
    name = field['object']
    editable = {
        props.get('name')
        for shape in slide.iter()
        if shape.tag in EDITABLE_SHAPES
        for props in shape.findall('./*/p:cNvPr', NS)
    }
    if not isinstance(name, str) or name not in editable:
        raise ValueError(f'page {number}: first-read object is not an editable object on this page: {name!r}')


def review_page(number, review, slide):
    observations, revisions = {}, []
    for key in CHECKS:
        field = review.get(key)
        if not isinstance(field, dict) or field.get('status') not in {'pass', 'revise'}:
            raise ValueError(f'page {number}: {key} needs an explicit pass or revise decision')
        note = field.get('observation')
        if not isinstance(note, str) or not note.strip():
            raise ValueError(f'page {number}: {key} needs a visible observation')
        if key == 'focus':
            focus_object(slide, field, number)
        if key == 'material' and 'decision' in field:
            decision = field['decision']
            if not isinstance(decision, str) or not decision.strip():
                raise ValueError(f'page {number}: material.decision must explain the background choice')
        observations[key] = field
        if field['status'] == 'revise':
            revisions.append(f'page {number}, {key}: {note.strip()}')
    return observations, revisions


def validate(deck, build_path, render_path, review_path, require_powerpoint=False):
    digest = file_sha(deck)
    build, render, review = map(load_json, (build_path, render_path, review_path))
    if build.get('status') != 'built' or build.get('pptx_sha256') != digest:
        raise ValueError('build receipt does not describe the final PPTX')
    if review.get('deck_sha256') != digest:
        raise ValueError('review belongs to another PPTX')
    if review.get('reviewer_type') not in REVIEWER_TYPES:
        raise ValueError('identify the human or agent who viewed the rendered sample')
    with ZipFile(deck) as package:
        slides, size = presentation(package)
        count = len(slides)
        if min(size) <= 0:
            raise ValueError('invalid PPTX aspect ratio')
        built = index_rows(build.get('pages'), count, 'build receipt')
        if len(built) != count:
            raise ValueError('build receipt does not cover the final PPTX')
        reviews = index_rows(review.get('pages'), count, 'review')
        if not reviews:
            raise ValueError('review at least one ordinary body slide')
        renderer, frames = renderer_and_frames(render, digest, count, require_powerpoint)
        pages, revisions, image_paths = [], [], set()
        for number, decision in reviews.items():
            role = built[number].get('applied_role', {})
            if not isinstance(role, dict) or role.get('composition') not in BODY_COMPOSITIONS:
                raise ValueError(f'page {number} is not an ordinary body slide')
            if number not in frames:
                raise ValueError(f'page {number}: no rendered image for the reviewed page')
            frame = frames[number]
            image = check_frame(number, frame, decision, render_path.parent, size[0] / size[1])
            if image in image_paths:
                raise ValueError('two reviewed pages point to the same rendered image')
            image_paths.add(image)
            slide = ET.fromstring(package.read(slides[number - 1]))
            observations, requested = review_page(number, decision, slide)
            pages.append({'page': number, 'composition': role['composition'], 'frame_sha256': frame['sha256'],
                          'observations': observations})
            revisions.extend(requested)
    return {'status': 'REVISION_NEEDED' if revisions else 'PASS_VISUAL_SAMPLE', 'deck_sha256': digest,
            'renderer': renderer, 'reviewer_type': review['reviewer_type'], 'pages': pages,
            'revisions': revisions, 'scope': 'Recorded visual judgment on the sampled body slides'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('deck', 'build', 'render', 'review'):
        parser.add_argument('--' + field, type=Path, required=True)
    parser.add_argument('--require-powerpoint', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.out and args.out.resolve() in {v.resolve() for v in (args.deck, args.build, args.render, args.review)}:
        parser.error('use a separate output path for the gate receipt')
    try:
        result = validate(args.deck, args.build, args.render, args.review, args.require_powerpoint)
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, BadZipFile) as exc:
        result = {'status': 'INVALID_EVIDENCE', 'error': str(exc)}
    report = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.out:
        args.out.write_text(report, encoding='utf-8')
    print(report, end='')
    return int(result['status'] != 'PASS_VISUAL_SAMPLE')


if __name__ == '__main__':
    raise SystemExit(main())
