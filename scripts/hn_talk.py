# -*- coding: utf-8 -*-
"""HN 반응 — 소식 중 Hacker News 댓글이 많은 글에 「입장이 어떻게 갈렸나, 무엇이 공감받고 무엇이 갈렸나」를 붙인다.

  python scripts/hn_talk.py         모으기(토큰 0). 붙일 글이 있으면 talk_new.json 을 쓰고 talk_has_new=true
  python scripts/hn_talk.py save    talk_judged.json(judge.py 가 쓴 것)을 news.json 의 talk 로 붙인다(토큰 0)
  python scripts/hn_talk.py old     찬반(about, st) 없이 붙은 지난 반응을 stance_new.json 으로 모은다. 대표 댓글 원문만 다시 받는다(토큰 0)
  python scripts/hn_talk.py oldsave stance_judged.json 의 찬반을 붙인다(토큰 0)

HN 은 댓글 점수를 공개하지 않는다. 공식 API(firebase)가 맨 위 댓글을 화면에 놓인 순서(kids)로 주는데, 그 순서가 좋아요와 싫어요를
반영하므로 공감 점수 대신 쓴다. 판단(talk_prompt.md)은 무엇에 대한 찬반인지, 입장 이름과 찬반, 줄기마다 한 줄만 쓰고, 공감, 갈림, 큰 논쟁 고르기와 비율은 여기서 센다.
HN 에서 들어오지 않은 글도 같은 주소의 HN 토론이 있으면 쓴다(주소로 찾아 토큰 0). 글이 올라오고 3시간이 지났고 댓글이 100개를 넘은 글, 지난 7일 것만 본다.
18시간이 되기 전에 붙인 것은 하루가 지나면 한 번 더 판단한다 — 댓글은 3시간에 28%, 12시간에 76%, 24시간에 94% 쌓인다(2026-12-19, 191개 글 중앙값)."""
import json, os, re, sys, html, time, subprocess, datetime, urllib.parse
from concurrent.futures import ThreadPoolExecutor

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36'
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(time.time())
MIN_CMT, AGE = 100, 3 * 3600
EARLY, AGAIN = 18, 24   # 시간. 첫 판단이 EARLY 전이면 AGAIN 뒤에 다시 한 번
# 예약이 반나절씩 건너뛰거나 한도에 걸려도 놓치지 않게 7일까지 본다(글마다 한 번만 판단해 비용은 같다).
# 한 번에 15개까지 — 밀린 게 많아도 한도를 한꺼번에 쓰지 않고 다음 실행으로 넘긴다. 지난 글을 채울 땐 TALK_DAYS=45 TALK_MAX=30
DAYS = int(os.environ.get('TALK_DAYS', 7))
MAX = int(os.environ.get('TALK_MAX', 15))
TOP = 10        # 순위 위에서 몇, 답글 많은 쪽에서 몇을 판단에 넘기나
SPLIT_N, SPLIT_R = 8, 30   # 갈림: 답글이 8개 넘게 달렸는데 순위가 30위 밖으로 내려앉은 줄기


def get(u):
    try: return json.loads(subprocess.run(['curl', '-sL', '--max-time', '30', '-A', UA, u], capture_output=True, encoding='utf-8', errors='replace', timeout=40).stdout)
    except Exception: return None


def text(t, n):
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t or ''))).strip()
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + ' …'


def size(c): return sum(1 + size(k) for k in c.get('children') or [] if k.get('text'))


def norm(u): return re.sub(r'^https?://(www\.)?', '', u or '').split('#')[0].split('?')[0].rstrip('/').lower()


def by_url(u):
    """HN 이 아닌 곳(공식 블로그, 긱뉴스, 뉴스)에서 들어온 글도 HN 에서 따로 토론됐으면 그 글을 쓴다. 주소가 같은 것 중 댓글이 가장 많은 것"""
    q = 'https://hn.algolia.com/api/v1/search?' + urllib.parse.urlencode({'query': norm(u), 'restrictSearchableAttributes': 'url', 'tags': 'story', 'hitsPerPage': 10})
    h = [x for x in (get(q) or {}).get('hits', []) if norm(x.get('url')) == norm(u) and (x.get('num_comments') or 0) >= MIN_CMT]
    return int(max(h, key=lambda x: x['num_comments'])['objectID']) if h else None


def collect():
    state = json.load(open('news.json', encoding='utf-8'))
    cut = (datetime.datetime.now(KST).date() - datetime.timedelta(days=DAYS)).isoformat()
    out = []
    for i in state['items']:
        again = (i.get('talk') or {}).get('h', EARLY) < EARLY
        if 'talk' in i and not again or i['date'] < cut or i.get('of'): continue
        hn = i.get('hn') or by_url(i['url'])
        if not hn: continue
        if MAX and len(out) >= MAX: break
        f = get(f"https://hacker-news.firebaseio.com/v0/item/{hn}.json")
        if not f or NOW - f.get('time', NOW) < AGE or f.get('descendants', 0) < MIN_CMT: continue
        h = round((NOW - f['time']) / 3600)
        if again and h < AGAIN: continue
        a = get(f"https://hn.algolia.com/api/v1/items/{hn}")
        if not a: continue
        tops = {c['id']: c for c in a.get('children') or [] if c.get('text')}
        order = [k for k in f.get('kids') or [] if k in tops]
        rank = {k: r for r, k in enumerate(order, 1)}
        n = {k: size(tops[k]) for k in order}
        pick = order[:TOP] + sorted(order, key=lambda k: -n[k])[:TOP] + sorted((k for k in order if n[k] > SPLIT_N and rank[k] > SPLIT_R), key=lambda k: -n[k])[:3]
        rows = []
        for k in dict.fromkeys(pick):
            c = tops[k]
            re_ = sorted((x for x in c.get('children') or [] if x.get('text')), key=lambda x: -size(x))[:2]
            rows.append(dict(id=k, who=c.get('author'), rank=rank[k], n=n[k], text=text(c['text'], 600),
                             re=[dict(who=x.get('author'), n=size(x), text=text(x['text'], 300)) for x in re_]))
        out.append(dict(key=i['key'], hn=hn, h=h, title=i.get('title') or i['line'], line=i['line'], s=i.get('s') or [], cmt=f['descendants'], rows=len(order), c=rows))
    json.dump(out, open('talk_new.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'HN 반응 붙일 글 {len(out)}개')
    if os.environ.get('GITHUB_OUTPUT'):
        open(os.environ['GITHUB_OUTPUT'], 'a').write(f"talk_has_new={'true' if out else 'false'}\n")


def stance(j, n):
    """(무엇에 대한, 입장마다 p 찬성 m 중립 c 반대). 하나라도 틀리면 찬반이 아닌 글로 본다"""
    st = [s.get('st') if isinstance(s, dict) else s for s in j.get('sides') or []][:n]
    about = str(j.get('about') or '').strip()
    return (about, st) if about and len(st) == n and all(x in ('p', 'm', 'c') for x in st) else ('', [])


def build(cand, j):
    rows = {r['id']: r for r in cand['c']}
    sides = [s for s in j.get('sides') or [] if isinstance(s, dict) and s.get('name') and s.get('line')][:3]
    c = {}
    for k, v in (j.get('c') or {}).items():
        if str(k).isdigit() and int(k) in rows and isinstance(v, list) and len(v) == 2 and str(v[1]).strip():
            c[int(k)] = (v[0] if isinstance(v[0], int) and 0 <= v[0] < len(sides) else -1, str(v[1]).strip())
    if len(sides) < 2 or not c: return {}
    vol = [sum(rows[k]['n'] + 1 for k, (s, _) in c.items() if s == x) for x in range(len(sides))]
    keep = [x for x in range(len(sides)) if vol[x]]
    if len(keep) < 2: return {}
    keep.sort(key=lambda x: -vol[x])
    about, st = stance({**j, 'sides': sides}, len(sides))
    p = lambda kind, k: dict(k=kind, id=k, r=rows[k]['rank'], n=rows[k]['n'], s=keep.index(c[k][0]) if c[k][0] in keep else -1, t=c[k][1])
    big = max(c, key=lambda k: rows[k]['n'])
    up = [k for k in sorted(c, key=lambda k: rows[k]['rank']) if k != big and rows[k]['rank'] <= 10][:2]
    split = [k for k in sorted(c, key=lambda k: -rows[k]['n']) if k != big and rows[k]['n'] > SPLIT_N and rows[k]['rank'] > SPLIT_R][:2]
    return dict(h=cand['h'], cmt=cand['cmt'], rows=cand['rows'], about=about, sides=[dict(name=sides[x]['name'].strip(), line=sides[x]['line'].strip(), v=vol[x], **({'st': st[x]} if about else {})) for x in keep],
                picks=[p('up', k) for k in up] + [p('split', k) for k in split] + [p('big', big)])


def save():
    try: cands = {c['key']: c for c in json.load(open('talk_new.json', encoding='utf-8'))}
    except (OSError, ValueError): return print('talk_new.json 이 없어요')
    try: judged = {j['key']: j for j in json.load(open('talk_judged.json', encoding='utf-8')) if isinstance(j, dict) and j.get('key')}
    except (OSError, ValueError): judged = {}
    state = json.load(open('news.json', encoding='utf-8'))
    got = 0
    for i in state['items']:
        # 판단이 아예 안 돌았으면(한도, 오류) 비워 두고 다음 실행에서 다시 묻는다. 돌았는데 틀린 답이면 {} — 다시 부르지 않는다
        if i['key'] not in cands or i['key'] not in judged: continue
        i['talk'] = build(cands[i['key']], judged[i['key']]) or i.get('talk') and {**i['talk'], 'h': EARLY} or {}   # 두 번째가 틀리면 첫 판단을 남긴다
        if i['talk'] and not i.get('hn'): i['hn'] = cands[i['key']]['hn']   # 카드에 「Hacker News 댓글」 링크가 생긴다
        got += bool(i['talk'])
    json.dump(state, open('news.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'HN 반응 {got}/{len(cands)}개 붙임')


def old():
    """찬반을 저장하기 전에 붙인 것. 전체 댓글을 다시 판단하지 않고 뽑아 둔 대표 댓글의 원문만 받아 찬반을 묻는다"""
    v = [i for i in json.load(open('news.json', encoding='utf-8'))['items'] if (i.get('talk') or {}).get('sides') and 'about' not in i['talk']][:MAX]
    with ThreadPoolExecutor(8) as ex:
        raw = dict(ex.map(lambda k: (k, (get(f'https://hacker-news.firebaseio.com/v0/item/{k}.json') or {}).get('text')), [p['id'] for i in v for p in i['talk']['picks']]))
    out = [dict(key=i['key'], title=i.get('title') or i['line'], line=i['line'], s=i.get('s') or [], sides=[dict(name=s['name'], line=s['line']) for s in i['talk']['sides']],
                picks=[dict(id=p['id'], t=p['t'], text=text(raw[p['id']], 600)) for p in i['talk']['picks']]) for i in v]
    json.dump(out, open('stance_new.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'찬반을 붙일 지난 반응 {len(out)}개, 원문을 못 받은 댓글 {sum(not x for x in raw.values())}개')


def oldsave():
    judged = {j['key']: j for j in json.load(open('stance_judged.json', encoding='utf-8'))}
    state = json.load(open('news.json', encoding='utf-8')); got = 0
    for i in state['items']:
        t = i.get('talk') or {}
        if i['key'] not in judged or 'about' in t or not t.get('sides'): continue
        j = judged[i['key']]; n = len(t['sides']); t['about'], st = stance(j, n)
        for s, x in zip(t['sides'], st): s['st'] = x
        c = j.get('picks') if isinstance(j.get('picks'), dict) else {}
        for p in t['picks']: x = c.get(str(p['id'])); p['s'] = x if isinstance(x, int) and 0 <= x < n else -1
        got += 1
    json.dump(state, open('news.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'지난 반응 {got}개에 찬반 붙임')


if __name__ == '__main__':
    {'save': save, 'old': old, 'oldsave': oldsave}.get(''.join(sys.argv[1:2]), collect)()
