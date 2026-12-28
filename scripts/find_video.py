# -*- coding: utf-8 -*-
"""공식 발표 글에 박힌 데모 영상을 찾는다 — 글에서 맨 먼저 나오는 것 하나. 토큰 0.
언론 기사와 개인 블로그는 안 본다(광고와 관련 글 영상이 잡힌다). 찾으면 주소, 글에 영상이 없으면 '', 글을 못 받으면 None."""
import html, json, re, struct, subprocess, urllib.request

SITES = re.compile(r'^https?://(?:[\w-]+\.)*(?:openai\.com|chatgpt\.com|anthropic\.com|claude\.com|claude\.dev|blog\.google|deepmind\.google|googleblog\.com|'
                   r'antigravity\.google|developer\.chrome\.com|elevenlabs\.io)/')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36'
PAT = re.compile(r'(?:video-id="|data-youtube-id="|youtube(?:-nocookie)?\.com/embed/)(?P<yt>[\w-]{11})(?![\w-])'
                 r'|(?P<vm>https://player\.vimeo\.com/video/\d+(?:\?h=\w+)?)'
                 r'|(?:video-url="|<video[^>]*? src="|<source[^>]*? src="|"src":"|og:video" content=")(?P<mp4>https://[^"\s<>]+?\.(?:mp4|webm))')
DECO = re.compile(r'cover|poster|background|[-_]bg\b|loop', re.I)   # 장식으로 도는 영상

def fetch(u, t=30, *h):
    try: return subprocess.run(['curl', '-sL', '--max-time', str(t), '-A', UA, *h, u], capture_output=True, encoding='utf-8', errors='replace', timeout=t + 5).stdout
    except Exception: return ''

def pick(x):
    x = html.unescape(x.replace('\\u002F', '/').replace('\\/', '/').replace('\\"', '"').replace('\\u0026', '&'))
    for m in PAT.finditer(x):
        if m['yt']: return 'https://www.youtube.com/watch?v=' + m['yt']
        if m['vm']: return m['vm']
        if not DECO.search(m['mp4'].rsplit('/', 1)[-1]): return m['mp4']
    return ''

def find(u):
    if not SITES.match(u): return ''
    x = fetch(u)
    if len(x) < 5000 or 'Just a moment' in x[:2000]: x = fetch('https://r.jina.ai/' + u, 60, '-H', 'X-Return-Format: html')   # openai.com 은 봇을 막아 읽기 서비스로 받는다
    return pick(x) if len(x) > 5000 else None

def part(u, a, n):
    r = urllib.request.Request(u, headers={'User-Agent': UA, 'Range': f'bytes={a}-{a + n - 1}'})
    with urllib.request.urlopen(r, timeout=20) as f: return f.read(n) if f.status == 206 or not a else b''

def length(v):
    """영상 길이(초). 모르면 0 — webm, 페이지를 안 주는 곳"""
    try:
        if 'youtube.com' in v:
            m = re.search(r'"lengthSeconds":"(\d+)"', fetch(v)); return int(m[1]) if m else 0
        if 'vimeo.com' in v: return int(json.loads(fetch('https://vimeo.com/api/oembed.json?url=' + urllib.request.quote(v, safe='')))['duration'])
        p = 0   # mp4 는 덩이(atom)를 건너뛰며 길이가 적힌 moov 만 읽는다
        for _ in range(12):
            h = part(v, p, 16); n = struct.unpack('>I', h[:4])[0]
            if n == 1: n = struct.unpack('>Q', h[8:])[0]
            if h[4:8] == b'moov':
                b = part(v, p, 400); k = b.index(b'mvhd') + 4
                unit, d = struct.unpack('>IQ', b[k + 20:k + 32]) if b[k] else struct.unpack('>II', b[k + 12:k + 20])
                return round(d / unit)
            if n < 8: return 0
            p += n
    except Exception: pass
    return 0

if __name__ == '__main__':   # 시험: python scripts/find_video.py <주소> …
    import sys
    for u in sys.argv[1:]: v = find(u); print(u, '→', v, v and length(v))
