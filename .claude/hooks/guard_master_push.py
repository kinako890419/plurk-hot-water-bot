"""PreToolUse hook: block direct pushes to master; allow fast-forwarding master to what is on dev.

A push to master deploys the bot (deploy.yml). Claude may push master only when the push
- is its own command (no &&, ;, |), so the refs checked here are the refs that get pushed,
- is not forced (-f, --force*, +refspec, --all, --mirror, --delete),
- fast-forwards origin/master, and
- pushes a commit already on origin/dev (it went through dev, never straight onto master).
Anything else that touches master is denied.
"""
import json
import re
import shlex
import subprocess
import sys

_GIT_PUSH = re.compile(r'\bgit\b[^;&|\n]*\bpush\b')
_MASTER_REFS = {'master', 'refs/heads/master'}
_FORBIDDEN_FLAGS = {'-f', '--force', '--all', '--mirror', '-d', '--delete'}


def _git(cwd, *args):
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, timeout=5)


def _deny(reason):
    print(json.dumps({'hookSpecificOutput': {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': f"Blocked push to master: {reason}. "
                                   "Claude may only fast-forward master to commits already on origin/dev.",
    }}))


def _check(command, cwd):
    """Return None to allow, or the reason to deny."""
    if re.search(r'&&|\|\||[;|\n]', command):
        return 'run the push to master as its own command so it can be checked'
    try:
        tokens = shlex.split(command)
    except ValueError:
        return 'could not parse the command'
    args = tokens[tokens.index('push') + 1:]

    flags = [a for a in args if a.startswith('-')]
    if any(f in _FORBIDDEN_FLAGS or f.startswith('--force') for f in flags):
        return 'forced, --all, --mirror or --delete pushes are not allowed'
    positional = [a for a in args if not a.startswith('-')]
    refspecs = positional[1:]

    if not refspecs:
        if _git(cwd, 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip() != 'master':
            return None  # bare push of another branch
        sources = ['master']
    else:
        sources = []
        for spec in refspecs:
            if spec.startswith('+'):
                return 'a +refspec forces the push'
            src, _, dst = spec.partition(':')
            if (dst or src) in _MASTER_REFS:
                sources.append(src or 'master')
        if not sources:
            return None  # pushes other branches only

    for src in sources:
        sha = _git(cwd, 'rev-parse', '--verify', f'{src}^{{commit}}').stdout.strip()
        if not sha:
            return f'unknown source ref {src!r}'
        if _git(cwd, 'merge-base', '--is-ancestor', 'origin/master', sha).returncode != 0:
            return f'{src} is not a fast-forward of origin/master'
        if _git(cwd, 'merge-base', '--is-ancestor', sha, 'origin/dev').returncode != 0:
            return f'{src} has commits that are not on origin/dev (push dev first)'
    return None


def main():
    data = json.load(sys.stdin)
    command = data.get('tool_input', {}).get('command', '')
    if not _GIT_PUSH.search(command):
        return
    cwd = data.get('cwd')
    mentions_master = re.search(r'\bmaster\b', command)
    on_master = _git(cwd, 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip() == 'master'
    if not (mentions_master or on_master or re.search(r'--(all|mirror)\b', command)):
        return
    try:
        reason = _check(command, cwd)
    except Exception as e:
        reason = f'guard error ({e})'
    if reason:
        _deny(reason)


if __name__ == '__main__':
    main()
