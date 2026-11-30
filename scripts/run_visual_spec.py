"""Run the visual-spec tools with a compatible Python already on this host."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


DRIVERS = {'build': 'build_visual_spec.py', 'verify': 'verify_visual_spec.py',
           'plan-fonts': 'plan_visual_fonts.py', 'review': 'review_visual_sample.py'}
PROBE_TIMEOUT_SECONDS = 25
PROBE = (
    'import json, sys; '
    'assert sys.version_info >= (3, 10); '
    'from pptx import Presentation; from pptx.oxml.xmlchemy import OxmlElement; '
    'from lxml import etree; from PIL import Image; '
    'print(json.dumps({"python": sys.executable, "version": sys.version.split()[0], '
    '"material_art": hasattr(Image, "Resampling")}))'
)


def candidates(explicit):
    if explicit:
        return [[str(explicit.resolve())]]
    commands = [[sys.executable]]
    windows = os.name == 'nt'
    for name in ('python3', 'python'):
        path = shutil.which(name)
        if path and (not windows or 'windowsapps' not in Path(path).parent.name.casefold()):
            commands.append([path])
    if windows:
        if launcher := shutil.which('py'):
            commands.append([launcher, '-3'])
        if local := os.environ.get('LOCALAPPDATA'):
            folder = Path(local) / 'Programs' / 'Python'
            commands.extend([str(path)] for path in sorted(folder.glob('Python*/python.exe'), reverse=True))
    unique = dict.fromkeys(tuple(row) for row in commands)
    return list(unique)


def compatible_python(explicit):
    settings = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    native_only = None
    for command in candidates(explicit):
        try:
            result = subprocess.run([*command, '-B', '-c', PROBE], capture_output=True,
                                    timeout=PROBE_TIMEOUT_SECONDS, check=True, **settings)
            runtime = json.loads(result.stdout)
            if explicit or runtime['material_art']:
                return runtime
            if native_only is None:
                native_only = runtime
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    if native_only is not None:
        return native_only
    raise SystemExit('No compatible local Python found. Select an available editable presentation builder.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python', type=Path, help='Use this already installed interpreter')
    parser.add_argument('--exact-backgrounds', action='store_true',
                        help='Replay the authored backgrounds and fonts of a historical spec')
    parser.add_argument('--exact-fonts', action='store_true', help='Use the authored fonts without automatic planning')
    delivery_actions = ('deliver', 'accept-external', 'check-delivery')
    parser.add_argument('action', choices=('probe', 'trial', 'plan-cases', *delivery_actions, *DRIVERS))
    args, extra = parser.parse_known_args()
    exact_fonts = args.exact_fonts or args.exact_backgrounds
    if args.action == 'probe' and (extra or exact_fonts):
        parser.error('probe takes no additional action arguments')
    if args.action in {'plan-fonts', 'review'} and exact_fonts:
        parser.error('exact style modes apply to build and verify')
    if args.exact_backgrounds and '--auto-background' in extra:
        parser.error('choose either automatic backgrounds or exact backgrounds')
    if exact_fonts and '--auto-fonts' in extra:
        parser.error('choose either automatic fonts or exact fonts')
    runtime = compatible_python(args.python)
    if args.action == 'probe':
        root = Path(__file__).resolve().parents[1]
        version = json.loads((root / "package.json").read_text(encoding="utf-8-sig"))["version"]
        print(json.dumps({'status': 'ready', 'skill_version': version, 'entry': str(root / "SKILL.md"), **runtime}, ensure_ascii=True))
        return 0
    if args.action in delivery_actions:
        driver = Path(__file__).resolve().with_name('slide_delivery.py')
        return subprocess.call([runtime['python'], '-B', str(driver), args.action, *extra])
    if args.action in {'trial', 'plan-cases'} or any(x == '--artboards' or x.startswith('--artboards=') for x in extra):
        if args.action not in {'build', 'verify', 'trial', 'plan-cases'} or exact_fonts:
            parser.error('artboards accept build, verify or trial with role fonts declared in the specification')
        driver = Path(__file__).resolve().with_name('artboard_project.py')
        return subprocess.call([runtime['python'], '-B', str(driver), args.action, *extra])
    driver = Path(__file__).resolve().with_name(DRIVERS[args.action])
    flags = []
    if args.action in {'build', 'verify'} and not args.exact_backgrounds and '--auto-background' not in extra:
        flags.append('--auto-background')
    if args.action == 'build' and not exact_fonts and '--auto-fonts' not in extra:
        flags.append('--auto-fonts')
    if args.action == 'verify' and exact_fonts:
        flags.append('--exact-fonts')
    return subprocess.call([runtime['python'], '-B', str(driver), *flags, *extra])


if __name__ == '__main__':
    raise SystemExit(main())
