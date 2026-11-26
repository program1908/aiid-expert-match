"""Тесты AI-ассистента (backend/assistant.py, POST /api/assistant). Реальный Claude API не вызывается:
в Claude-режиме подставляется фейковый клиент со сценарием ответов (tests/conftest.py запрещает настоящий).
"""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

import backend.assistant as assistant

Q_SIEM = "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"
Q_KZ = "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек"
Q_ML = "Нужен специалист по машинному обучению"
SECRET = "fake-anthropic-key-SECRET-do-not-leak"  # не настоящий ключ: тест проверяет, что строка никуда не утекает


def chat(client, messages, **kw):
    r = client.post("/api/assistant", json={"messages": messages, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def user(text):
    return {"role": "user", "content": text}


# ---------------------------------------------------------------------- офлайн-режим (без ключа)
def test_status_offline_without_key(client):
    s = client.get("/api/assistant/status").json()
    assert s == {"mode": "offline", "model": None, "max_tool_calls": 5, "timeout_s": 30.0, "reason": "no_key"}


def test_offline_flow_industry_then_urgency_then_results(client):
    d = chat(client, [user(Q_ML)])
    assert d["mode"] == "offline" and d["notice"] is None and d["experts"] == []
    assert d["state"]["step"] == "industry"
    industries = [o for o in d["options"] if o["kind"] == "industry"]
    assert "Ритейл и e-commerce" in [o["label"] for o in industries] and d["options"][-1]["value"] == "ind:*"

    d2 = chat(client, [user(Q_ML), {"role": "assistant", "content": d["reply"]}, user("Ритейл и e-commerce")],
              option="ind:Ритейл и e-commerce", state=d["state"])
    assert d2["state"]["step"] == "urgency" and d2["state"]["industry"] == "Ритейл и e-commerce"
    assert [o["value"] for o in d2["options"]] == ["urg:now", "urg:month", "urg:any"]

    d3 = chat(client, [user(Q_ML), user("В течение месяца")], option="urg:month", state=d2["state"])
    assert len(d3["experts"]) == 3 and all(e["industry"] == "Ритейл и e-commerce" for e in d3["experts"])
    assert all(e["reasons"] and e["match_percent"] is not None for e in d3["experts"])
    assert d3["experts"][0]["id"] in d3["reply"] and d3["options"] == [{"label": "Новый поиск", "value": "new",
                                                                        "kind": "action"}]
    pct = [e["match_percent"] for e in d3["experts"]]
    assert pct == sorted(pct, reverse=True)            # итоговые проценты по убыванию, как в выдаче


def test_offline_detects_industry_from_kazakh_query(client):
    d = chat(client, [user(Q_KZ)], locale="kz")
    assert d["state"] == {"query": Q_KZ, "industry": "Нефть и газ", "step": "urgency"}
    assert "Нефть и газ" in d["reply"] and d["options"][0]["value"] == "urg:now"
    d2 = chat(client, [user(Q_KZ), user("шұғыл")], locale="kz", state=d["state"])   # ответ словами, не кнопкой
    codes = [e["availability_code"] for e in d2["experts"]]
    assert codes and codes == sorted(codes, key={"free": 0, "partial": 1, "busy": 2}.get)
    assert all(e["industry"] == "Нефть и газ" for e in d2["experts"])


def test_offline_industry_answer_by_text(client):
    d = chat(client, [user(Q_ML)])
    d2 = chat(client, [user(Q_ML), user("ритейл")], state=d["state"])
    assert d2["state"]["industry"] == "Ритейл и e-commerce" and d2["state"]["step"] == "urgency"


def test_offline_no_words_and_new_search(client):
    d = chat(client, [user("???")], locale="en")
    assert d["options"] == [] and d["experts"] == [] and "Describe the task" in d["reply"]
    d2 = chat(client, [user("Новый поиск")], option="new")
    assert d2["reply"].startswith("Опишите задачу")


def test_last_message_must_be_user(client):
    r = client.post("/api/assistant", json={"messages": [user("x"), {"role": "assistant", "content": "y"}]})
    assert r.status_code == 422


# ---------------------------------------------------------------------- Claude-режим на фейковом клиенте
def block(type_, **kw):
    return SimpleNamespace(type=type_, **kw)


def message(stop_reason, *blocks):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks))


class FakeClaude:
    """Минимальный двойник anthropic.Anthropic: client.with_options(...).beta.messages.create(**params)."""

    def __init__(self, script):
        self.script, self.calls = script, []
        self.beta = SimpleNamespace(messages=self)

    def with_options(self, **_):
        return self

    def create(self, **params):
        self.calls.append(params)
        out = self.script(len(self.calls), params)
        if isinstance(out, BaseException):
            raise out
        return out


def last_tool_results(params) -> list[dict]:
    return [json.loads(r["content"]) for r in params["messages"][-1]["content"] if not r.get("is_error")]


@pytest.fixture
def fake_claude(monkeypatch):
    """Включает Claude-режим (фейковый ключ) и подставляет фейковый клиент со сценарием."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)

    def install(script):
        fake = FakeClaude(script)
        monkeypatch.setattr(assistant, "_make_client", lambda cfg: fake)
        return fake

    return install


def search_call(query=Q_SIEM, id_="tu1"):
    return block("tool_use", id=id_, name="search_experts",
                 input={"query": query, "industry": None, "k": 3, "use_availability": True})


def test_status_claude_with_key(client, fake_claude):
    fake_claude(lambda n, p: None)
    s = client.get("/api/assistant/status").json()
    assert s["mode"] == "claude" and s["model"] == "claude-sonnet-5-5" and SECRET not in json.dumps(s)


def test_claude_uses_tools_and_names_only_found_experts(client, fake_claude):
    def script(n, params):
        if n == 1:
            return message("tool_use", block("text", text="Ищу экспертов."), search_call())
        top = last_tool_results(params)[0]["results"][0]
        return message("end_turn", block("text", text=f"Лучше всего подходит [{top['name']} ({top['id']})]"
                                                         f"({top['profile_url']}): {top['reasons'][0]}"))

    fake = fake_claude(script)
    d = chat(client, [user(Q_SIEM)])
    first = fake.calls[0]
    assert first["model"] == "claude-sonnet-5-5" and first["max_tokens"] == 4096
    assert first["output_config"] == {"effort": "low"} and "tool_choice" not in first
    assert first["betas"] == ["server-side-fallback-2026-07-01"] and first["fallbacks"] == "default"
    assert {t["name"] for t in first["tools"]} == {"search_experts", "get_expert"}
    assert all(t["strict"] and t["input_schema"]["additionalProperties"] is False for t in first["tools"])
    assert "ТОЛЬКО экспертов из результатов инструментов" in first["system"]
    # второй запрос: ответ модели целиком + результаты инструмента одним сообщением
    second = fake.calls[1]["messages"]
    assert second[-2]["role"] == "assistant" and second[-1]["content"][0]["type"] == "tool_result"

    assert d["mode"] == "claude" and d["tool_calls"] == 1 and d["notice"] is None
    assert len(d["experts"]) == 1 and d["experts"][0]["id"] in d["reply"]
    assert f"/ru/experts/{d['experts'][0]['id']}?q=" in d["reply"]
    assert d["reply"].startswith("Лучше всего")        # промежуточный текст «Ищу экспертов.» не попадает в ответ


def test_claude_tool_call_limit(client, fake_claude):
    def script(n, params):
        if params.get("tool_choice") == {"type": "none"}:
            return message("end_turn", block("text", text="Готово по найденным данным."))
        return message("tool_use", search_call(id_=f"tu{n}"))

    fake = fake_claude(script)
    d = chat(client, [user(Q_SIEM)])
    assert d["tool_calls"] == 5 and len(fake.calls) == 6
    assert fake.calls[5]["tool_choice"] == {"type": "none"} and "tool_choice" not in fake.calls[4]


def test_claude_parallel_calls_over_limit_get_error_results(client, fake_claude):
    def script(n, params):
        if n == 1:
            return message("tool_use", *[search_call(id_=f"p{i}") for i in range(7)])
        results = params["messages"][-1]["content"]
        assert len(results) == 7 and sum(bool(r.get("is_error")) for r in results) == 2
        return message("end_turn", block("text", text="Ок."))

    fake_claude(script)
    assert chat(client, [user(Q_SIEM)])["tool_calls"] == 5


def test_claude_bad_tool_input_is_error_result(client, fake_claude):
    def script(n, params):
        if n == 1:
            return message("tool_use", block("tool_use", id="g1", name="get_expert", input={"expert_id": "E999",
                                                                                          "query": None}))
        res = params["messages"][-1]["content"][0]
        assert res["is_error"] and "E999" in res["content"]
        return message("end_turn", block("text", text="Такого эксперта нет в базе."))

    fake_claude(script)
    d = chat(client, [user("Расскажи про E999")])
    assert d["mode"] == "claude" and d["experts"] == []


def test_claude_mention_outside_tool_results_is_flagged(client, fake_claude):
    def script(n, params):
        if n == 1:
            return message("tool_use", search_call())
        found = {r["id"] for r in last_tool_results(params)[0]["results"]}
        outsider = next(e for e in ("E050", "E051", "E052", "E053") if e not in found)
        return message("end_turn", block("text", text=f"Ещё можно позвать {outsider}."))

    fake_claude(script)
    d = chat(client, [user(Q_SIEM)])
    assert d["notice"] == "unverified" and d["experts"] == []      # карточек для чужих id нет


def test_get_expert_tool_returns_profile_and_similar(client, fake_claude):
    def script(n, params):
        if n == 1:
            return message("tool_use", block("tool_use", id="g1", name="get_expert",
                                             input={"expert_id": "E102", "query": "бурение"}))
        prof = last_tool_results(params)[0]
        assert prof["contacts"]["fictional"] is True and prof["contacts"]["email"].endswith("@example.com")
        assert prof["match"]["match_percent"] > 0 and len(prof["similar"]) == 3
        assert prof["profile_url"].startswith("/en/experts/E102?q=")
        sim = prof["similar"][0]["id"]
        return message("end_turn", block("text", text=f"E102 fits; also see {sim}."))

    fake_claude(script)
    d = chat(client, [user("Tell me about E102 for drilling")], locale="en")
    assert [e["id"] for e in d["experts"]][0] == "E102" and len(d["experts"]) == 2 and d["notice"] is None


@pytest.mark.parametrize("error, code", [
    (anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")),
     "api_error"),
    (anthropic.APITimeoutError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")), "timeout"),
    (anthropic.RateLimitError("rate limited", body=None, response=httpx2.Response(
        429, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))), "api_error"),
    (RuntimeError("что-то неожиданное"), "api_error"),
])
def test_claude_errors_fall_back_to_offline(client, fake_claude, error, code, caplog):
    fake_claude(lambda n, p: error)
    with caplog.at_level(logging.DEBUG):
        d = chat(client, [user(Q_SIEM)])
    assert d["mode"] == "offline" and d["notice"] == code
    assert d["state"]["industry"] == "Финансы и банки" and d["state"]["step"] == "urgency"   # офлайн продолжил
    assert SECRET not in json.dumps(d) and SECRET not in caplog.text


def test_claude_refusal_falls_back(client, fake_claude):
    fake_claude(lambda n, p: message("refusal"))
    d = chat(client, [user(Q_SIEM)])
    assert d["mode"] == "offline" and d["notice"] == "refusal"


def test_offline_option_click_stays_offline_even_with_key(client, fake_claude):
    fake = fake_claude(lambda n, p: AssertionError("кнопка офлайн-сценария не должна вызывать Claude"))
    st = {"query": Q_ML, "industry": None, "step": "industry"}
    d = chat(client, [user(Q_ML), user("Любая отрасль")], option="ind:*", state=st)
    assert d["mode"] == "offline" and fake.calls == []


def test_history_sent_as_text_only(client, fake_claude):
    fake = fake_claude(lambda n, p: message("end_turn", block("text", text="Уточните отрасль заказчика?")))
    hist = [user("Нужен эксперт"), {"role": "assistant", "content": "Какая задача?"}, user("Аудит ИБ")]
    chat(client, hist)
    assert fake.calls[0]["messages"] == hist


def test_real_sdk_request_shape_with_mock_transport(client, monkeypatch):
    """Настоящий anthropic.Anthropic поверх httpx2.MockTransport: SDK сам собирает HTTP-запросы и разбирает
    ответы (типизированные блоки), сети нет. Проверяет, что SDK принимает наши параметры."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    sent: list[tuple[dict, dict]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        sent.append((dict(request.headers), body))
        if len(sent) == 1:
            content = [{"type": "tool_use", "id": "toolu_1", "name": "search_experts",
                        "input": {"query": Q_SIEM, "industry": "Финансы и банки", "k": 3, "use_availability": True}}]
            stop = "tool_use"
        else:
            tool_result = json.loads(body["messages"][-1]["content"][0]["content"])
            top = tool_result["results"][0]
            content = [{"type": "text", "text": f"Подходит [{top['name']} ({top['id']})]({top['profile_url']})."}]
            stop = "end_turn"
        return httpx2.Response(200, json={
            "id": f"msg_{len(sent)}", "type": "message", "role": "assistant", "model": body["model"],
            "content": content, "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 20}})

    def real_client(cfg):
        return anthropic.Anthropic(api_key=cfg.api_key, max_retries=0, timeout=cfg.timeout_s,
                                   http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))

    monkeypatch.setattr(assistant, "_make_client", real_client)
    d = chat(client, [user(Q_SIEM)])
    assert d["mode"] == "claude" and d["tool_calls"] == 1 and len(d["experts"]) == 1
    headers, body = sent[0]
    # ключ уходит только в заголовок запроса к API (SDK 2.x — authorization, раньше — x-api-key)
    assert SECRET in headers.get("authorization", "") or headers.get("x-api-key") == SECRET
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    assert body["fallbacks"] == "default" and body["output_config"] == {"effort": "low"}
    assert body["tools"][0]["strict"] is True and body["model"] == "claude-sonnet-5-5"
    # второй запрос: ответ модели (tool_use) возвращён как есть, затем tool_result
    _, body2 = sent[1]
    assert body2["messages"][1] == {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_1", "name": "search_experts",
         "input": {"query": Q_SIEM, "industry": "Финансы и банки", "k": 3, "use_availability": True}}]}
    assert body2["messages"][2]["content"][0]["tool_use_id"] == "toolu_1"
    assert all(e["industry"] == "Финансы и банки" for e in json.loads(
        body2["messages"][2]["content"][0]["content"])["results"])
    assert SECRET not in json.dumps(d)


def test_env_file_loader_does_not_override(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# комментарий\nANTHROPIC_MODEL="claude-opus-5-5"\nASSISTANT_TIMEOUT=12\nexport X_AIID_T=1\n',
                   encoding="utf-8")
    monkeypatch.setenv("ASSISTANT_TIMEOUT", "45")
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    monkeypatch.delenv("X_AIID_T", raising=False)
    assistant.load_env_file(env)
    cfg = assistant.AssistantConfig.from_env()
    assert cfg.model == "claude-opus-5-5" and cfg.timeout_s == 45.0 and "X_AIID_T" in __import__("os").environ
    assert "api_key" not in repr(cfg)                  # ключ не попадает в repr/логи
    monkeypatch.delenv("X_AIID_T")
