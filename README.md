# 🧵 업사이클링 레시피 생성기

안 입는 옷의 종류와 만들고 싶은 결과물을 입력하면, Google Gemini가 초보자용 4단계 DIY 레시피를 만들어 주는 Streamlit 앱입니다.
**GitHub + Streamlit Community Cloud + Gemini API 무료 티어**만 사용하므로 비용이 들지 않습니다.

## 폴더 구조

```
├── app.py                         # Streamlit 화면 (실행 진입점)
├── recipe_generator.py            # Gemini API 호출 + 응답 검증 로직
├── tests/test_recipe_generator.py # 단위 테스트 (API 키 없이 실행 가능)
├── requirements.txt               # 실행에 필요한 패키지
├── requirements-dev.txt           # 테스트용 패키지 (pytest 포함)
└── .streamlit/secrets.toml.example
```

## 무료 API 키 발급

1. [Google AI Studio API 키 페이지](https://aistudio.google.com/app/apikey)에 구글 계정으로 로그인
2. **Create API key** → 키 복사 (결제 정보 불필요)
3. 어떤 모델을 얼마나 쓸 수 있는지는 [AI Studio의 Rate limit 페이지](https://aistudio.google.com/rate-limit)에서 확인

> 무료 티어는 분당·일일 요청 수가 제한되어 있고, 입력한 내용이 Google 제품 개선에 활용될 수 있습니다. 개인정보는 입력하지 마세요.

## 로컬 실행

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# secrets.toml 을 열어 GEMINI_API_KEY 를 본인 키로 수정

streamlit run app.py
```

## 테스트

```bash
pip install -r requirements-dev.txt
pytest
```

## GitHub에 올리기

```bash
git init
git add .
git status                         # secrets.toml 이 목록에 없는지 꼭 확인!
git commit -m "Initial commit: upcycling recipe app"
git branch -M main
git remote add origin https://github.com/<내-아이디>/<저장소-이름>.git
git push -u origin main
```

> ⚠️ API 키가 한 번이라도 GitHub에 올라갔다면 AI Studio에서 그 키를 삭제하고 새로 발급받으세요.

## Streamlit Community Cloud 배포 (무료)

1. [share.streamlit.io](https://share.streamlit.io)에서 GitHub 계정으로 로그인
2. **Create app** → 위 저장소, 브랜치 `main`, 메인 파일 `app.py` 선택
3. **Advanced settings → Secrets**에 아래 한 줄을 입력

   ```toml
   GEMINI_API_KEY = "AIza..."
   ```
4. **Deploy**

## 문제 해결

| 화면 메시지 | 원인과 해결 |
|---|---|
| `GEMINI_API_KEY가 설정되지 않았습니다` | Streamlit **Settings → Secrets**에 키를 등록하고 저장한 뒤 **Reboot app** |
| `API 키를 거부했어요` / `접근이 거부됐어요(403)` | 키가 틀렸거나 삭제·차단된 상태. AI Studio에서 새 키를 발급해 Secrets를 교체 |
| `무료 사용 한도를 초과했어요(429)` | 무료 한도 소진. 1~2분 뒤 재시도하거나 내일 다시 이용 (한도는 접속자 전체가 공유) |
| `사용할 수 있는 모델을 찾지 못했어요(404)` | 모델 이름이 바뀌었을 수 있음. AI Studio에서 사용 가능한 모델명을 확인해 `recipe_generator.py`의 `MODELS`를 수정하거나 Secrets에 `GEMINI_MODEL`을 추가 |
| `키가 너무 짧아요` / `OpenAI/Anthropic 형식이에요` | 키를 일부만 복사했거나 다른 서비스의 키를 넣은 경우 |

앱에는 접속 한 번당 10개까지, 요청 사이 8초 간격이라는 제한(`MAX_REQUESTS_PER_SESSION`, `COOLDOWN_SECONDS`)이 들어 있습니다.
