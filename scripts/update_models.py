# -*- coding: utf-8 -*-
"""모델 현황 — 「모델」 탭의 <!--MODELS-STATUS--> 구간(#mstat)을 다시 쓴다. 토큰 0.

1. Artificial Analysis 의 Terminal-Bench 4.1 페이지 HTML 에서 모델 출시일(releaseDate)과
   처음 보이는 30개 모델의 점수를 읽어 models.json 에 쌓는다. 못 받으면 지금 models.json 으로 그린다.
2. 회사 → 라인(Opus, Sol, Flash…)으로 묶어 지난 6개월 출시, 지금 최신, TB 4.1 점수, 내 도구(Claude Code,
   Antigravity 릴리스 노트나 Codex 모델 목록에 이름이 있나)를 JSON 으로 쓴다. 목록과 타임라인은 index.html 이 그린다.
3. 30일 안에 나온 세 회사 최신 모델이 차트(MD)에 없으면 경고를 남긴다. 화면 목록에는 「차트에 없어요」로 뜬다.

라인 규칙(LINES)에 안 걸리는 세 회사의 새 이름은 「새 이름」 줄로 받는다 — 보이면 LINES 에 넣을 것.
"""
import datetime as dt, html, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX, STORE = os.path.join(ROOT, 'index.html'), os.path.join(ROOT, 'models.json')
URL = 'https://artificialanalysis.ai/evaluations/terminalbench-4-1'   # 4.0 과 같은 과제 66개를 다시 채점한 판. 2026-12 부터 새 모델은 4.1 에만 점수가 붙는다
KST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(KST).date()
FROM = TODAY - dt.timedelta(days=185)
RECENT, NEWNAME = 14, 30
GOOD = 45   # 「그 밖」에서 라인 규칙에 없어도 이 점수를 넘으면 제 이름으로 한 줄 세운다

# (회사, 색, 목록 이름, 도구 이름, 이름 머리, [(라인, 정규식 — 처음 잡힌 묶음이 점 위 짧은 표기)])
LINES = [
  ('Anthropic', 'light-dark(#d0501e,#eb7a53)', 'CC', 'Claude Code', 'Claude ', [
    ('Fable', r'^Claude (?:Fable ([\d.]+)|(Mythos [\d.]+))$'),
    ('Opus', r'^Claude Opus ([\d.]+)$'),
    ('Sonnet', r'^Claude Sonnet ([\d.]+)$'),
    ('Haiku', r'^Claude Haiku ([\d.]+)$'),
  ]),
  ('OpenAI', 'light-dark(#141514,#e6e9e7)', 'CX', 'Codex', 'GPT-', [
    ('Astra', r'^GPT-([\d.]+)(?: Astra)?$'),
    ('Sol', r'^GPT-([\d.]+) Sol$'),
    ('Terra', r'^GPT-([\d.]+) Terra$'),
    ('Luna', r'^GPT-(?:([\d.]+) Luna|([\d.]+ mini))$'),
  ]),
  ('Google', 'light-dark(#2560d6,#7eabfe)', 'AG', 'Antigravity', 'Gemini ', [
    # 원소 이름은 등급 순서 — Neon 이 Pro·Argon 을, Hydrogen 이 Flash 를 이었다 (2026-11-18, 9to5google)
    ('Carbon', r'^Gemini ([\d.]+) Carbon(?: Preview)?$'),
    ('Neon', r'^Gemini ([\d.]+ (?:Pro|Argon|Ultra|Neon))(?: Preview)?$'),
    ('Hydrogen', r'^Gemini (?:([\d.]+) Flash|([\d.]+ Hydrogen))$'),
    ('Helium', r'^Gemini ((?:[\d.]+ )?Helium)(?: Preview)?$'),
  ]),
  ('그 밖', 'light-dark(#848685,#767b78)', None, None, None, [
    ('xAI Grok', r'^Grok ([\d.]+)$'),
    ('Z.ai GLM', r'^GLM-([\d.]+)$'),
    ('Qwen', r'^Qwen([\d.]+) (?:Max|Plus)$'),
    ('DeepSeek', r'^DeepSeek (V[\d.]+)(?: Pro| Flash)?(?: \d{4})?$'),
    ('Kimi', r'^Kimi (K[\d.]+)(?: Code| Pro)?$'),
    # Meta 는 Spark(작은 줄)와 Wonder(큰 줄)를 한 줄에 — Wonder 는 Full 만, Spark Open 은 뺀다
    ('Meta Muse', r'^Muse (Spark [\d.]+|Wonder(?= Full$))'),
    ('Meta Ember', r'^Muse (Ember(?: [\d.]+)?)$'),
    ('Meta Glimmer', r'^Muse (Glimmer(?: [\d.]+)?)$'),
    ('MiniMax', r'^MiniMax-(M[\d.]+)$'),
    ('Mistral', r'^Mistral ([\d.]+ Flash)$'),
    ('Amazon', r'^Amazon (Ergo(?: [\d.]+)?)$'),
  ]),
]
# 「내 도구에 들어왔나」를 매번 바로 보는 곳. Codex 는 릴리스 노트에 안 적고 모델 목록에만 넣기도 한다(GPT-6.2 가 그랬다)
TOOL_SRC = {
  'CC': 'https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md',
  'CX': 'https://raw.githubusercontent.com/openai/codex/main/codex-rs/models-manager/models.json',
  'AG': 'https://github.com/google-antigravity/antigravity-cli/releases.atom',
}
TASKS = 66   # 4.1 의 과제 수. 페이지에는 전체 비용이 있어 과제 하나의 비용으로 나눈다


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (ai.sungd.uk model status)'})
    return urllib.request.urlopen(req, timeout=60).read().decode('utf-8')


def tool_text(tk):
    t = get(TOOL_SRC[tk])
    # 숨긴 모델은 뺀다. 이름 사이를 < 로 끊어 in_notes 가 옆 이름까지 이어 읽지 않게
    if tk == 'CX': return '<'.join(m['display_name'] for m in json.loads(t)['models'] if m.get('visibility') == 'list')
    return html.unescape(t)


def fetch():
    s = get(URL)
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', s, re.S)
    big = ''.join(json.loads('"' + c + '"') for c in chunks)
    # 모델 이름과 출시일. 2026-12 부터는 effort 변형마다 "release":{"name": 기본 이름} 이 releaseDate 바로 앞에 붙는다.
    # 그전 구조(name 뒤에 releaseDate, 괄호 붙은 effort 변형은 뺀다)도 같이 읽는다
    rel = {}
    for m in re.finditer(r'"release":\{"slug":"[^"]*","name":"([^"]+)"\},"releaseDate":"(\d{4}-\d\d-\d\d)"', big):
        rel.setdefault(m.group(1).strip(), m.group(2))
    for m in re.finditer(r'"name":"([^"(]+?)"[^{}]{0,300}?"releaseDate":"(\d{4}-\d\d-\d\d)"', big):
        rel.setdefault(m.group(1).strip(), m.group(2))
    tb, cost, eff, opened = {}, {}, {}, []
    i = big.find('"initialModels":')
    if i >= 0:
        arr, _ = json.JSONDecoder().raw_decode(big[i + len('"initialModels":'):])
        for m in arr:
            v = m.get('score')
            if isinstance(v, (int, float)):
                base = re.sub(r'\s*\(.*\)$', '', m['name']).strip()
                tb[base] = max(tb.get(base, 0), round(v * 100, 1))
                if isinstance(m.get('effort'), dict): eff[base] = m['effort'].get('slug', '')
                c = m.get('evalCost'); c = c.get('total') if isinstance(c, dict) else c
                if isinstance(c, (int, float)): cost[base] = round(c / TASKS, 2)
                if m.get('isOpenWeights'): opened.append((base, m['releaseDate']))
    return rel, tb, cost, eff, opened


def best_open(tb, cost, opened):
    """차트에 한 줄로 잇는 오픈 웨이트 — 그보다 싼 것들보다 점수가 높은 모델만, 싼 순서로"""
    out = []
    for n, d in sorted((x for x in opened if cost.get(x[0], 0) >= .1 and tb[x[0]] >= 20), key=lambda x: cost[x[0]]):
        if not out or tb[n] > out[-1][2]: out.append([re.sub(r' \d{4}$', '', n), d, tb[n], cost[n]])   # 이름 끝의 날짜(1017)는 뗀다
    return out


store = json.load(open(STORE, encoding='utf-8')) if os.path.exists(STORE) else {'release': {}}
store.pop('tb4', None)      # 4.0 점수와 섞지 않는다
store.setdefault('tb41', {})
try:
    rel, tb, cost, eff, opened = fetch()
    if len(rel) < 20: raise ValueError(f'출시일이 {len(rel)}개뿐 — 페이지 구조가 바뀐 듯')   # 4.1 페이지는 모델이 30개 안팎이다
    store['release'].update(rel)
    for k, v in tb.items(): store['tb41'][k] = v
    if tb: store.update(cost41=cost, effort41=eff, opened=[n for n, _ in opened], open41=best_open(tb, cost, opened))
    if not tb: print('::warning::Artificial Analysis 에서 점수를 하나도 못 읽었다 — 항목 이름이 바뀐 듯')
except Exception as e:
    print(f'::warning::Artificial Analysis 를 못 읽어 지금 models.json 으로 그린다 — {e}')
REL, TB = store['release'], store['tb41']
COST, OPENED, LINE = store.get('cost41', {}), store.get('opened', []), store.get('open41', [])

s = open(INDEX, encoding='utf-8').read()
NOTES = {}
for t in TOOL_SRC:
    try: NOTES[t] = tool_text(t)
    except Exception as e:
        NOTES[t] = ''
        print(f'::warning::{t} 목록을 못 읽어 지난 기록만 본다 — {e}')
SEEN = store.setdefault('tool', {})   # 한 번 들어온 모델은 남긴다 — 목록을 못 읽은 날 「아직」으로 돌아가지 않게


def in_notes(tool, name, head):
    """노트에 모델 이름이 나왔나. 「GPT-6 Sol and Luna」, 「GPT-6-Astra」, 「Opus 5.5」 모양을 다 받는다"""
    bare = name[len(head):] if head and name.startswith(head) else name
    m = re.match(r'([\d.]+)\s*(.*)$', bare)
    if head == 'Claude ':
        pat = r'\b' + re.escape(bare) + r'(?![\d]|\.\d)'
    elif m:
        ver, fam = m.group(1), m.group(2).replace(' Preview', '')
        pat = re.escape(head.strip().rstrip('-')) + r'[- ]?' + re.escape(ver) + r'(?!\d|\.\d)' + (r'[^.<]{0,24}?\b' + re.escape(fam) + r'\b' if fam else '')
    else:
        return False
    return re.search(pat, NOTES[tool]) is not None


D = dt.date.fromisoformat

out_groups, recent, missing, latest = [], [], [], []
for co, col, tk, tool, head, lines in LINES:
    taken = set()
    groups = []
    for ln, pat in lines:
        rx = re.compile(pat)
        pts, same = {}, {}
        for name, d in REL.items():
            m = rx.match(name)
            if not m: continue
            taken.add(name)
            sh = next(g for g in m.groups() if g)
            same.setdefault(sh, []).append(name)
            if sh not in pts or d < pts[sh][0]: pts[sh] = (d, name)   # 같은 표기(Qwen3.7 Max·Plus, V4 Pro·Flash)는 처음 나온 하나만
        pts = sorted((D(d), sh, nm) for sh, (d, nm) in pts.items())
        if pts and pts[-1][0] >= FROM: groups.append((ln, pts, same))
    if head:   # 라인 규칙에 안 걸린 새 이름
        new = sorted((D(d), n[len(head):], n) for n, d in REL.items()
                     if n.startswith(head) and n not in taken and (TODAY - D(d)).days <= NEWNAME and '(' not in n)
        if new: groups.append(('새 이름', new, {}))
    else:
        heads = tuple(l[4] for l in LINES if l[4])
        groups += [(n, [(D(REL[n]), n, n)], {}) for n, v in sorted(TB.items(), key=lambda x: -x[1])
                   if v >= GOOD and n in REL and D(REL[n]) >= FROM and n not in taken and not n.startswith(heads)]
    if not groups: continue
    rows = []
    for ln, pts, same in groups:
        pts = [p for p in pts if p[0] >= FROM]
        d, sh, nm = pts[-1]
        recent += [(co, n) for dd, _, n in pts if (TODAY - dd).days <= RECENT]
        sc = max((TB[n] for n in same.get(sh, [nm]) if n in TB), default=None)   # 표기가 같은 이름 중 최고 점수
        names = same.get(sh, [nm])
        # 가중치가 실제로 공개됐나는 Artificial Analysis 표시를 따른다. line 은 차트의 오픈 웨이트 선에 든 것
        state = 'line' if any(x[0] in names for x in LINE) else 'open' if any(n in OPENED for n in names) else ''
        if tk:
            latest.append((nm, d))
            if nm in SEEN.get(tk, []) or in_notes(tk, nm, head):
                SEEN[tk] = sorted({*SEEN.get(tk, []), nm})
                state = 'ok'
            else: state = 'no'; missing.append((nm, tool))
        row = {'ln': ln, 'nm': nm.replace('Claude ', ''), 'd': d.isoformat(), 'sc': sc, 'tool': state,
               'dots': [[dd.isoformat(), s_, n] for dd, s_, n in pts]}
        best = next((n for n in names if n in COST and TB.get(n) == sc), None)
        row['c'] = COST.get(best)
        if tk: row['e'] = store.get('effort41', {}).get(best, '')   # 차트 값(MD)을 손으로 넣기 전에는 이 점 하나로 그린다
        rows.append(row)
    out_groups.append({'co': co, 'tool': tool, 'c': col, 'rows': rows})

# 실행 기록에 남기는 한 줄 — 지난 2주에 주력 모델을 바꾼 회사, 아직 내 도구에 없는 최신 모델
big3 = [c for c, *_ in LINES[:3]]
cos = [c for c in big3 if any(r[0] == c for r in recent)]
if len(cos) == 3: lead = '지난 2주에 세 회사가 모두 새 모델을 냈어요.'
elif cos: lead = f'지난 2주에 {", ".join(cos)} 가 새 모델을 냈어요.'
else: lead = '지난 2주에 세 회사의 새 모델은 없어요.'
fresh_missing = [(n, t) for n, t in missing if any(n == r[1] for r in recent)]
if len(fresh_missing) == 1:
    n, t = fresh_missing[0]; lead += f' {n.replace("Claude ", "")} 은 아직 {t} 에 없어요.'
elif fresh_missing:
    lead += ' ' + ', '.join(f'{n.replace("Claude ", "")}({t})' for n, t in fresh_missing) + ' 은 아직 내 도구에 없어요.'

# 줄마다 한 모델 — 커밋에서 무엇이 바뀌었는지 보이게. 「<」 는 태그로 읽히지 않게 바꿔 쓴다
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
data = ',\n'.join('{' + f'"co":{J(g["co"])},"tool":{J(g["tool"])},"c":{J(g["c"])},"rows":[\n' + ',\n'.join(map(J, g['rows'])) + ']}' for g in out_groups)
BLOCK = f'''<!--MODELS-STATUS--><!-- scripts/update_models.py 가 매시 다시 쓴다. 손으로 고치지 말 것 -->
<script type="application/json" id="mstat">{{"asof":"{TODAY.isoformat()}","open":{J(LINE)},"groups":[
{data}]}}</script>
<!--/MODELS-STATUS-->'''

a, b = s.index('<!--MODELS-STATUS-->'), s.index('<!--/MODELS-STATUS-->') + len('<!--/MODELS-STATUS-->')
out = s[:a] + BLOCK + s[b:]

# 30일 안에 나온 세 회사 최신 모델이 차트(MD)에 없으면 손으로 넣을 때
absent = [n.replace('Claude ', '') for n, d in latest if (TODAY - d).days <= 30 and f'["{n.replace("Claude ", "")}",' not in out]
if absent: print(f'::warning::차트(MD)에 없는 새 모델 — {", ".join(absent)}')

changed = out != s
if changed: open(INDEX, 'w', encoding='utf-8').write(out)
json.dump(store, open(STORE, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
print(f'모델 현황: 줄 {sum(len(g["rows"]) for g in out_groups)}개, 바뀜 {changed}. {lead}')
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f: f.write(f'models_changed={"true" if changed else "false"}\n')
