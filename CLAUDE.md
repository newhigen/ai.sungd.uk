# ai.sungd.uk

Claude Code, Codex, Antigravity 에서 쓰는 모델의 점수와 비용, 새로 나온 모델을 한 화면에 보여 준다. 단일 정적 HTML, 빌드 없음.

## 실행

```sh
python3 -m http.server   # 로컬 확인
./check.sh                # PR 전 검사 — 인라인 스크립트 문법, 구간 표식, JSON, scripts/*.py
```

## 어디를 고치나

```
index.html    전부 (화면, 스타일, 스크립트)
models.json   모델 출시일, Terminal-Bench 4.1 점수, 내 도구에 들어온 모델. update_models.py 가 쌓는다
news.json     소식 탭 원본. 6주치. save_news.py 만 고친다. 탭을 열 때 브라우저가 받는다
news_old.json 6주가 지난 소식(8/24 부터). save_news.py 가 news.json 에서 옮긴다. 「전체」를 누를 때만 받는다
scripts/      update_models.py — Artificial Analysis 출시일과 점수, 세 도구의 노트와 모델 목록을 읽어 `#mstat` JSON 을 다시 쓴다
              소식 — collect_news.py(수집) → judge.py news(news_prompt.md) → save_news.py(news.json 에 쌓음). 그리기는 index.html
              빈 요약 — fill_sum.py(원문 다시 받기) → judge.py sum(sum_prompt.md) → fill_sum.py save. 원문 받기는 body.py
              HN 반응 — hn_talk.py(모으기) → judge.py talk(talk_prompt.md) → hn_talk.py save(news.json 의 talk)
              도구 노트와 중요도 — tools.py(세 도구 새 기능을 tools.json 에) → judge.py rate(rate_prompt.md, 소식과 노트에 imp 1~3) → tools.py save
```

## 배포

GitHub Pages 가 main 루트를 그대로 서빙한다.

- `daily-update.yml` — 매시 5분. 모델 현황과 소식. 새 글이 문턱을 넘었을 때만 Claude API 를 부른다(`scripts/judge.py`).
- `models.yml` — 시간마다 세 번. 모델 현황만. GitHub 이 예약을 많이 건너뛰어 걸릴 기회를 늘린 것이다.

판단은 `scripts/judge.py` 가 Claude API 를 바로 부른다. 돈은 Claude Max 에 딸린 API 크레딧(달마다 100달러, 이월 없음)에서 나가고 구독 한도는 안 쓴다. 이 크레딧은 `claude -p` 에는 못 쓴다.
인증은 키 없이 Workload Identity Federation — Claude Console 의 규칙 `ai-sungd-uk` 가 이 저장소 `main` 에서 도는 실행만 받는다. 그래서 다른 브랜치에서 `workflow_dispatch` 로 돌리면 판단만 실패한다. ID 넷은 repo Secrets `ANTHROPIC_*` 에 있다(비밀값은 아니다).
한 번에 든 토큰과 돈은 실행 기록에 `news: …, $0.05` 꼴로 찍힌다.

## ⚠ 경고

- `feat` 커밋은 본문에 `EN: <영어 제목>` 한 줄을 적는다(32자 안쪽). sungd.uk 영문 홈의 로그가 읽고, 없으면 그 커밋은 영문에 안 나온다.
- 구간 표식(`<!--MODELS-STATUS-->`)은 스크립트가 경계로 쓴다. 그대로 둔다.
- 탭은 모델, 소식, 회사별 셋이다. 첫 화면은 모델이다.
- 「모델」 탭의 차트 값(MD)은 손으로 갱신한다. 차트는 회사마다 한 색 한 줄이고(색은 `CC`), 줄은 값마다 그 회사에서 점수가 가장 높은 모델을 이은 것이다(`LINE`, 여는 때 계산). 줄에 못 든 모델은 이름 없는 옅은 점이고, 목록에서 고르면 그 모델의 effort 줄이 나온다. 세로축은 40점 위를 넓게 그리고(`up`) 끝은 최고 점수에 맞춘다. 오픈 웨이트 선(보라)과 「그 밖」의 회색 점은 손대지 않는다 — `update_models.py` 가 매시 점수, 비용, 공개 여부를 읽어 `#mstat` 에 넣는다. 모델 하나를 고르면 점 크기가 effort 이고 크기표는 `EF` 다(새 effort 이름이 나오면 여기 넣는다). 공개 여부는 회사로 짐작하지 말고 Artificial Analysis 의 `isOpenWeights` 를 따른다. 세 회사 최신 모델이 MD 에 없으면 가장 높은 effort 의 점 하나로 저절로 먼저 뜨고(비용이 없으면 「차트에 없어요」), 30일 안에 나온 것이면 `update_models.py` 가 실행 기록에 경고를 남긴다. 값은 Artificial Analysis 「Score vs. Cost per Task」 점 툴팁으로 읽는다(데이터 내려받기는 유료).
- `update_models.py` 는 값만 쓴다. 목록, 달마다 나온 모델, 「어제 (금)」 같은 날짜는 `index.html` 이 여는 때 그린다 — 예약이 건너뛰어도 날짜가 안 틀린다.
- 「모델」 탭 스타일은 모두 `#models` 로 시작한다. 짧은 클래스 이름이 소식 탭과 겹치지 않게 하려는 것이다.
- 모델 현황의 라인은 `update_models.py` 의 `LINES` 정규식으로 묶는다. 규칙에 안 걸리는 세 회사의 새 이름은 「새 이름」 줄로 뜨니, 보이면 `LINES` 에 넣는다. 「그 밖」은 규칙에 없어도 점수가 45(`GOOD`)를 넘으면 제 이름으로 한 줄이 선다. 그 아래 모델은 알릴 만할 때만 `LINES` 에 넣는다(Muse Glimmer).
- 「소식」 탭은 누구에게나 보인다. 본 글 체크와 이 기기 Now 로 여는 그림 설명은 주인(`sd_owner` 쿠키, 어느 sungd.uk 사이트든 `?me=1` 로 한 번 열면 심긴다)에게만 보인다. 주인 구독이 바뀌면 `scripts/news_prompt.md` 의 표를 고친다.
- AI 비서 서비스(피클, Instinct, 뮤즈, 버드)는 빙 뉴스 검색에서 제목에 이름이 든 기사만 받는다(`collect_news.py` 의 `SVC`). 한 번에 넷까지, 지난 3일에 가른 기사와 제목 낱말이 절반 넘게 겹치면 뺀다. 이것만 새로 있으면 하루에 한 번만 판단한다. 제목 규칙(인터뷰, 이용자 수)으로 미리 거르는 건 시험해 보고 버렸다 — 「써 볼 것」까지 걸렸다.
- Google 공식 글은 Gemini 와 DeepMind 블로그 피드에서 다 받고, 무엇을 남길지는 판단이 정한다. 제목 규칙(`GOOG`)은 바로 판단을 부를지만 정한다. 빠진 글을 다시 채우려면 workflow 를 `google_days` 로 돌린다. 긱뉴스의 공식 도메인 글은 점수를 안 본다.
- Anthropic 공식 글은 anthropic.com/news 와 claude.com/resources/articles(제품 글) 두 곳에서 받는다. 본문은 공식 글 1만 2천 자, 그 밖 6천 자, 비서 기사 3천 자까지 판단에 넘긴다. 무엇을 남길지는 `news_prompt.md` 에 있다.
- 화면은 터미널 테마고 어두운 화면이 기본이다. 날짜 옆 단추(`.mode`)가 `html.lt` 를 붙이면 밝아지고 고른 것은 `localStorage` 의 `mode` 에 남는다. 색은 어디서나 `light-dark(밝은 값, 어두운 값)` 짝으로 적는다(`update_models.py` 의 회사 색도). 강조색은 `:root` 의 `--acc` 만 바꾸면 `--tint`, `--sel` 까지 따라온다. 다만 기준 고르기의 화살표(둘)와 favicon, `theme-color` 는 색이 박혀 있어 따로 고친다. 소식 제목의 명령은 그릴 때 고른 값으로 만든다(`opt`).
- 움직임은 `index.html` 의 `FX` 한곳에 모은다. 소식은 `#news` 가 다시 그려지는 것을 보고 스스로 잇고, 차트는 `draw()` 가 `FX.look`, `FX.play` 를 부른다. 점과 선의 `data-k`, `data-w` 가 앞뒤 그림을 짝짓는 이름이니 지우지 않는다. 「동작 줄이기」면 전부 꺼진다.
- 소식은 시간순 목록이고, 같은 흐름(`thread`)의 글을 제목 앞 세로선으로 잇는다. 흐름 색은 `index.html` 의 `HUE` 에 이름으로 붙여 둔다. 새 흐름이 생기면 먹색으로 나오니 색을 하나 넣는다. 흐름마다 드는 글과 안 드는 글은 `news_prompt.md` 의 `thread` 표가 정한다. 이름이나 범위를 바꾸면 그 표, `HUE`, 이미 쌓인 `news.json` 과 `news_old.json` 을 같이 고친다(판단은 새 글에만 붙인다).
- 목록에는 요약(`s`)의 둘째 줄이 바로 보인다. 올리면 세 줄이 카드로 뜨고 누르면 원문이 열린다. 폰은 호버가 없어 누르면 펼쳐진다. 요약과 흐름은 판단(`news_prompt.md`)이 원문 본문을 읽고 쓴다. 흐름 이름은 `news.json` 에 있는 것을 글자 그대로 다시 쓴다.
- 본 글 체크는 글 `key` 로 `seen.sungd.uk`(`seen/`, Cloudflare Worker + Durable Object)에 있다. 비밀이 아니라 공개된 글의 key 뿐이다. `key` 를 바꾸면 체크가 풀린다. 「안 본 글」 단추(주인만)와 정렬(최신순, 오래된순, 점수순)은 그 기기의 `localStorage`(`news-unseen`, `news-ord`)에 남는다. 올리기는 `cd seen && npx wrangler deploy`, 로그인은 `--scopes` 로 좁힌다(`account:read user:read workers_scripts:write workers_kv:write workers_routes:write zone:read`).
- 나중에 읽으려고 담은 글(`later`)도 같은 서버에 담은 때와 함께 있다. 글은 안 봄, 봄, 나중에 셋 중 하나이고 `put(keys, 상태)` 하나로만 바꾼다. 담으면 「안 본 글」에서 빠지고, 체크하면 「나중에」에서 빠진다. PC 는 책갈피, 손으로 쓰는 기기는 오른쪽으로 밀기(`touch-action: pan-y` 가 있어야 세로 스크롤과 안 부딪힌다). 「나중에」 탭은 주인만 보이고, 기간과 상관없이 다 보이게 없는 글이 있으면 `news_old.json` 을 받는다. 서버 응답을 바꿀 때는 옛 페이지도 읽게 `v` 로 가르고, 서버를 페이지보다 먼저 올린다.
- 카드의 「HN 반응」(`talk`)은 `scripts/hn_talk.py` 가 붙인다. 글이 올라오고 3시간이 지나 댓글이 100개(하루가 지났으면 20개)를 넘은 HN 글(지난 7일)에, 18시간 전에 붙인 것은 하루가 지나고 댓글이 20% 넘게 늘었으면 한 번 더(댓글은 3시간에 28%, 12시간에 76%, 24시간에 94% 쌓인다), 한 실행에 15개까지. 예약이 반나절씩 건너뛰어(실측 5~18시간 간격) 4일이면 놓칠 수 있어 7일로 늘렸다. HN 에서 들어오지 않은 글(공식 블로그, 긱뉴스)도 같은 주소의 HN 토론을 찾아 붙이고 `hn` 을 채운다. 판단(`talk_prompt.md`, `judge.py`)은 무엇에 대한 찬반인지(`about`), 입장 이름과 찬반(`st`, p 찬성 m 중립 c 반대), 줄기마다 한 줄만 쓰고, 공감(HN 이 위에 놓은 순서), 갈림(30위 밖인데 답글 8개 넘음), 큰 논쟁(답글이 가장 많은 줄기)과 비율은 스크립트가 센다. 대표 댓글(`picks`)의 `s` 는 `sides` 번호이고 -1 이면 어느 편도 아니다. `about` 이 비면 찬반이 아닌 글이라 입장마다 한 칸으로 그린다. 화면의 이름은 「공감 많음」, 「반응 엇갈림」, 「답글 최다」다. HN 은 추천 수를 안 주므로 공감을 센 수처럼 쓰지 않는다. HN 은 댓글 점수를 공개하지 않아 순서를 대신 쓴다. 판단이 돌았는데 답이 틀리면 `talk: {}` 로 두고 다시 부르지 않는다. 한도나 오류로 판단이 아예 안 돌았으면 비워 두고 다음 실행에서 다시 묻는다(2026-12-17 한도에 걸린 둘이 빈 반응으로 굳었다).
- 흐름은 위 이름 단추로만 거른다. 왼쪽 선은 안 눌린다.
- `line` 은 「이름 — 설명」으로 쌓는다. 화면은 대시를 빼고 이름만 굵게 그린다.
- 펼친 판의 「그림 설명 만들기」는 그 기기의 Now(`/aiexplain`, 맥 8900, 윈도우 8950, now-web `ai_explain.py`)가 원문을 그림 페이지로 만든다. Now 는 `https://ai.sungd.uk` 출처의 JSON 요청만 받는다. Now 가 안 닿으면(폰, 다른 기기, Chrome 로컬 네트워크 권한 없음) 「설명 프롬프트 복사」가 대신 뜬다.
- 「데모 영상 보기」(`video`)는 `scripts/find_video.py` 가 공식 글에 박힌 첫 영상을 찾은 것이다. 토큰 0. 언론 기사와 개인 블로그는 안 본다. 지난 것까지 채우려면 `VIDEO_ALL=1 python scripts/save_news.py`. 제목 옆에 붙는 길이는 `vsec`(초)이고, 0 이면 「영상」이라고 적는다.
- 모든 카드에 「바로 써 보기」와 「그림 설명 만들기」가 나란히 있다. 「바로 써 보기」는 같은 Now 의 `/personal.html#new?eng=…&say=…` 를 새 탭으로 연다. 프롬프트를 채우기만 하고 보내는 것은 사람이 누른다. Now 는 8900(맥)과 8950(윈도우)에서 찾고, 안 닿으면 프롬프트를 복사한다.
- 「회사별」 탭(`#!co`)은 소식과 같은 판(`#news`)을 칸으로 그린다. 날짜 줄 × 회사 칸(Anthropic, OpenAI, Google, 그 밖)에 소식과 세 도구의 새 기능(`tools.json`)을 섞고, 칸 안은 중요도(`imp`) 순이다. 3 은 옅은 파랑 바탕에 굵게, 2 는 회색 바탕, 1 은 옅은 글씨(2026-12-16 시안 다3 으로 정함). 소식 탭은 시간순 목록 그대로다.
- 중요도는 `rate_prompt.md` 가 주인이 실제로 쓰는 것(auto mode, workflow, 훅)에 맞춰 매긴다. 판단 전인 도구 노트는 영어 원문뿐이라 화면에 안 보인다. 도구 노트는 Claude Code 「Added」 줄, Codex 정식 릴리스의 New Features, Antigravity 「Added」 줄만 받고 관리자, gateway, 클라우드 공급자 줄은 `tools.py` 의 `SKIP` 이 뺀다. 해 본 것 체크는 본 글 체크와 같은 칸(`seen.sungd.uk`)이라 두 탭이 같이 움직인다. 같은 기능이나 모델 출시를 다룬 도구 노트와 소식은 판단이 `same` 으로 짝을 지어 함께 체크된다.
- 홈, 「새로 나온 것」, 용도별과 주 1회 큐레이션은 2026-12-12 에 없앴다. 되살리려면 그 커밋 앞의 `index.html`, `scripts/curate_prompt.md`, `daily-update.yml` 을 본다.
