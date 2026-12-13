"""Author and audit the offline universe registry."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anime_universe as u


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('new','check','score','index','packet','dupes','templated'))
    parser.add_argument('id', nargs='?', type=lambda v: v if re.fullmatch('[a-z0-9_]{2,40}', v)
                        else parser.error('Expected a lowercase snake_case id'))
    parser.add_argument('--level', type=int, choices=(0,1,2), default=1)
    args = parser.parse_args()
    if args.command in ('new','packet') and not args.id:
        parser.error('Provide a universe id')
    if args.command == 'new':
        path = u.ROOT/(args.id+'.draft.json')
        with path.open('x', encoding='utf8') as f:
            json.dump(dict.fromkeys(u.UniverseProfile.model_fields) |
                      dict(id=args.id, status='draft', confidence='low', version=1,
                           last_verified=u.date.today().isoformat(), sources=[], aliases=[]), f, indent=2)
        print(path)
        return
    if args.id and args.command in ('index','dupes','templated'):
        parser.error('Indexing and duplicate checks always cover the entire library')
    profiles = [u.load_profile(args.id)] if args.id else [
        u.read_profile(path) for path in sorted(u.DIRECTORY.glob('*.json'))]
    if not profiles:
        parser.error('Empty universe library')
    if args.command=='packet':
        print(u.universe_packet(profiles[0],args.level))
        return
    flagged = sorted({i for a,b,_ in u.templated(profiles) for i in (a,b)}) if args.command in ('templated','check') and not args.id else []
    if args.command=='templated':
        print('\n'.join(flagged))
        print(f'templated: {len(flagged)} of {len(profiles)} profiles share 6+ five-word phrases with another')
        sys.exit(1 if flagged else 0)
    for profile in profiles:
        tokens = u.estimate(u.universe_packet(profile))
        if args.command=='score':
            print(profile.id, u.depth_score(profile), tokens)
    if args.command in ('dupes','check','index'):
        conflicts = list(u.duplicates(profiles))
        if conflicts:
            parser.error(f'Overlapping profiles: {conflicts}')
    if flagged:
        parser.error(f'Templated profiles (rewrite by hand): {flagged}')
    if args.command=='index':
        temp=u.INDEX.with_suffix('.tmp')
        temp.write_bytes((json.dumps(u.index_for(profiles),ensure_ascii=False,indent=2)+'\n').encode())
        temp.replace(u.INDEX)
    print(f'{args.command}: {len(profiles)} profiles OK')


if __name__=='__main__':
    main()

