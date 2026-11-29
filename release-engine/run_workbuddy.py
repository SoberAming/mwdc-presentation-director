"""Run one original skill script from the flat WorkBuddy distribution."""
from pathlib import Path
import subprocess
import sys
import tempfile
from prepare_workbuddy import restore,safe

def main():
    if len(sys.argv)<2:raise SystemExit('usage: python release-engine/run_workbuddy.py <skill/script.py> [arguments]')
    package=Path(__file__).resolve().parents[1]
    # A private temporary directory isolates concurrent jobs and avoids leaving stale scripts.
    with tempfile.TemporaryDirectory(prefix='ppt-visual-director-') as session:
        root=Path(session)/'skill'
        restore(package,root)
        action=safe(root,sys.argv[1])
        if not action.is_file() or action.suffix not in ('.py','.ps1','.mjs','.cjs','.js'):
            raise ValueError('choose a shipped Python, PowerShell or Node script')
        if action.suffix=='.py':cmd=[sys.executable,'-B',str(action)]
        elif action.suffix=='.ps1':cmd=['powershell.exe','-NoProfile','-File',str(action)]
        else:cmd=['node',str(action)]
        return subprocess.call(cmd+sys.argv[2:])

if __name__=='__main__':raise SystemExit(main())
