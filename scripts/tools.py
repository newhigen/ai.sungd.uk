# -*- coding: utf-8 -*-
"""세 도구의 새 기능과 중요도 — 소식 탭 「회사별」 보기가 쓴다.

  python scripts/tools.py        모으기. 토큰 0
      - Claude Code CHANGELOG(날짜는 npm 배포 시각), Codex 정식 릴리스의 New Features, Antigravity 릴리스에서
        새로 생긴 것(Added, New)만 tools.json 에 쌓는다. 6주 지난 것은 뺀다
      - 관리자, gateway, 클라우드 공급자처럼 주인이 안 쓰는 곳만 바뀐 줄은 판단 전에 뺀다
      - 지난 2주의 도구 새 기능과 소식(버림 빼고) 중 중요도(imp)가 없는 것을 rate_new.json 으로
  python scripts/tools.py save   rate_judged.json 의 중요도를 tools.json, news.json 에 넣는다

중요도는 judge.py(rate_prompt.md)가 매긴다. 3 먼저 해 볼 것, 2 볼 만함, 1 넘겨도 됨.
판단이 실패해 값이 비면 다음 실행에서 다시 묻는다(이번 것만)."""
import re, json, os, sys, time, html, datetime, urllib.request

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = time.time()
KEEP, RATE = 42 * 86400, 14 * 86400
day = lambda ts: datetime.datetime.fromtimestamp(ts, KST).strftime('%Y-%m-%d')


def get(u):
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (ai.sungd.uk tools)'})
    return urllib.request.urlopen(req, timeout=60).read().decode('utf-8')


def load(p, empty):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else empty


def dump(p, d):
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def text(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()


# 주인이 안 쓰는 곳만 바뀐 줄 — 회사 관리자, gateway, 클라우드 공급자, 화면 낭독기
SKIP = re.compile(r'gateway|self-hosted|enterprise|admin|managed settings|organization|\bmdm\b|bedrock|vertex|foundry|mantle|'
                  r'agent platform|opentelemetry|\botel_|screen reader|jetbrains|govcloud|workforce identity|entra|oidc|idp', re.I)


def cc():
    log, times = get('https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md'), json.loads(get('https://registry.npmjs.org/@anthropic-ai/claude-code'))['time']
    for b in re.split(r'^## ', log, flags=re.M)[1:]:
        ver, body = b.split('\n', 1)
        ver = ver.strip()
        if ver not in times: continue
        ts = datetime.datetime.fromisoformat(times[ver].replace('Z', '+00:00')).timestamp()
        if ts < NOW - RATE: break
        n = 0
        for ln in body.splitlines():
            m = re.match(r'- (?:\w+: )?(Added|New) (.*)', ln)
            if not m: continue
            n += 1
            yield dict(key=f'cc-{ver}-{n}', tool='CC', ver=ver, date=day(ts), en=(m.group(1) + ' ' + m.group(2))[:400],
                       url='https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md')


def atom(u, tool, pick):
    x = get(u)
    for e in re.findall(r'<entry>(.*?)</entry>', x, re.S):
        title = re.search(r'<title>(.*?)</title>', e).group(1).strip()
        if re.search(r'alpha|beta|rc', title, re.I): continue
        ts = datetime.datetime.fromisoformat(re.search(r'<updated>(.*?)</updated>', e).group(1).replace('Z', '+00:00')).timestamp()
        if ts < NOW - RATE: continue
        link = re.search(r'<link[^>]*href="([^"]+)"', e).group(1)
        c = re.search(r'<content type="html">(.*?)</content>', e, re.S)
        for n, li in enumerate(pick(html.unescape(c.group(1)) if c else ''), 1):
            t = text(li)
            yield dict(key=f'{tool.lower()}-{title}-{n}', tool=tool, ver=title, date=day(ts), en=t[:400], url=link)


def cx_pick(h):  # 「New Features」 절의 항목만
    m = re.search(r'<h2>New Features</h2>(.*?)(?:<h2>|$)', h, re.S)
    return re.findall(r'<li>(.*?)</li>', m.group(1), re.S) if m else []


def ag_pick(h):  # 「Added …」 로 시작하는 항목만
    return [li for li in re.findall(r'<li>(.*?)</li>', h, re.S) if re.match(r'\s*Added', text(li))]


def collect():
    T = load('tools.json', {'items': []})
    have = {i['key'] for i in T['items']}
    new = []
    for src in (cc, lambda: atom('https://github.com/openai/codex/releases.atom', 'CX', cx_pick),
                lambda: atom('https://github.com/google-antigravity/antigravity-cli/releases.atom', 'AG', ag_pick)):
        try:
            new += [i for i in src() if i['key'] not in have and not SKIP.search(i['en'])]
        except Exception as e:
            print(f'::warning::도구 노트를 못 읽었다 — {e}')
    cut = day(NOW - KEEP)
    T['items'] = sorted([i for i in T['items'] if i['date'] >= cut or i.get('line')] + new, key=lambda i: i['date'], reverse=True)
    dump('tools.json', T)
    # 중요도가 없는 것 — 도구 새 기능과 소식(버림, 묶음 안 글 빼고)
    N = load('news.json', {'items': []})
    since = day(NOW - RATE)
    ask = [dict(key=i['key'], kind='tool', tool=i['tool'], ver=i['ver'], en=i['en']) for i in T['items'] if i['date'] >= since and 'imp' not in i]
    ask += [dict(key=i['key'], kind='news', co=i['co'], group=i['group'], line=i['line'], note=i.get('note', ''), s=i.get('s', [])[:2])
            for i in N['items'] if i['date'] >= since and i['group'] != 'skip' and not i.get('of') and 'imp' not in i]
    dump('rate_new.json', ask)
    gh = os.environ.get('GITHUB_OUTPUT')
    if gh: open(gh, 'a').write(f'rate_has_new={"true" if ask else "false"}\n')
    print(f'도구 새 기능 {len(new)}줄 더함, 중요도 물을 것 {len(ask)}개')


def save():
    R = load('rate_judged.json', [])
    R = {r['key']: r for r in R if isinstance(r, dict) and r.get('imp') in (1, 2, 3)}
    n = 0
    for p in ('tools.json', 'news.json'):
        D = load(p, {'items': []})
        for i in D['items']:
            r = R.get(i['key'])
            if not r: continue
            i['imp'], i['why'] = r['imp'], str(r.get('why', ''))[:60]
            if p == 'tools.json' and r.get('line'): i['line'] = str(r['line'])[:80]
            if p == 'tools.json' and r.get('same'): i['same'] = str(r['same'])  # 같은 것을 다룬 소식 key — 화면이 둘을 함께 체크한다
            n += 1
        dump(p, D)
    print(f'중요도 {n}개 넣음')


if __name__ == '__main__':
    save() if sys.argv[1:] == ['save'] else collect()
