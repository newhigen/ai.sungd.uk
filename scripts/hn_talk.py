# -*- coding: utf-8 -*-
"""HN 반응 — 소식 중 Hacker News 댓글이 많은 글에 「입장이 어떻게 갈렸나, 무엇이 공감받고 무엇이 갈렸나」를 붙인다.

  python scripts/hn_talk.py         모으기(토큰 0). 붙일 글이 있으면 talk_new.json 을 쓰고 talk_has_new=true
  python scripts/hn_talk.py save    talk_judged.json(judge.py 가 쓴 것)을 news.json 의 talk 로 붙인다(토큰 0)

HN 은 댓글 점수를 공개하지 않는다. 공식 API(firebase)가 맨 위 댓글을 화면에 놓인 순서(kids)로 주는데, 그 순서가 좋아요와 싫어요를
반영하므로 공감 점수 대신 쓴다. 판단(talk_prompt.md)은 무엇에 대한 찬반인지, 입장 이름과 찬반, 줄기마다 한 줄만 쓰고, 공감, 갈림, 큰 논쟁 고르기와 비율은 여기서 센다.
HN 에서 들어오지 않은 글도 같은 주소의 HN 토론이 있으면 쓴다(주소로 찾아 토큰 0). 글이 올라오고 3시간이 지났고 댓글이 100개를 넘은 글, 하루가 지났으면 20개를 넘은 글까지, 지난 7일 것만 본다.
18시간이 되기 전에 붙인 것은 하루가 지나고 댓글이 20% 넘게 늘었으면 한 번 더 판단한다 — 댓글은 3시간에 28%, 12시간에 76%, 24시간에 94% 쌓인다(2026-12-19, 191개 글 중앙값)."""
import json, os, re, sys, html, time, subprocess, datetime, urllib.parse

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36'
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(time.time())
MIN_CMT, AGE = 100, 3 * 3600
FEW, FULL = 20, 24   # 하루(FULL)가 지나면 댓글이 거의 다 쌓였으니 20개만 넘어도 붙인다. 그전에 20개로 부르면 댓글이 적을 때 판단하고 다시 부르게 된다
EARLY, AGAIN, GROW = 18, 24, 1.2   # 첫 판단이 EARLY 시간 전이면 AGAIN 시간 뒤에 다시 한 번. 댓글이 GROW 배가 안 됐으면 결과가 거의 같아 안 한다(2026-12-25, 39개 글)
# 예약이 반나절씩 건너뛰거나 한도에 걸려도 놓치지 않게 7일까지 본다(글마다 한 번만 판단해 비용은 같다).
# 한 번에 15개까지 — 밀린 게 많아도 한도를 한꺼번에 쓰지 않고 다음 실행으로 넘긴다. 지난 글을 채울 땐 워크플로를 talk_days=45 로 돌린다
DAYS = int(os.environ.get('TALK_DAYS', 7))
FILE = os.environ.get('TALK_FILE', 'news.json')   # 6주가 지난 소식은 news_old.json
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


def norm(u):
    q = re.search(r'[?&]((?:v|id)=[^&#]+)', u or '')   # 유튜브와 HN 은 ? 뒤가 글 번호라 떼면 다른 글과 같아진다
    return (re.sub(r'^https?://(www\.)?', '', u or '').split('#')[0].split('?')[0].rstrip('/') + ('?' + q.group(1) if q else '')).lower()


def by_url(u):
    """HN 이 아닌 곳(공식 블로그, 긱뉴스, 뉴스)에서 들어온 글도 HN 에서 따로 토론됐으면 그 글을 쓴다. 주소가 같은 것 중 댓글이 가장 많은 것의
    (번호, 댓글 수). 없으면 (None, -1), HN 이 답하지 않으면 None"""
    m = re.search(r'news\.ycombinator\.com/item\?id=(\d+)', u)
    if m: return int(m.group(1)), FEW
    q = 'https://hn.algolia.com/api/v1/search?' + urllib.parse.urlencode({'query': norm(u), 'restrictSearchableAttributes': 'url', 'tags': 'story', 'hitsPerPage': 10})
    r = get(q)
    if not r or 'hits' not in r: return None
    h = max((x for x in r['hits'] if norm(x.get('url')) == norm(u)), key=lambda x: x.get('num_comments') or 0, default=None)
    return (int(h['objectID']), h.get('num_comments') or 0) if h else (None, -1)


def collect():
    state = json.load(open(FILE, encoding='utf-8'))
    cut = (datetime.datetime.now(KST).date() - datetime.timedelta(days=DAYS)).isoformat()
    out = []
    for i in state['items']:
        again = (i.get('talk') or {}).get('h', EARLY) < EARLY
        if 'talk' in i and not again or i['date'] < cut or i.get('of') or i['group'] == 'skip': continue   # 버린 소식은 화면에 안 나온다
        r = (i['hn'], FEW) if i.get('hn') else by_url(i['url'])
        if not r: continue
        hn, n = r
        if n < FEW:
            if 'talk' not in i: i['hnc'] = n   # 반응이 없는 까닭 — 카드가 「댓글이 n개뿐」, 「토론을 못 찾았어요」(-1)를 적는다
            continue
        if MAX and len(out) >= MAX: break
        f = get(f"https://hacker-news.firebaseio.com/v0/item/{hn}.json")
        if f and 'talk' not in i: i['hnc'] = f.get('descendants', 0)
        if not f or NOW - f.get('time', NOW) < AGE: continue
        h = round((NOW - f['time']) / 3600)
        if f.get('descendants', 0) < (MIN_CMT if h < FULL else FEW): continue
        if again and (h < AGAIN or f['descendants'] < i['talk'].get('cmt', 0) * GROW): continue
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
        for r in show(rows).values():
            for x in r: x['one'] = True   # 화면에 나오는 줄기만 한 줄을 쓰게 한다
        out.append(dict(key=i['key'], hn=hn, h=h, title=i.get('title') or i['line'], line=i['line'], s=i.get('s') or [], cmt=f['descendants'], rows=len(order), c=rows))
    json.dump(state, open(FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(out, open('talk_new.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'HN 반응 붙일 글 {len(out)}개')
    if os.environ.get('GITHUB_OUTPUT'):
        open(os.environ['GITHUB_OUTPUT'], 'a').write(f"talk_has_new={'true' if out else 'false'}\n")


def show(rows):
    """화면에 나올 줄기 — 공감(순위 위 둘), 갈림(둘까지), 큰 논쟁(답글이 가장 많은 것)"""
    big = max(rows, key=lambda r: r['n'])
    rest = [r for r in rows if r is not big]
    return dict(up=sorted((r for r in rest if r['rank'] <= 10), key=lambda r: r['rank'])[:2],
                split=sorted((r for r in rest if r['n'] > SPLIT_N and r['rank'] > SPLIT_R), key=lambda r: -r['n'])[:2], big=[big])


def stance(j, sides):
    """(무엇에 대한, 입장마다 p 찬성 m 중립 c 반대). 하나라도 틀리면 찬반이 아닌 글로 본다"""
    st = [s.get('st') for s in sides]
    about = str(j.get('about') or '').strip()
    return (about, st) if about and all(x in ('p', 'm', 'c') for x in st) else ('', [])


def build(cand, j):
    rows = {r['id']: r for r in cand['c']}
    sides = [s for s in j.get('sides') or [] if isinstance(s, dict) and s.get('name') and s.get('line')][:3]
    c = {}
    for k, v in (j.get('c') or {}).items():
        x, t = v if isinstance(v, list) and len(v) == 2 else (v, '')   # 화면에 안 나오는 줄기는 입장 번호만 온다
        if str(k).isdigit() and int(k) in rows: c[int(k)] = (x if isinstance(x, int) and 0 <= x < len(sides) else -1, str(t or '').strip())
    if len(sides) < 2 or not c: return {}
    vol = [sum(rows[k]['n'] + 1 for k, (s, _) in c.items() if s == x) for x in range(len(sides))]
    keep = [x for x in range(len(sides)) if vol[x]]
    if len(keep) < 2: return {}
    keep.sort(key=lambda x: -vol[x])
    about, st = stance(j, sides)
    picks = [dict(k=kind, id=r['id'], r=r['rank'], n=r['n'], s=keep.index(c[r['id']][0]) if c[r['id']][0] in keep else -1, t=c[r['id']][1])
             for kind, rs in show(cand['c']).items() for r in rs if r['id'] in c and c[r['id']][1]]
    if not picks: return {}
    return dict(h=cand['h'], cmt=cand['cmt'], rows=cand['rows'], about=about, sides=[dict(name=sides[x]['name'].strip(), line=sides[x]['line'].strip(), v=vol[x], **({'st': st[x]} if about else {})) for x in keep],
                picks=picks)


def save():
    try: cands = {c['key']: c for c in json.load(open('talk_new.json', encoding='utf-8'))}
    except (OSError, ValueError): return print('talk_new.json 이 없어요')
    try: judged = {j['key']: j for j in json.load(open('talk_judged.json', encoding='utf-8')) if isinstance(j, dict) and j.get('key')}
    except (OSError, ValueError): judged = {}
    state = json.load(open(FILE, encoding='utf-8'))
    got = 0
    for i in state['items']:
        # 판단이 아예 안 돌았으면(한도, 오류) 비워 두고 다음 실행에서 다시 묻는다. 돌았는데 틀린 답이면 {} — 다시 부르지 않는다
        if i['key'] not in cands or i['key'] not in judged: continue
        i['talk'] = build(cands[i['key']], judged[i['key']]) or i.get('talk') and {**i['talk'], 'h': EARLY} or {}   # 두 번째가 틀리면 첫 판단을 남긴다
        if i['talk'] and not i.get('hn'): i['hn'] = cands[i['key']]['hn']   # 카드에 「Hacker News 댓글」 링크가 생긴다
        if i['talk']: i.pop('hnc', None)
        got += bool(i['talk'])
    json.dump(state, open(FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'HN 반응 {got}/{len(cands)}개 붙임')


if __name__ == '__main__':
    save() if sys.argv[1:] == ['save'] else collect()
