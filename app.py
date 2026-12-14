"""업사이클링 레시피 생성기 - Streamlit 앱 진입점 (실행: streamlit run app.py)."""

import os
import time

import streamlit as st
from google import genai
from google.genai import types

from recipe_generator import (
    MAX_GARMENT_LEN,
    MAX_GOAL_LEN,
    MODELS,
    SKILL_LEVELS,
    generate_upcycling_recipe,
    inspect_api_key,
    recipe_to_markdown,
)

MAX_REQUESTS_PER_SESSION = 10  # 무료 한도를 한 사람이 다 쓰지 않도록 하는 안전장치
COOLDOWN_SECONDS = 8           # 무료 티어의 '분당 요청 수' 제한을 넘지 않도록 요청 사이에 두는 간격

st.set_page_config(page_title="업사이클링 레시피 생성기", page_icon="🧵", layout="centered")


def read_setting(name: str) -> str:
    """Streamlit Secrets를 우선 사용하고, 없으면 환경변수에서 찾습니다."""
    try:
        return str(st.secrets[name])
    except (KeyError, FileNotFoundError):
        return os.environ.get(name, "")


@st.cache_resource
def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60_000))


def render_recipe(recipe: dict) -> None:
    st.subheader(recipe["concept"])
    st.caption(f"맞춤 난이도: {recipe['difficulty']}")

    st.markdown("#### 🧰 준비물")
    for item in recipe["materials"]:
        st.markdown(f"- {item}")

    st.markdown("#### ✂️ 만드는 순서")
    for step in recipe["steps"]:
        with st.container(border=True):
            st.markdown(f"**{step['step_number']}단계. {step['title']}**")
            st.write(step["description"])

    if recipe["precautions"]:
        st.markdown("#### ⚠️ 주의사항")
        for tip in recipe["precautions"]:
            st.warning(tip)

    with st.expander("🖼️ 완성품 이미지 프롬프트 (텍스트 복사 전용 — 이미지 생성 AI에 붙여넣기)"):
        st.code(recipe["image_prompt"], language=None, wrap_lines=True)

    st.download_button(
        "📥 레시피 저장하기 (.md)",
        data=recipe_to_markdown(recipe),
        file_name="upcycling-recipe.md",
        mime="text/markdown",
    )


st.title("🧵 업사이클링 레시피 생성기")
st.write("안 입는 옷의 종류, 바느질 실력, 만들고 싶은 결과물을 알려주면 맞춤형 4단계 DIY 레시피를 만들어 드려요.")
st.caption("무료 Gemini API로 동작하며 입력 내용은 저장되지 않습니다. 단, Google 무료 티어 정책상 개인정보는 입력하지 마세요.")

api_key, key_problems = inspect_api_key(read_setting("GEMINI_API_KEY"))
if not api_key:
    st.error("GEMINI_API_KEY가 설정되지 않았습니다. Streamlit **Settings → Secrets**(또는 `.streamlit/secrets.toml`)를 확인해 주세요.")
    st.stop()
for problem in key_problems:
    st.warning(problem)

# 선택 사항: Secrets에 GEMINI_MODEL을 넣으면 그 모델을 가장 먼저 시도합니다.
preferred = read_setting("GEMINI_MODEL").strip()
models = ([preferred] if preferred else []) + [m for m in MODELS if m != preferred]

st.session_state.setdefault("request_count", 0)
st.session_state.setdefault("last_request_at", 0.0)

with st.form("recipe_form"):
    garment = st.text_input("버릴 옷 종류", max_chars=MAX_GARMENT_LEN, placeholder="예: 와이드 청바지")
    skill_level = st.radio(
        "나의 바느질 실력 (난이도 선택)",
        options=SKILL_LEVELS,
        horizontal=True,
        help="선택한 실력에 맞춰 재봉 기법과 도구 난이도가 달라져요.",
    )
    goal = st.text_area(
        "업사이클링 목표",
        max_chars=MAX_GOAL_LEN,
        placeholder="예: 여름용 미니 토트백으로 만들고 싶어요.",
    )
    submitted = st.form_submit_button("레시피 만들기", type="primary")

remaining = max(0, MAX_REQUESTS_PER_SESSION - st.session_state["request_count"])
st.caption(f"이번 세션 남은 생성 횟수: {remaining}/{MAX_REQUESTS_PER_SESSION}회 · 요청 간격 {COOLDOWN_SECONDS}초")

if submitted:
    wait = COOLDOWN_SECONDS - (time.time() - st.session_state["last_request_at"])
    if not garment.strip() or not goal.strip():
        st.warning("옷 종류와 업사이클링 목표를 모두 입력해 주세요.")
    elif st.session_state["request_count"] >= MAX_REQUESTS_PER_SESSION:
        st.warning(f"한 번 접속에서 만들 수 있는 레시피는 {MAX_REQUESTS_PER_SESSION}개까지예요. 페이지를 새로고침한 뒤 다시 시도해 주세요.")
    elif wait > 0:
        st.warning(f"무료 한도를 아끼기 위해 {int(wait) + 1}초 뒤에 다시 눌러 주세요.")
    else:
        st.session_state["request_count"] += 1
        st.session_state["last_request_at"] = time.time()
        with st.spinner(f"'{skill_level}' 난이도에 맞춰 레시피를 디자인하는 중이에요..."):
            st.session_state["result"] = generate_upcycling_recipe(
                get_client(api_key),
                garment,
                goal,
                skill_level=skill_level,
                models=models,
            )

# 결과는 session_state에 저장해 두므로, 화면이 다시 그려져도 API를 재호출하지 않습니다.
result = st.session_state.get("result")
if result:
    if result.error:
        st.error(result.error)
        if result.key_problem:
            st.info(
                "**해결 방법**\n\n"
                "1. [Google AI Studio](https://aistudio.google.com/app/apikey)에서 키가 살아 있는지 확인하고, 필요하면 **Create API key**로 새 키를 만드세요.\n"
                "2. 키가 GitHub 등에 노출된 적이 있다면 자동 차단될 수 있어요. 새 키를 쓰세요.\n"
                "3. 새 키를 Streamlit **Settings → Secrets**에 큰따옴표로 감싸 붙여넣고 저장한 뒤, **Reboot app**을 누르세요."
            )
    else:
        render_recipe(result.recipe)
