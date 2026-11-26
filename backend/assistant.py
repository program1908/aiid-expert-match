"""AI-ассистент подбора экспертов (ПОРТФОЛИО ШАГ 6).

Два режима:
  claude  — Claude через официальный SDK `anthropic` с инструментами search_experts и get_expert (наш поиск).
            Ключ ANTHROPIC_API_KEY и модель ANTHROPIC_MODEL — только из окружения / .env на бэкенде.
  offline — запасной ассистент на правилах: уточняет отрасль и срочность кнопками, затем ищет нашим движком.
            Работает без ключа и включается автоматически при любой ошибке API, таймауте или отказе модели.

Ограничения Claude-режима: max_tokens, не больше ASSISTANT_MAX_TOOL_CALLS вызовов инструментов за ответ
(после лимита — последний запрос с tool_choice=none), общий таймаут на ответ. Ключ не логируется и не уходит
во фронтенд. Ассистент называет только экспертов из результатов инструментов: ответ проверяется на чужие id.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from backend import schemas as S
from src.textproc import content_words, normalize

log = logging.getLogger("aiid.assistant")

DEFAULT_MODEL = "claude-sonnet-5-5"
# server-side fallback при отказе (refusal): "default" — конфигурация сервера; на модели без fallback
# запрос просто выполняется на ней самой, поэтому безопасно для любой ANTHROPIC_MODEL
FALLBACK_BETA = "server-side-fallback-2026-07-01"
HISTORY_LIMIT = 20                      # последних сообщений истории, которые уходят в модель


# ---------------------------------------------------------------------- настройки
def load_env_file(path: Path) -> None:
    """Минимальный загрузчик .env: KEY=VALUE, комментарии #, кавычки. Уже заданные переменные не трогает.
    Значения нигде не печатаются."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip().removeprefix("export ").strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _int_env(name: str, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(os.environ.get(name, default))))
    except ValueError:
        return default


@dataclass(frozen=True)
class AssistantConfig:
    api_key: str = field(repr=False, default="")      # repr=False: ключ не попадёт в логи и трассировки
    model: str = DEFAULT_MODEL
    max_tokens: int = 4096
    max_tool_calls: int = 5
    timeout_s: float = 30.0
    effort: str = "low"                                 # чат и поиск: low (рекомендация для Sonnet 5.5)

    @classmethod
    def from_env(cls) -> "AssistantConfig":
        effort = os.environ.get("ASSISTANT_EFFORT", "low").strip().lower()
        return cls(
            api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            model=os.environ.get("ANTHROPIC_MODEL", "").strip() or DEFAULT_MODEL,
            max_tokens=_int_env("ASSISTANT_MAX_TOKENS", 4096, 512, 16000),
            max_tool_calls=_int_env("ASSISTANT_MAX_TOOL_CALLS", 5, 1, 5),
            timeout_s=float(_int_env("ASSISTANT_TIMEOUT", 30, 5, 120)),
            effort=effort if effort in {"low", "medium", "high"} else "low",
        )

    @property
    def claude_available(self) -> bool:
        return bool(self.api_key) and sdk_available()


def sdk_available() -> bool:
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


# ---------------------------------------------------------------------- доступ к поиску (передаёт main.py)
@dataclass
class SearchBackend:
    search: Callable[[S.SearchRequest], S.SearchResponse]
    expert: Callable[[str, str | None], S.ExpertDetail]
    industries: list[str]
    expert_ids: set[str]
    industry_of_query: Callable[[str], str | None]      # отрасль-контекст из запроса (для офлайн-режима)
    base: str = "demo"


class ToolInputError(ValueError):
    """Неверные аргументы инструмента — уходит модели как tool_result с is_error."""


def profile_url(locale: str, expert_id: str, query: str | None = None) -> str:
    from urllib.parse import quote
    url = f"/{locale}/experts/{quote(expert_id)}"
    return f"{url}?q={quote(query)}" if query else url


def card_from_hit(h: S.SearchHit, query: str, use_availability: bool = True) -> S.AssistantExpert:
    e = h.expert
    final = round(h.score * 100) if use_availability and h.availability_factor < 1 else h.match_percent
    return S.AssistantExpert(**e.model_dump(include=set(S.AssistantExpert.model_fields) - {"match_percent", "reasons", "query"}),
                             match_percent=final, reasons=h.reasons, query=query)


def card_from_brief(e: S.ExpertBrief) -> S.AssistantExpert:
    return S.AssistantExpert(**e.model_dump(include=set(S.AssistantExpert.model_fields) - {"match_percent", "reasons", "query"}))


# ---------------------------------------------------------------------- инструменты Claude
def tool_definitions(industries: list[str]) -> list[dict]:
    """Строгие схемы (strict): все поля обязательны, необязательные — через null. Границы k проверяются в коде."""
    return [
        {
            "name": "search_experts",
            "description": (
                "Ищет экспертов в базе AIID Expert Match (данные синтетические) по описанию задачи на русском, "
                "казахском или английском. Возвращает до k экспертов, отсортированных по итоговому совпадению "
                "(с учётом занятости), с обоснованием из фактов профиля и ссылкой на профиль. "
                "Вызывай, как только понятна задача; если сильных совпадений нет, поле status = no_strong_match."
            ),
            "strict": True,
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string",
                              "description": "Задача или нужные навыки словами пользователя, на его языке."},
                    "industry": {"anyOf": [{"type": "string", "enum": industries}, {"type": "null"}],
                                 "description": "Фильтр по отрасли эксперта; null — все отрасли. Ставь, только если "
                                                "пользователь прямо ограничил отрасль."},
                    "k": {"type": "integer", "description": "Сколько экспертов вернуть, от 1 до 10 (обычно 3–5)."},
                    "use_availability": {"type": "boolean",
                                         "description": "true — занятые эксперты ниже (по умолчанию); false — "
                                                        "если пользователь сказал, что сроки не важны."},
                },
                "required": ["query", "industry", "k", "use_availability"],
                "additionalProperties": False,
            },
        },
        {
            "name": "get_expert",
            "description": (
                "Полный профиль эксперта по id из результатов search_experts: био, все навыки, проекты с годами, "
                "языки, рейтинг, занятость, вымышленные демо-контакты и 3 похожих эксперта. С query — ещё и "
                "обоснование, почему эксперт подходит под этот запрос."
            ),
            "strict": True,
            "input_schema": {
                "type": "object",
                "properties": {
                    "expert_id": {"type": "string", "description": "id эксперта, например E011."},
                    "query": {"anyOf": [{"type": "string"}, {"type": "null"}],
                              "description": "Запрос пользователя, если нужно обоснование; иначе null."},
                },
                "required": ["expert_id", "query"],
                "additionalProperties": False,
            },
        },
    ]


SYSTEM_PROMPT = """Ты — ассистент сервиса AIID Expert Match: помогаешь заказчику найти экспертов в базе (данные синтетические, люди и контакты вымышлены).

Как работать:
- Помоги сформулировать задачу. Если запрос слишком общий («нужен эксперт», «помогите с проектом»), задай 1–2 коротких уточняющих вопроса: отрасль заказчика, срочность, рабочий язык эксперта, формат (консультация, проект, аудит, обучение). Если задача понятна — сразу ищи, не допрашивай.
- Для поиска вызывай search_experts. Для подробностей об эксперте (проекты, языки, контакты) — get_expert.
- Рекомендуй ТОЛЬКО экспертов из результатов инструментов в этом диалоге. Для каждого пиши имя, id и ссылку на профиль в формате Markdown [Имя (id)](profile_url), где profile_url — ровно значение из результата инструмента. Объясняй выбор 1–2 фактами из профиля или поля reasons. Процент совпадения бери из match_percent.
- Никогда не придумывай опыт, проекты, навыки, занятость или контакты. Контакты называй только из get_expert и отмечай, что они демонстрационные.
- Если подходящих нет (пусто или status = no_strong_match), так и скажи и предложи уточнить задачу; не выдавай слабых кандидатов за сильных.
- Отвечай на языке пользователя (русский, казахский или английский), коротко и по делу: 2–5 предложений или короткий список."""


def _brief_for_model(h: S.SearchHit, locale: str, query: str, use_availability: bool) -> dict:
    e = h.expert
    card = card_from_hit(h, query, use_availability)
    return {
        "id": e.id, "name": e.name, "title": e.title, "industry": e.industry, "city": e.city,
        "experience_years": e.experience_years, "availability": e.availability, "available_from": e.available_from,
        "match_percent": card.match_percent, "reasons": h.reasons,
        "matched_skills": [m.skill for m in h.matched_skills],
        "profile_url": profile_url(locale, e.id, query),
    }


def execute_tool(name: str, args: dict, backend: SearchBackend, locale: str,
                 seen: dict[str, S.AssistantExpert]) -> dict:
    """Выполняет инструмент; найденных экспертов кладёт в seen (только их можно называть)."""
    if name == "search_experts":
        query = str(args.get("query") or "").strip()
        if not query:
            raise ToolInputError("query пустой — опишите задачу")
        industry = args.get("industry") or None
        if industry and industry not in backend.industries:
            raise ToolInputError(f"нет отрасли «{industry}»; допустимые: {', '.join(backend.industries)}")
        try:
            k = int(args.get("k") or 5)
        except (TypeError, ValueError):
            k = 5
        k = max(1, min(10, k))
        use_av = args.get("use_availability") is not False
        resp = backend.search(S.SearchRequest(query=query[:2000], industry=industry, k=k, use_availability=use_av,
                                              base=backend.base))
        for h in resp.results:
            seen.setdefault(h.expert.id, card_from_hit(h, query, use_av))
        return {
            "status": resp.status,
            "query": query,
            "industry_filter": industry,
            "understood_concepts": resp.understood.concepts,
            "results": [_brief_for_model(h, locale, query, use_av) for h in resp.results],
        }
    if name == "get_expert":
        expert_id = str(args.get("expert_id") or "").strip()
        if expert_id not in backend.expert_ids:
            raise ToolInputError(f"эксперта {expert_id!r} нет в базе — используйте id из search_experts")
        query = (args.get("query") or None)
        d = backend.expert(expert_id, query)
        e = d.expert
        card = seen.get(e.id) or card_from_brief(e)
        if d.match:
            final = round(d.match.score * 100) if d.match.availability_factor < 1 else d.match.match_percent
            card = card.model_copy(update={"match_percent": final, "reasons": d.match.reasons, "query": d.match.query})
        seen[e.id] = card
        for s in d.similar:
            seen.setdefault(s.expert.id, card_from_brief(s.expert))
        return {
            "id": e.id, "name": e.name, "title": e.title, "industry": e.industry, "city": e.city,
            "experience_years": e.experience_years, "languages": e.languages, "rating": e.rating,
            "availability": e.availability, "available_from": e.available_from, "bio": e.bio, "skills": e.skills,
            "projects": [p.model_dump() for p in e.projects],
            "contacts": {"email": e.contacts.email, "phone": e.contacts.phone, "telegram": e.contacts.telegram,
                         "fictional": e.contacts.fictional},
            "match": ({"match_percent": card.match_percent, "reasons": d.match.reasons,
                       "missing_requirements": d.match.missing_requirements} if d.match else None),
            "similar": [{"id": s.expert.id, "name": s.expert.name, "title": s.expert.title,
                         "profile_url": profile_url(locale, s.expert.id, query)} for s in d.similar],
            "profile_url": profile_url(locale, e.id, query),
        }
    raise ToolInputError(f"неизвестный инструмент {name}")


# ---------------------------------------------------------------------- Claude-режим
class AssistantFallback(Exception):
    """Claude ответить не смог — переходим в офлайн-режим с пометкой notice."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _make_client(cfg: AssistantConfig):
    """Отдельная функция, чтобы тесты подменяли клиента (реальный API в тестах не вызывается)."""
    import anthropic
    return anthropic.Anthropic(api_key=cfg.api_key, max_retries=0, timeout=cfg.timeout_s)


def _mentioned(text: str, ids) -> list[str]:
    """id экспертов в тексте — в порядке первого упоминания."""
    pos = {}
    for eid in ids:
        m = re.search(rf"(?<![\w-]){re.escape(eid)}(?![\w-])", text)
        if m:
            pos[eid] = m.start()
    return sorted(pos, key=pos.get)


def run_claude(cfg: AssistantConfig, history: list[S.AssistantMessage], locale: str,
               backend: SearchBackend) -> S.AssistantResponse:
    import anthropic

    t0 = time.monotonic()
    deadline = t0 + cfg.timeout_s
    client = _make_client(cfg)
    tools = tool_definitions(backend.industries)
    # история — только текст реплик: блоки мышления прошлых ответов не пересылаются (это допустимо: убраны все)
    messages: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in history[-HISTORY_LIMIT:]]
    seen: dict[str, S.AssistantExpert] = {}
    calls = 0

    while True:
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise AssistantFallback("timeout")
        params: dict[str, Any] = dict(
            model=cfg.model, max_tokens=cfg.max_tokens, system=SYSTEM_PROMPT, tools=tools, messages=messages,
            output_config={"effort": cfg.effort}, betas=[FALLBACK_BETA], fallbacks="default",
        )
        if calls >= cfg.max_tool_calls:
            params["tool_choice"] = {"type": "none"}      # лимит исчерпан: ответить по уже найденному
        try:
            response = client.with_options(timeout=remaining).beta.messages.create(**params)
        except anthropic.APITimeoutError:
            raise AssistantFallback("timeout") from None
        except anthropic.APIConnectionError:
            raise AssistantFallback("api_error", "connection") from None
        except anthropic.APIStatusError as e:              # 401 ключ, 429 лимиты, 5xx — без текста ошибки в лог
            raise AssistantFallback("api_error", f"status {e.status_code}") from None

        if response.stop_reason == "refusal":
            raise AssistantFallback("refusal")
        if response.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": response.content})
            continue
        tool_uses = [b for b in response.content if b.type == "tool_use"]
        if response.stop_reason != "tool_use" or not tool_uses:
            break

        # ответ модели — целиком (с блоками мышления), результаты всех вызовов — одним сообщением
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for tu in tool_uses:
            if calls >= cfg.max_tool_calls:
                results.append({"type": "tool_result", "tool_use_id": tu.id, "is_error": True,
                                "content": "Лимит вызовов инструментов на этот ответ исчерпан. "
                                           "Ответь по уже найденным данным."})
                continue
            calls += 1
            try:
                payload = execute_tool(tu.name, dict(tu.input or {}), backend, locale, seen)
                results.append({"type": "tool_result", "tool_use_id": tu.id,
                                "content": json.dumps(payload, ensure_ascii=False)})
            except ToolInputError as e:
                results.append({"type": "tool_result", "tool_use_id": tu.id, "is_error": True, "content": str(e)})
        messages.append({"role": "user", "content": results})

    text = "\n\n".join(b.text.strip() for b in response.content if b.type == "text" and b.text.strip())
    if not text:
        raise AssistantFallback("empty")
    if response.stop_reason == "max_tokens":
        text += "…"

    mentioned = _mentioned(text, seen)
    # эксперты базы, которых модель назвала, но инструменты не возвращали, — карточек для них нет
    unverified = [eid for eid in _mentioned(text, backend.expert_ids) if eid not in seen]
    if unverified:
        log.warning("ответ назвал экспертов вне результатов инструментов: %s", ", ".join(unverified))
    return S.AssistantResponse(
        mode="claude", reply=text, experts=[seen[e] for e in mentioned], options=[], state=None,
        notice="unverified" if unverified else None, tool_calls=calls, model=cfg.model,
        elapsed_ms=round((time.monotonic() - t0) * 1000, 1),
    )


# ---------------------------------------------------------------------- офлайн-режим (правила)
T = {
    "ru": {
        "describe": "Опишите задачу или нужного эксперта своими словами — например: «нужен эксперт по кибербезопасности банка» или «кто наладит маршруты курьеров».",
        "ask_industry": "Понял задачу: «{query}». В какой отрасли заказчик? Так подбор будет точнее.",
        "ask_urgency": "Понял задачу: «{query}»{industry}. Насколько срочно нужен эксперт?",
        "industry_note": ", отрасль — «{industry}»",
        "any_industry": "Любая отрасль",
        "urgent": "Срочно, нужен свободный сейчас",
        "month": "В течение месяца",
        "any_time": "Не срочно",
        "found": "Нашёл подходящих экспертов по запросу «{query}»{industry}. Лучше всего подходит {name} ({id}) — {p} %.",
        "weak": "Сильных совпадений по запросу «{query}» нет — показываю ближайших по смыслу. Попробуйте уточнить задачу или выбрать другую отрасль.",
        "none": "По запросу «{query}»{industry} никого не нашёл. Попробуйте описать задачу иначе или не ограничивать отрасль.",
        "urgent_note": " Сначала — те, кто свободен прямо сейчас.",
        "new": "Новый поиск",
    },
    "kz": {
        "describe": "Міндетті немесе қажетті сарапшыны өз сөзіңізбен сипаттаңыз — мысалы: «банк киберқауіпсіздігі бойынша сарапшы керек».",
        "ask_industry": "Міндетті түсіндім: «{query}». Тапсырыс беруші қай салада? Сонда іріктеу дәлірек болады.",
        "ask_urgency": "Міндетті түсіндім: «{query}»{industry}. Сарапшы қаншалықты шұғыл керек?",
        "industry_note": ", сала — «{industry}»",
        "any_industry": "Кез келген сала",
        "urgent": "Шұғыл, қазір бос маман керек",
        "month": "Бір ай ішінде",
        "any_time": "Шұғыл емес",
        "found": "«{query}» сұранысы бойынша{industry} лайықты сарапшылар табылды. Ең лайықтысы — {name} ({id}), {p} %.",
        "weak": "«{query}» сұранысы бойынша күшті сәйкестіктер жоқ — мағынасы бойынша ең жақындарын көрсетемін. Міндетті нақтылап көріңіз.",
        "none": "«{query}» сұранысы бойынша{industry} ешкім табылмады. Міндетті басқаша сипаттап көріңіз.",
        "urgent_note": " Алдымен — қазір бос сарапшылар.",
        "new": "Жаңа іздеу",
    },
    "en": {
        "describe": "Describe the task or the expert you need in your own words — for example: “we need a bank cybersecurity expert”.",
        "ask_industry": "Got it: “{query}”. Which industry is the client in? It makes the match more precise.",
        "ask_urgency": "Got it: “{query}”{industry}. How urgently do you need the expert?",
        "industry_note": ", industry: “{industry}”",
        "any_industry": "Any industry",
        "urgent": "Urgent, available right now",
        "month": "Within a month",
        "any_time": "Not urgent",
        "found": "Found matching experts for “{query}”{industry}. The best fit is {name} ({id}) — {p}%.",
        "weak": "No strong matches for “{query}” — showing the closest ones by meaning. Try adding detail to the task.",
        "none": "No one found for “{query}”{industry}. Try describing the task differently.",
        "urgent_note": " Experts available right now come first.",
        "new": "New search",
    },
}

URGENCY = ("now", "month", "any")
URGENCY_WORDS = {
    "now": ("сроч", "немедлен", "сейчас", "шұғыл", "қазір", "urgent", "asap", "now"),
    "month": ("месяц", "ай ішінде", "month"),
    "any": ("не сроч", "неважно", "любое", "шұғыл емес", "not urgent", "any time", "whenever"),
}


def _match_industry(text: str, industries: list[str]) -> str | None:
    t = normalize(text)
    for ind in industries:
        n = normalize(ind)
        if t and (t == n or n.startswith(t) or t.startswith(n.split()[0][:5])):
            return ind
    return None


def _match_urgency(text: str) -> str | None:
    t = normalize(text)
    for code in ("any", "now", "month"):                 # «не срочно» проверяем раньше «срочно»
        if any(w in t for w in URGENCY_WORDS[code]):
            return code
    return None


def _offline_options_industry(L: dict, industries: list[str]) -> list[S.AssistantOption]:
    return ([S.AssistantOption(label=i, value=f"ind:{i}", kind="industry") for i in industries]
            + [S.AssistantOption(label=L["any_industry"], value="ind:*", kind="action")])


def _offline_options_urgency(L: dict) -> list[S.AssistantOption]:
    return [S.AssistantOption(label=L[k], value=f"urg:{v}", kind="action")
            for k, v in (("urgent", "now"), ("month", "month"), ("any_time", "any"))]


def run_offline(history: list[S.AssistantMessage], option: str | None, state: dict | None, locale: str,
                backend: SearchBackend, notice: str | None = None) -> S.AssistantResponse:
    t0 = time.monotonic()
    L = T.get(locale, T["ru"])
    st = dict(state or {})
    text = next((m.content for m in reversed(history) if m.role == "user"), "").strip()

    def reply(msg: str, options=(), experts=(), new_state=None) -> S.AssistantResponse:
        return S.AssistantResponse(mode="offline", reply=msg, experts=list(experts), options=list(options),
                                   state=new_state, notice=notice, tool_calls=0, model=None,
                                   elapsed_ms=round((time.monotonic() - t0) * 1000, 1))

    # ответ кнопкой или словами на текущий шаг
    if not option and st.get("step") == "industry":
        ind = _match_industry(text, backend.industries)
        if ind:
            option = f"ind:{ind}"
    if not option and st.get("step") == "urgency":
        urg = _match_urgency(text)
        if urg:
            option = f"urg:{urg}"

    if option == "new":
        return reply(L["describe"])
    if option and option.startswith("ind:") and st.get("query"):
        ind = option[4:]
        st["industry"] = ind if ind in backend.industries else None
        st["step"] = "urgency"
        note = L["industry_note"].format(industry=st["industry"]) if st["industry"] else ""
        return reply(L["ask_urgency"].format(query=st["query"], industry=note), _offline_options_urgency(L), new_state=st)
    if option and option.startswith("urg:") and st.get("query"):
        return _offline_search(st["query"], st.get("industry"), option[4:], L, locale, backend, reply)

    # новый запрос
    if not content_words(text):
        return reply(L["describe"])
    st = {"query": text[:500], "industry": None}
    detected = backend.industry_of_query(text)
    if detected:
        st.update(industry=detected, step="urgency")
        return reply(L["ask_urgency"].format(query=st["query"], industry=L["industry_note"].format(industry=detected)),
                     _offline_options_urgency(L), new_state=st)
    st["step"] = "industry"
    return reply(L["ask_industry"].format(query=st["query"]), _offline_options_industry(L, backend.industries),
                 new_state=st)


def _offline_search(query: str, industry: str | None, urgency: str, L: dict, locale: str, backend: SearchBackend,
                    reply) -> S.AssistantResponse:
    urgency = urgency if urgency in URGENCY else "month"
    use_av = urgency != "any"
    resp = backend.search(S.SearchRequest(query=query, industry=industry, k=10 if urgency == "now" else 3,
                                          use_availability=use_av, base=backend.base))
    hits = resp.results
    if urgency == "now":                                  # срочно: свободные сейчас — первыми
        hits = sorted(hits, key=lambda h: {"free": 0, "partial": 1, "busy": 2}[h.expert.availability_code])
    hits = hits[:3]
    note = L["industry_note"].format(industry=industry) if industry else ""
    done = [S.AssistantOption(label=L["new"], value="new", kind="action")]
    if not hits:
        return reply(L["none"].format(query=query, industry=note), done)
    cards = [card_from_hit(h, query, use_av) for h in hits]
    if resp.status == "no_strong_match":
        msg = L["weak"].format(query=query)
    else:
        msg = L["found"].format(query=query, industry=note, name=cards[0].name, id=cards[0].id, p=cards[0].match_percent)
        if urgency == "now":
            msg += L["urgent_note"]
    return reply(msg, done, cards)


# ---------------------------------------------------------------------- вход
def respond(req: S.AssistantRequest, backend: SearchBackend, cfg: AssistantConfig | None = None) -> S.AssistantResponse:
    cfg = cfg or AssistantConfig.from_env()
    # кнопка офлайн-сценария — всегда офлайн; иначе Claude, если он настроен
    if req.option or not cfg.claude_available:
        return run_offline(req.messages, req.option, req.state, req.locale, backend)
    try:
        resp = run_claude(cfg, req.messages, req.locale, backend)
        log.info("assistant: claude, %d вызовов инструментов, %.0f мс", resp.tool_calls, resp.elapsed_ms)
        return resp
    except AssistantFallback as e:
        log.warning("assistant: Claude недоступен (%s%s) — офлайн-режим", e.code, f", {e.detail}" if e.detail else "")
        return run_offline(req.messages, None, None, req.locale, backend, notice=e.code)
    except Exception as e:  # noqa: BLE001 — любая неожиданная ошибка SDK/сети: не роняем чат
        log.warning("assistant: ошибка %s — офлайн-режим", type(e).__name__)
        return run_offline(req.messages, None, None, req.locale, backend, notice="api_error")


def status(cfg: AssistantConfig | None = None) -> S.AssistantStatus:
    cfg = cfg or AssistantConfig.from_env()
    on = cfg.claude_available
    return S.AssistantStatus(mode="claude" if on else "offline", model=cfg.model if on else None,
                             max_tool_calls=cfg.max_tool_calls, timeout_s=cfg.timeout_s,
                             reason=None if on else ("no_sdk" if cfg.api_key else "no_key"))
