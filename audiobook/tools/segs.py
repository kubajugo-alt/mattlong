import re, json
V = {'NARRATOR': 'B52raBK48m23qWYbwchQ', 'MATT': 'CHO1EPlL4NlQL7EeyvYb', 'MATT_T': 'CHO1EPlL4NlQL7EeyvYb', 'PETE': 'OwEAPhTFInN6VSRT9QXm',
     'KATE': '7Z3zS2SJzkpg95KpVJoe', 'INÉZ': '4tRn1lSkEn13EVTuqb0g', 'LEE WING': 'pqHfZKP75CvOlQylNhV4', 'SOL': 'bRlp5mUWs01wX4H4oW4X',
     'DANNY': 'Uh6UEmMIUnnL0GOOUghh', 'RADIO ANNOUNCER': 'QMJTqaMXmGnG8TCm8WQG'}
NUM = {'1': 'One', '2': 'Two', '3': 'Three'}
def clean(t):
    def par(m):
        s = m.group(1).strip(); low = s.lower()
        if low.startswith('beat'):
            rest = s[4:].strip(' ,')
            return '… ' + (f'[{rest}] ' if rest and len(rest.split()) <= 2 else '')
        if low.startswith('laugh'): return '[laughs] '
        if low.startswith('quietly') or low.startswith('softly'): return f'[{low.split(",")[0]}] '
        return ''                                   # a stage direction (tinny, pushing the bill…): for the mix, not the actor
    t = re.sub(r'\(([^)]*)\)\s*', par, t)
    return re.sub(r'\s+', ' ', t).strip()
def segments(path='part1.txt'):
    out = []; chap = 0
    for l in open(path).read().split('\n'):
        l = l.strip()
        if not l: continue
        if l.startswith('# '):
            out.append(dict(kind='head', sp='NARRATOR', text='Part One. ' + l.split('—')[1].strip() + '.')); continue
        if l.startswith('## '):
            chap += 1; n, title = re.match(r'## Chapter (\d+): (.*)', l).groups()
            out.append(dict(kind='chapter', chap=chap, sp='NARRATOR', text=f'Chapter {NUM[n]}. {title}.')); continue
        m = re.match(r'\[(SFX|MUSIC): (.*)\]$', l)
        if m: out.append(dict(kind=m.group(1).lower(), cue=m.group(2), chap=chap)); continue
        m = re.match(r"MATT \(thinking\):\s*(.*)", l)
        if m: out.append(dict(kind='line', sp='MATT_T', text='[quietly] ' + clean(m.group(1)), chap=chap)); continue
        m = re.match(r"([A-Z][A-ZÉ .'-]+):\s*(.*)", l)
        if m: out.append(dict(kind='line', sp=m.group(1), text=clean(m.group(2)), chap=chap, raw=m.group(2))); continue
        out.append(dict(kind='line', sp='NARRATOR', text=clean(l), chap=chap))
    for s in out:
        if s.get('sp'): s['chap'] = s.get('chap', 0)
    return out
if __name__ == '__main__':
    S = segments(); import collections
    print(len(S), collections.Counter(s['kind'] for s in S), sum(len(s.get('text', '')) for s in S))
    for s in S:
        if s.get('text') and ('[' in s['text'] or '…' in s['text']): print(s['sp'], '|', s['text'][:110])
    json.dump(S, open('segs.json', 'w'), indent=0, ensure_ascii=False)
