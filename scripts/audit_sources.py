"""Parse every tracked Python source without importing it or touching runtime data."""
import ast
from pathlib import Path
import subprocess
import sys
import tokenize

ROOT = Path(__file__).resolve().parents[1]


def main():
    paths = subprocess.check_output(['git', 'ls-files', '-z', '*.py'], cwd=ROOT).decode().split('\0')
    errors = []
    count = 0
    for name in filter(None, paths):
        path = ROOT / name
        try:
            with tokenize.open(path) as source:
                text = source.read()
            ast.parse(text, filename=name)
            compile(text, name, 'exec')
            count += 1
        except (SyntaxError, UnicodeError, OSError) as exc:
            errors.append(f'{name}: {exc}')
    for error in errors:
        print(error, file=sys.stderr)
    print(f'Parsed {count} tracked Python files; {len(errors)} errors.')
    a = ROOT / '.claude/skills/shortforge-studio/SKILL.md'
    b = ROOT / '.agents/skills/shortforge-studio/SKILL.md'
    if a.read_bytes() != b.read_bytes():
        print('Skill copies differ', file=sys.stderr)
        return 1
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
