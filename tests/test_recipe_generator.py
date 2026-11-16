import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from recipe_generator import (  # noqa: E402
    generate_upcycling_recipe,
    inspect_api_key,
    recipe_to_markdown,
)


def good_recipe():
    return {
        "concept": "데님 미니 토트백",
        "difficulty": "초급",
        "materials": ["청바지", "가위", "시침핀"],
        "steps": [{"step_number": i, "title": f"제목{i}", "description": f"설명{i}"} for i in range(1, 5)],
        "image_prompt": "A denim tote bag on a wooden table.",
        "precautions": ["가위 조심"],
    }


def ok(payload):
    return SimpleNamespace(text=payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False))


def api_error(code, message="boom", status="ERR"):
    return errors.ClientError(code, {"error": {"code": code, "message": message, "status": status}})


class FakeClient:
    """호출할 때마다 outcomes를 순서대로 꺼내 응답을 주거나 예외를 던지는 가짜 클라이언트."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.models_used = []
        self.models = SimpleNamespace(generate_content=self._call)

    def _call(self, model, contents, config):
        self.models_used.append(model)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def run(client, models=("m1", "m2")):
    return generate_upcycling_recipe(client, "청바지", "가방", models=models)


def test_success():
    result = run(FakeClient(ok(good_recipe())))
    assert result.recipe and result.error is None and len(result.recipe["steps"]) == 4


def test_code_fence_and_string_lists_are_repaired():
    payload = good_recipe()
    payload["steps"] = json.dumps(payload["steps"], ensure_ascii=False)
    text = "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"
    assert run(FakeClient(ok(text))).recipe is not None


def test_bad_output_tries_next_model_then_reports_error():
    broken = good_recipe()
    broken["steps"] = broken["steps"][:3]
    client = FakeClient(ok(broken), ok("{잘린 응답"))
    result = run(client)
    assert result.recipe is None and client.models_used == ["m1", "m2"] and result.error


def test_bad_output_then_good_output_on_next_model():
    result = run(FakeClient(ok("not json"), ok(good_recipe())))
    assert result.recipe is not None


def test_empty_text():
    assert "비어" in run(FakeClient(SimpleNamespace(text=None)), models=("m1",)).error


def test_empty_input_does_not_call_api():
    result = generate_upcycling_recipe(FakeClient(), "  ", "")
    assert result.recipe is None and "입력" in result.error


def test_quota_error_falls_through_to_next_model():
    client = FakeClient(api_error(429, "Quota exceeded"), ok(good_recipe()))
    result = run(client)
    assert result.recipe is not None and client.models_used == ["m1", "m2"]


def test_quota_error_on_all_models():
    result = run(FakeClient(api_error(429), api_error(429)))
    assert result.recipe is None and "429" in result.error and not result.key_problem


def test_invalid_key_stops_immediately_and_flags_key_problem():
    client = FakeClient(api_error(400, "API key not valid. Please pass a valid API key.", "INVALID_ARGUMENT"))
    result = run(client)
    assert result.key_problem and "API 키" in result.error and client.models_used == ["m1"]


def test_forbidden_is_key_problem():
    result = run(FakeClient(api_error(403, "Your API key was reported as leaked.")), models=("m1",))
    assert result.key_problem and "403" in result.error


def test_server_error_and_other_codes():
    assert "503" in run(FakeClient(errors.ServerError(503, {"error": {"message": "overloaded"}}), api_error(503))).error
    assert "418" in run(FakeClient(api_error(418, "teapot")), models=("m1",)).error


def test_network_error_is_reported():
    class ConnectError(Exception):
        pass

    result = run(FakeClient(ConnectError("no route")), models=("m1",))
    assert result.recipe is None and "연결" in result.error


def test_inspect_key_ok_and_cleaned():
    key = "AIza" + "x" * 35
    assert inspect_api_key(f'  "{key}"\n') == (key, [])


def test_inspect_key_detects_mistakes():
    assert inspect_api_key("") == ("", [])
    _, placeholder = inspect_api_key("AIza여기에_본인_키")
    assert len(placeholder) == 2
    _, other = inspect_api_key("sk-ant-" + "b" * 60)
    assert "Gemini" in other[0]


def test_markdown_export():
    text = recipe_to_markdown(good_recipe())
    assert text.startswith("# 데님 미니 토트백") and "4. **제목4**" in text


@pytest.mark.parametrize("n", [1, 2])
def test_schema_object_is_accepted_by_sdk(n):
    """response_schema로 쓰는 pydantic 모델이 SDK 설정 객체로 만들어지는지 확인."""
    from google.genai import types
    from recipe_generator import Recipe

    cfg = types.GenerateContentConfig(response_mime_type="application/json", response_schema=Recipe)
    assert cfg.response_schema is Recipe
