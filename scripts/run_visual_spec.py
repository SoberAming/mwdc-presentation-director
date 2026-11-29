"""Run the visual-spec tools with a compatible Python already on this host."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


DRIVERS = {'build': 'build_visual_spec.py', 'verify': 'verify_visual_spec.py'}
PROBE = (
    'import json, sys; '
    'assert sys.version_info >= (3, 10); '
    'from pptx import Presentation; from pptx.oxml.xmlchemy import OxmlElement; '
    'from lxml import etree; from PIL.Image import Resampling; '
    'print(json.dumps({"python": sys.executable, "version": sys.version.split()[0]}))'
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
    for command in candidates(explicit):
        try:
            result = subprocess.run([*command, '-B', '-c', PROBE], capture_output=True,
                                    timeout=8, check=True, **settings)
            return json.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    raise SystemExit('No compatible local Python found. Select an available editable presentation builder.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python', type=Path, help='Use this already installed interpreter')
    parser.add_argument('action', choices=('probe', 'build', 'verify'))
    args, extra = parser.parse_known_args()
    if args.action == 'probe' and extra:
        parser.error('probe takes no additional arguments')
    runtime = compatible_python(args.python)
    if args.action == 'probe':
        print(json.dumps({'status': 'ready', **runtime}, ensure_ascii=True))
        return 0
    driver = Path(__file__).resolve().with_name(DRIVERS[args.action])
    return subprocess.call([runtime['python'], '-B', str(driver), *extra])


if __name__ == '__main__':
    raise SystemExit(main())
