"""Claude Code PostToolUse hook: run the unit tests after Claude edits code or test cases.

Reads the hook payload on stdin. Runs pytest only when the edited file can change test results:
Python files under src/ or tests/, YAML test cases under tests/, pyproject.toml, requirements*.txt.
On failure, exits 2 so the pytest output is sent back to Claude.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(os.environ.get('CLAUDE_PROJECT_DIR') or Path(__file__).resolve().parents[2])
MAX_OUTPUT_CHARS = 4000


def is_relevant(file_path: str) -> bool:
    try:
        rel = Path(file_path).resolve().relative_to(PROJECT_DIR)
    except ValueError:
        return False  # outside the project
    parts = rel.parts
    if rel.name == 'pyproject.toml' or (rel.name.startswith('requirements') and rel.suffix == '.txt'):
        return len(parts) == 1
    if parts[0] == 'src':
        return rel.suffix == '.py'
    if parts[0] == 'tests':
        return rel.suffix in {'.py', '.yaml', '.yml'}
    return False


def main() -> int:
    payload = json.load(sys.stdin)
    tool_input = payload.get('tool_input') or {}
    file_path = tool_input.get('file_path') or (payload.get('tool_response') or {}).get('filePath')
    if not file_path or not is_relevant(file_path):
        return 0

    venv_python = PROJECT_DIR / '.venv' / 'bin' / 'python'
    python = str(venv_python) if venv_python.exists() else sys.executable
    result = subprocess.run(
        [python, '-m', 'pytest', '-q', '--no-header', '-p', 'no:cacheprovider'],
        cwd=PROJECT_DIR, capture_output=True, text=True, timeout=110,
    )
    if result.returncode == 0:
        return 0

    output = (result.stdout + result.stderr)[-MAX_OUTPUT_CHARS:]
    print(f'Unit tests failed after editing {file_path}:\n{output}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
