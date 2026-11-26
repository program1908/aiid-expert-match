"""Обоснования выдачи: почему эксперт подходит — 2–3 пункта на языке запроса, только по фактам профиля.

    results, info = engine.search_with_info(query, k=5)
    for r, ex in zip(results, explain_results(engine, results, info)):
        print(ex.text)

Пункты:
  1. навыки — что совпало буквально, через синоним («вы искали X → у эксперта Y») или смежное понятие;
     сколько ключевых требований закрыто и каких нет. Отрасль из запроса («банк», «акимат», «завод»)
     считается контекстом заказчика и в этот счёт не входит; слово, которое в профиле стоит только
     внутри словарной фразы («персональные» в «защите персональных данных»), совпадением не считается;
  2. опыт — проект или предложение bio, самое близкое к запросу по эмбеддингам (без модели — по
     символьному TF-IDF), с бонусом за совпавшие требования;
  3. отрасль (совпадает ли с запросом), стаж и занятость; срок «через N недель» — только если
     в данных есть дата освобождения.
Все цитаты в «…» — дословные фрагменты профиля или слова самого запроса. Внешних API нет.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date

import numpy as np

from src.search import ExpertSearch, ProfileItem, QueryInfo, SearchResult
from src.textproc import content_words, detect_lang, normalize  # noqa: F401 — detect_lang реэкспорт

MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MAX_LITERAL, MAX_SYNONYM, MAX_RELATED, MAX_EXPERIENCE = 4, 2, 1, 2
# обычное слово запроса вне словаря упоминаем, только если оно редкое в базе (idf BM25):
# «внедрения» есть в десятках профилей и ничего не объясняет, «монолит» — объясняет
MIN_TERM_IDF = 1.2

TEXTS = {
    "ru": {
        "q": "«{}»", "and": ", ",
        "skills": "совпадают навыки {items}",
        "syn": "вы искали «{q}» → у эксперта «{s}»",
        "rel": "смежный навык «{s}» (к запросу «{q}»)",
        "exp": "«{q}» упоминается в опыте",
        "exp_syn": "вы искали «{q}» → в опыте: {t}",
        "coverage": "закрыто {n} из {m} ключевых требований",
        "missing": "не нашлось: {items}",
        "no_direct": "Прямых совпадений по навыкам нет — эксперт найден по близости описания профиля к запросу",
        "fragment": "Опыт, ближе всего к запросу: «{text}»",
        "ind": "отрасль «{ind}»",
        "ind_match": "отрасль «{ind}» — как в запросе",
        "ind_exp": "отрасль «{ind}», опыт по «{q}» есть в профиле",
        "ind_diff": "отрасль «{ind}» (в запросе — «{q}»)",
        "free": "свободен",
        "partial_when": "сейчас частично занят — может взять задачу примерно через {w} нед. (с {d})",
        "partial": "сейчас частично занят",
        "busy_when": "сейчас занят — освободится примерно через {w} нед. (с {d})",
        "busy": "сейчас занят, дата освобождения не указана",
        "since": "статус «{status}», дата освобождения {d} уже наступила",
    },
    "kz": {
        "q": "«{}»", "and": ", ",
        "skills": "сұранысқа сәйкес дағдылар: {items}",
        "syn": "сіз «{q}» іздедіңіз → маманда «{s}» бар",
        "rel": "аралас дағды: «{s}» («{q}» сұранысына)",
        "exp": "«{q}» тәжірибесінде кездеседі",
        "exp_syn": "сіз «{q}» іздедіңіз → тәжірибесінде: {t}",
        "coverage": "негізгі талаптар: {n}/{m} сәйкес келеді",
        "missing": "табылмады: {items}",
        "no_direct": "Дағдылар бойынша тікелей сәйкестік жоқ — маман профилінің сұранысқа мағыналық "
                     "жақындығы бойынша табылды",
        "fragment": "Сұранысқа ең жақын тәжірибе: «{text}»",
        "ind": "саласы: «{ind}»",
        "ind_match": "саласы: «{ind}» — сұраныстағыдай",
        "ind_exp": "саласы: «{ind}», профилінде «{q}» бойынша тәжірибе бар",
        "ind_diff": "саласы: «{ind}» (сұраныста — «{q}»)",
        "free": "қазір бос",
        "partial_when": "қазір ішінара бос емес — шамамен {w} аптадан кейін тапсырманы ала алады ({d} бастап)",
        "partial": "қазір ішінара бос емес",
        "busy_when": "қазір бос емес — шамамен {w} аптадан кейін босайды ({d} бастап)",
        "busy": "қазір бос емес, босау күні көрсетілмеген",
        "since": "мәртебесі «{status}», босау күні ({d}) өтіп кетті",
    },
    "en": {
        "q": "“{}”", "and": ", ",
        "skills": "matching skills: {items}",
        "syn": "you asked for “{q}” → the expert has “{s}”",
        "rel": "related skill “{s}” (for “{q}”)",
        "exp": "“{q}” appears in their experience",
        "exp_syn": "you asked for “{q}” → their experience mentions {t}",
        "coverage": "{n} of {m} key requirements covered",
        "missing": "not found: {items}",
        "no_direct": "No direct skill matches — the expert was found by how close the profile is to the request",
        "fragment": "Closest experience to the request: “{text}”",
        "ind": "industry “{ind}”",
        "ind_match": "industry “{ind}”, as requested",
        "ind_exp": "industry “{ind}”, the profile has experience with “{q}”",
        "ind_diff": "industry “{ind}” (the request mentions “{q}”)",
        "free": "available now",
        "partial_when": "partially busy now — can take the task in about {w} weeks (from {d})",
        "partial": "partially busy now",
        "busy_when": "busy now — available in about {w} weeks (from {d})",
        "busy": "busy now, no availability date given",
        "since": "status “{status}”, availability date {d} has already passed",
    },
}


@dataclass
class Explanation:
    expert_id: str
    lang: str
    bullets: list[str] = field(default_factory=list)
    fragment: str | None = None

    @property
    def text(self) -> str:
        return "\n".join(f"• {b}" for b in self.bullets)


# ---------------------------------------------------------------------- пункт 1: навыки
def _sentence(text: str) -> str:
    text = text.strip()
    return (text[0].upper() + text[1:]).rstrip(".") + "." if text else text


def _skills_bullet(r: SearchResult, info: QueryInfo, T: dict) -> str:
    q = T["q"].format
    # обычное слово запроса упоминаем, только если оно редкое в базе и не короткое («новый» ничего не объясняет)
    notable = {u.label for u in info.units
               if u.weight > 0 and (u.kind == "concept"
                                    or (u.weight >= MIN_TERM_IDF and len(u.variants[0][0][0]) >= 5))}
    ev = [e for e in r.evidence if e.requirement in notable]
    ev_skill = [e for e in ev if e.field in ("skills", "title")]
    literal = list(dict.fromkeys(e.item for e in ev_skill if e.kind == "literal"))[:MAX_LITERAL]
    synonyms = [e for e in ev_skill if e.kind == "synonym"][:MAX_SYNONYM]
    named = set(literal) | {e.item for e in synonyms}
    related = [e for e in ev_skill if e.kind == "related" and e.item not in named][:MAX_RELATED]
    in_exp = [e for e in ev if e.field in ("projects", "bio") and e.kind != "context"][:MAX_EXPERIENCE]

    parts = []
    if literal:
        parts.append(T["skills"].format(items=T["and"].join(q(s) for s in literal)))
    parts += [T["syn"].format(q=e.requirement, s=e.item) for e in synonyms]
    parts += [T["rel"].format(q=e.requirement, s=e.item) for e in related]
    parts += [T["exp_syn"].format(q=e.requirement, t=e.term) if e.kind == "synonym"
              else T["exp"].format(q=e.requirement) for e in in_exp]

    key = [u for u in info.units if u.weight > 0 and u.kind == "concept" and not u.context]
    m, missing = len(key), r.missing_requirements
    tail = ""
    if m >= 2 or missing:
        tail = T["coverage"].format(n=m - len(missing), m=m)
        if missing:
            tail += "; " + T["missing"].format(items=T["and"].join(q(x) for x in missing))
    if not parts:
        return _sentence(T["no_direct"] + (f" ({tail})" if tail else ""))
    return _sentence("; ".join(parts)) + (f" {_sentence(tail)}" if tail else "")


# ---------------------------------------------------------------------- пункт 2: опыт
def _is_generic(text: str, row) -> bool:
    """Вводная фраза со стажем или перечень навыков — не «опыт», а повтор пунктов 1 и 3."""
    t = normalize(text)
    years = int(row["experience_years"] or 0)
    if years and re.search(rf"(?<!\d){years}(?!\d)", t) and re.search(r"лет|год|жыл|year", t):
        return True
    return sum(1 for s in row["skills_list"] if normalize(s) in t) >= 2


def _hits(item: ProfileItem, info: QueryInfo) -> int:
    n = 0
    for u in info.units:
        if u.weight <= 0 or u.context:
            continue
        if u.kind == "term":
            n += u.variants[0][0][0] in item.free
        else:
            n += any(kind != "related" and set(st) <= item.stems for st, _, kind, _ in u.variants)
    return n


def _fragment(engine: ExpertSearch, i: int, info: QueryInfo, qvec, char_q) -> str | None:
    row = engine.df.iloc[i]
    items = [it for it in engine.profile_items(i) if it.field in ("projects", "bio")]
    cands = [it for it in items if not (it.field == "bio" and _is_generic(it.text, row))] or items
    if not cands:
        return None
    texts = [it.text for it in cands]
    if qvec is not None:
        sims = engine._encode(texts) @ qvec
    else:
        docs = engine.char_vec.transform([" ".join(content_words(t)) for t in texts])
        sims = (docs @ char_q.T).toarray().ravel()
    bonus = np.array([0.1 * _hits(it, info) for it in cands])
    return texts[int(np.argmax(sims + bonus))]


# ---------------------------------------------------------------------- пункт 3: отрасль, стаж, занятость
def _years(n: int, lang: str) -> str:
    if lang == "kz":
        return f"жұмыс өтілі {n} жыл"
    if lang == "en":
        return f"{n} year{'s' if n != 1 else ''} of experience"
    if n % 10 == 1 and n % 100 != 11:
        word = "год"
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        word = "года"
    else:
        word = "лет"
    return f"стаж {n} {word}"


def _fmt_date(d: date, lang: str) -> str:
    return f"{d.day} {MONTHS_EN[d.month - 1]} {d.year}" if lang == "en" else d.strftime("%d.%m.%Y")


def _availability(row, T: dict, lang: str, today: date) -> str:
    status = row["availability"]
    when = None
    try:
        when = date.fromisoformat(str(row.get("available_from", "")).strip()) if row.get("available_from") else None
    except ValueError:
        when = None
    if status == "свободен":
        return T["free"]
    if when is not None and when <= today:
        return T["since"].format(status=status, d=_fmt_date(when, lang))
    if when is not None:
        weeks = max(1, math.ceil((when - today).days / 7))
        key = "partial_when" if status == "частично занят" else "busy_when"
        return T[key].format(w=weeks, d=_fmt_date(when, lang))
    return T["partial"] if status == "частично занят" else T["busy"]


def _profile_bullet(r: SearchResult, T: dict, lang: str, today: date) -> str:
    row = r.expert
    ind = row["industry"]
    ctx = [e for e in r.evidence if e.kind == "context"]
    if any(e.field == "industry" for e in ctx):
        industry = T["ind_match"].format(ind=ind)
    elif ctx:
        industry = T["ind_exp"].format(ind=ind, q=ctx[0].requirement)
    elif r.missing_context:
        industry = T["ind_diff"].format(ind=ind, q=r.missing_context[0])
    else:
        industry = T["ind"].format(ind=ind)
    parts = [industry, _years(int(row["experience_years"] or 0), lang), _availability(row, T, lang, today)]
    return _sentence("; ".join(parts))


# ---------------------------------------------------------------------- публичное API
def explain_results(engine: ExpertSearch, results: list[SearchResult], info: QueryInfo,
                    today: date | None = None, lang: str | None = None) -> list[Explanation]:
    today = today or date.today()
    lang = lang or detect_lang(info.query)
    T = TEXTS[lang]
    sem_text = engine._semantic_text(info)
    qvec = engine._encode([sem_text])[0] if engine.has_model and sem_text else None
    char_q = engine.char_vec.transform([" ".join(dict.fromkeys(content_words(info.query) + info.words))])
    pos = {e: i for i, e in enumerate(engine.df["id"])}

    out = []
    for r in results:
        i = pos[r.id]
        ex = Explanation(expert_id=r.id, lang=lang)
        ex.bullets.append(_skills_bullet(r, info, T))
        ex.fragment = _fragment(engine, i, info, qvec, char_q)
        if ex.fragment:
            ex.bullets.append(_sentence(T["fragment"].format(text=ex.fragment.rstrip("."))))
        ex.bullets.append(_profile_bullet(r, T, lang, today))
        out.append(ex)
    return out


if __name__ == "__main__":
    import argparse
    import sys
    import time

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Поиск с обоснованиями")
    ap.add_argument("queries", nargs="*")
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--no-model", action="store_true")
    args = ap.parse_args()

    eng = ExpertSearch(use_model=not args.no_model)
    for query in args.queries or ["Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"]:
        t0 = time.perf_counter()
        res, inf = eng.search_with_info(query, k=args.k)
        exps = explain_results(eng, res, inf)
        ms = (time.perf_counter() - t0) * 1000
        print(f"\n» {query}\n  язык обоснования: {exps[0].lang if exps else '—'}; поиск + обоснования: {ms:.0f} мс")
        for r, ex in zip(res, exps):
            e = r.expert
            print(f"\n  {r.rank}. {e['name']} — {e['title']} · {r.match_percent}%")
            for line in ex.text.splitlines():
                print(f"     {line}")
