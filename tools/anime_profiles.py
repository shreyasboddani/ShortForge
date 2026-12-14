"""Author and audit the offline universe registry."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anime_universe as u

WRITER = """You are the ShortForge anime universe researcher. Write ONE universe profile as ONE JSON object, no markdown.
It is a writing bible for ORIGINAL stories set in this world: rules, institutions, everyday life and places, never a plot recap.
Paraphrase. Never copy dialogue. Put real editions or URLs in sources; say "unverified" in supports when unsure.
Depth (distinct ids): 16 terminology, 10 rules, 6 categories, 7 environments, 7 everyday_life, 5 threats, 4 wardrobe,
16 canon_characters, 6 signature_moves. Prose floors, mean characters per item: threat signature+beats_normal_powers_by+
counter_hint 80; environment visual_brief+architecture+lighting 50; category description+everyday_use+combat_use+visual 150;
rule text 55; term meaning+usage 50; everyday_life 45; costs_limits and combat_logic 45; wardrobe description 28;
tone vibe+stakes+humor+pacing 150 in total. Write each item for THIS world in your own words: no stock phrasing shared with
other universes. Guardrails are matched case-insensitively at word boundaries against narration, so never list a bare common
word (write "Coco the apprentice", not "Coco"); include full names and short forms.
Give each wardrobe a renderer_outfit and, when one fits, a target_outfit costume. Renderer values: {enums}
Under 24 KiB. status "draft"; confidence "medium" unless two primary or official sources support it.
JSON SCHEMA: {schema}
Reply "ready" after reading. Then answer each request with the profile JSON only."""


def writer_prompt(uid=None):
    """ChatGPT setup text, or the request for one universe; `check` stays the gate for whatever comes back."""
    if uid is None:
        from cloud_story import CLOUD_ALLOWED
        enums = {k: sorted(CLOUD_ALLOWED[k]) for k in ('backdrop', 'floor', 'walls', 'mood', 'mark_kind', 'mark_color')}
        return WRITER.format(enums=json.dumps(enums), schema=json.dumps(u.UniverseProfile.model_json_schema(), separators=(',', ':')))
    path = u.DIRECTORY/f'{uid}.json'
    if path.exists():
        return (f'Revise universe {json.dumps(uid)}. Keep every id and anything correct; thicken thin items to the floors, '
                'fix doubtful facts. Current profile:\n' + path.read_text('utf8'))
    return f'Write a new universe profile with id {json.dumps(uid)}.'


def main():
    sys.stdout.reconfigure(encoding="utf8")  # profiles carry macrons and kana; cp1252 consoles crash
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('new','check','score','index','packet','dupes','templated','writer'))
    parser.add_argument('id', nargs='?', type=lambda v: v if re.fullmatch('[a-z0-9_]{2,40}', v)
                        else parser.error('Expected a lowercase snake_case id'))
    parser.add_argument('--level', type=int, choices=(0,1,2), default=1)
    parser.add_argument('--fetch', action='store_true', help='writer: send to the "ShortForge Profile Writer" ChatGPT chat')
    args = parser.parse_args()
    if args.command == 'writer':
        if not args.fetch:
            print(writer_prompt(args.id))
            return
        if not args.id:
            parser.error('--fetch needs a universe id')
        from cloud_browser import fetch_stories_from_chatgpt
        out = fetch_stories_from_chatgpt(chat_title='ShortForge Profile Writer', profile_request=(
            writer_prompt(), writer_prompt(args.id), u.ROOT/f'{args.id}.draft.json'))
        profile = u.UniverseProfile.model_validate_json(Path(out).read_text('utf8'))  # raises on bad fields
        print(out, 'depth', u.depth_score(profile))
        return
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

