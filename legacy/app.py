"""AIID Expert Match — веб-приложение хакатона на Streamlit (legacy; новая версия — backend/ + frontend/).

Запуск из корня проекта:  .venv\\Scripts\\python.exe -m streamlit run legacy/app.py --server.headless true
Настройки Streamlit — legacy/.streamlit/config.toml: Streamlit читает config.toml рядом с запускаемым
скриптом (проверено на 1.67), поэтому запуск из корня подхватывает тему и serverAddress.

Работает офлайн: модель model2vec грузится один раз на процесс (st.cache_resource, ~12 с),
дальше поиск с обоснованиями отвечает за десятки миллисекунд. Данные синтетические.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

# корень проекта — в sys.path, чтобы `streamlit run legacy/app.py` находил пакеты src и legacy
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from legacy import ui  # noqa: E402
from src.config import MODEL_ID, SearchConfig  # noqa: E402
from src.explain import explain_results  # noqa: E402
from src.feedback import query_key, record  # noqa: E402
from src.loader import ROOT, load_experts  # noqa: E402
from src.search import ExpertSearch, load_model  # noqa: E402
from src.textproc import content_words  # noqa: E402

st.set_page_config(page_title="AIID Expert Match", page_icon="🔎", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)

ALL = "Все отрасли"
METRICS_JSON = ROOT / "results" / "metrics.json"
README = ROOT / "README.md"
EXAMPLES = [
    ("🛡️ Пример: SIEM в банке",
     "Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"),
    ("🚚 Пример: бытовой — курьеры",
     "Курьеры ездят как попало, бензина уходит море, заказы опаздывают. Нужен тот, кто выстроит маршруты по-умному"),
    ("🏭 Пример: брак на конвейере",
     "Нужен человек, который научит нейросеть находить брак на конвейере по снимкам с камер"),
    ("🛢️ Мысал: мұнай кен орны (қазақша)",
     "Мұнай кен орындарын игеру және бұрғылау бойынша тәжірибелі сарапшы керек"),
    ("🌐 Example: fintech PM (English)",
     "Looking for a product manager with fintech experience to launch a mobile banking app"),
    ("✍️ Пример: с опечатками",
     "специалст по машиному обучению для прогнозированя спроса в ритейле"),
]


# ---------------------------------------------------------------------- загрузка (один раз на процесс)
@st.cache_resource(show_spinner=False)
def boot_state() -> dict:
    return {"ready": False}


@st.cache_data(show_spinner=False)
def demo_experts() -> pd.DataFrame:
    return load_experts()


@st.cache_resource(show_spinner=False)
def get_model():
    return load_model()


@st.cache_resource(show_spinner=False, max_entries=3)
def get_engine(base_key: str, _df: pd.DataFrame, _model) -> ExpertSearch:
    # для загруженной базы эмбеддинги в файл не кешируем, чтобы не затирать кеш демо-базы
    cfg = SearchConfig() if base_key == "demo" else SearchConfig(emb_cache=None)
    return ExpertSearch(experts=_df, config=cfg, model=_model, use_model=_model is not None)


def boot():
    """Экран загрузки с реальными этапами — только при холодном старте процесса."""
    state = boot_state()
    if state["ready"]:
        model = get_model()
        return model, get_engine("demo", demo_experts(), model)
    screen = st.empty()
    screen.markdown(ui.boot_html(0), unsafe_allow_html=True)
    df = demo_experts()
    screen.markdown(ui.boot_html(1), unsafe_allow_html=True)
    model = get_model()
    screen.markdown(ui.boot_html(2), unsafe_allow_html=True)
    engine = get_engine("demo", df, model)
    state["ready"] = True
    screen.empty()
    return model, engine


@st.cache_data(show_spinner=False)
def load_metrics(mtime: float) -> dict | None:
    try:
        return json.loads(METRICS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------------- состояние и колбэки
ss = st.session_state
ss.setdefault("query", "")
ss.setdefault("use_avail", True)
ss.setdefault("k", 3)
ss.setdefault("upload_n", 0)
ss.setdefault("base_key", "demo")
# 👎 / 👍 действуют только в этой сессии браузера: после обновления страницы выдача снова полная.
# В results/feedback.csv отметка просто сохраняется как отзыв (данные для улучшения поиска).
ss.setdefault("hidden", {})   # "база|запрос" -> [id скрытых экспертов]
ss.setdefault("liked", {})    # "база|запрос" -> [id отмеченных 👍]


def session_key(query: str, base_key: str) -> str:
    return f"{base_key}|{query_key(query)}"


def set_query(text: str) -> None:
    ss.query = text


def vote(query: str, r, verdict: str, base_key: str) -> None:
    record(query, r.id, r.expert["name"], verdict, r.rank, r.match_percent, base_key)
    bucket = ss.hidden if verdict == "down" else ss.liked
    ids = bucket.setdefault(session_key(query, base_key), [])
    if r.id not in ids:
        ids.append(r.id)
    ss.toast = ("Спасибо! Отзыв сохранён." if verdict == "up"
                else f"{r.expert['name']} скрыт(а) до обновления страницы — показываем следующего. Отзыв сохранён.")


def restore(query: str, base_key: str) -> None:
    ss.hidden.pop(session_key(query, base_key), None)
    ss.toast = "Скрытые эксперты возвращены в выдачу."


def reset_base() -> None:
    for key in ("base_key", "base_name", "base_df"):
        ss.pop(key, None)
    ss.base_key = "demo"
    ss.upload_n += 1      # новый ключ сбрасывает загрузчик


# ---------------------------------------------------------------------- старт
model, demo_engine = boot()

with st.sidebar:
    st.markdown("### База экспертов")
    up = st.file_uploader("Загрузить свой CSV (UTF-8, от 100 экспертов)", type=["csv"],
                          key=f"upload-{ss.upload_n}",
                          help="Колонки как в data/SCHEMA.md; названия колонок можно на RU/KZ/EN, "
                               "разделитель , ; или табуляция.")
    if up is not None:
        raw = up.getvalue()
        key = "csv-" + hashlib.sha1(raw).hexdigest()[:12]
        if ss.base_key != key:
            try:
                df_up = load_experts(raw)
                usable = len(df_up) > 0 and ((df_up["skills"] != "") | (df_up["bio"] != "") |
                                             (df_up["title"] != "")).any()
            except Exception as exc:     # битый CSV — показываем понятную ошибку, демо-база остаётся
                df_up, usable = None, False
                st.error(f"Не удалось прочитать CSV: {exc}")
            if usable:
                ss.base_key, ss.base_name, ss.base_df = key, up.name, df_up
            elif df_up is not None:
                st.error("В файле нет навыков, должностей или описаний — искать не по чему.")

    custom = ss.base_key != "demo" and "base_df" in ss
    if custom:
        n_up = len(ss.base_df)
        st.success(f"Загружено: {ss.base_name} — {n_up} экспертов")
        if n_up < 100:
            st.warning("По условию кейса база должна содержать от 100 экспертов.")
        st.button("Вернуть демо-базу", on_click=reset_base, width="stretch")
    else:
        st.caption(f"Сейчас: демо-база, {demo_engine.n} синтетических экспертов.")
    st.divider()
    st.markdown("### Как это работает")
    st.caption("Запрос разбирается на требования (словарь RU/KZ/EN, исправление опечаток), "
               "эксперты ранжируются гибридом: BM25 + символьные n-граммы + эмбеддинги model2vec. "
               "Занятые эксперты опускаются ниже (×0,93 частично, ×0,85 занят). "
               "Обоснования собираются только из фактов профиля.")
    st.caption(f"Модель: {MODEL_ID if model is not None else 'не найдена — упрощённый режим'}. "
               "Без интернета и платных API.")

if custom:
    with st.spinner("Индексируем загруженную базу…"):
        engine = get_engine(ss.base_key, ss.base_df, model)
else:
    engine = demo_engine

st.markdown(ui.hero_html(engine.n, MODEL_ID.split("/")[-1] if engine.has_model else None, custom),
            unsafe_allow_html=True)
if "toast" in ss:
    st.toast(ss.pop("toast"), icon="✅")

tab_search, tab_dash, tab_metrics, tab_about = st.tabs(["🔎 Поиск", "📊 Компетенции", "📈 Метрики", "ℹ️ О проекте"])

# ---------------------------------------------------------------------- вкладка «Поиск»
with tab_search:
    st.text_area("Опишите задачу или нужного эксперта обычными словами", key="query", height=104,
                 placeholder="Например: нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM")
    st.markdown('<div class="section-label">Примеры — нажмите, чтобы подставить и найти:</div>',
                unsafe_allow_html=True)
    with st.container(horizontal=True, key="examples"):     # кнопки переносятся на любой ширине экрана
        for i, (label, text) in enumerate(EXAMPLES):
            st.button(label, key=f"ex-{i}", on_click=set_query, args=(text,))

    industries = sorted(engine.df["industry"].unique())
    if ss.get("industry") not in [ALL, *industries]:
        ss.industry = ALL
    c1, c2, c3, c4 = st.columns([2.3, 1.5, 1.3, 1.1], vertical_alignment="bottom")
    industry = c1.selectbox("Отрасль", [ALL, *industries], key="industry")
    use_avail = c2.toggle("Учитывать занятость", key="use_avail",
                          help="Свободные эксперты выше: частично занятым ×0,93, занятым ×0,85.")
    k = c3.segmented_control("Сколько показать", [3, 5], key="k") or 3
    c4.button("Найти", type="primary", key="go", width="stretch")

    query = ss.query.strip()
    if not query:
        st.markdown('<div class="empty">Опишите задачу так, как рассказали бы коллеге: «нужен человек, который '
                    'настроит…», «ищем эксперта по…». Система понимает синонимы, опечатки, казахский и английский '
                    'и для каждого кандидата объясняет, почему он подходит.</div>', unsafe_allow_html=True)
    elif not content_words(query):
        # «???», «нужен эксперт!» — искать не по чему: не показываем случайных экспертов с 0%
        st.info("В запросе нет слов, по которым можно искать. Опишите задачу или нужные навыки — "
                "например: «эксперт по кибербезопасности банков».")
    else:
        skey = session_key(query, ss.base_key)
        hidden_ids = list(ss.hidden.get(skey, []))
        liked_ids = set(ss.liked.get(skey, []))
        t0 = time.perf_counter()
        results, info = engine.search_with_info(query, k=int(k), industry=None if industry == ALL else industry,
                                                consider_availability=use_avail, exclude=hidden_ids)
        explanations = explain_results(engine, results, info)
        elapsed = time.perf_counter() - t0

        st.markdown(ui.query_summary_html(info), unsafe_allow_html=True)
        if not results:
            st.info("В выбранной отрасли никого не нашлось — попробуйте «Все отрасли».")
        elif results[0].match_percent < 30:
            st.warning("Сильных совпадений нет — показаны ближайшие по смыслу эксперты. "
                       "Уточните задачу или снимите фильтр отрасли.")

        for r, ex in zip(results, explanations):
            with st.container(key=f"card-{r.id}"):
                st.markdown(ui.card_html(r, ex.bullets), unsafe_allow_html=True)
                with st.container(horizontal=True, key=f"fb-{r.id}"):
                    liked = r.id in liked_ids
                    st.button("✓ Подходит" if liked else "👍 Подходит", key=f"up-{r.id}", disabled=liked,
                              on_click=vote, args=(query, r, "up", ss.base_key))
                    st.button("👎 Не подходит", key=f"down-{r.id}", on_click=vote,
                              args=(query, r, "down", ss.base_key))

        timing = f"{elapsed:.2f}".replace(".", ",")
        st.markdown(f'<div class="timing">Найдено за {timing} с · показано {len(results)} из {engine.n} '
                    f'экспертов</div>', unsafe_allow_html=True)
        if hidden_ids:
            h1, h2 = st.columns([3, 1], vertical_alignment="center")
            h1.caption(f"Скрыто в этой сессии по отметке «Не подходит»: {len(hidden_ids)}. "
                       "После обновления страницы выдача снова полная.")
            h2.button("Вернуть скрытых", key="restore", on_click=restore, args=(query, ss.base_key),
                      width="stretch")

# ---------------------------------------------------------------------- вкладка «Компетенции»
with tab_dash:
    df = engine.df
    n = len(df)
    av = df["availability"].value_counts()
    skills = df["skills_list"].explode().dropna()
    skills = skills[skills != ""]
    tiles = [("Экспертов в базе", str(n), f"{df['industry'].nunique()} отраслей", None)]
    for status, (color, label, _) in ui.STATUS.items():
        cnt = int(av.get(status, 0))
        tiles.append((label, f"{cnt / n:.0%}" if n else "0%", f"{cnt} экспертов", color))
    tiles.append(("Уникальных навыков", str(skills.nunique()), "в профилях экспертов", None))
    st.markdown(ui.tiles_html(tiles), unsafe_allow_html=True)

    left, right = st.columns(2)
    with left, st.container(key="panel-top"):
        st.markdown('<div class="panel-h">Топ-5 компетенций базы</div>'
                    '<div class="panel-sub">Сколько экспертов владеют навыком</div>', unsafe_allow_html=True)
        st.plotly_chart(ui.top_skills_figure(skills.value_counts().head(5), n), key="top5",
                        config={"displayModeBar": False})
    with right, st.container(key="panel-ind"):
        st.markdown('<div class="panel-h">Топ-5 компетенций по отрасли</div>', unsafe_allow_html=True)
        by_count = df["industry"].value_counts().index.tolist()
        dash_ind = st.selectbox("Отрасль", by_count, key="dash_industry", label_visibility="collapsed")
        sub = df[df["industry"] == dash_ind]
        sub_skills = sub["skills_list"].explode().dropna()
        st.plotly_chart(ui.top_skills_figure(sub_skills[sub_skills != ""].value_counts().head(5), len(sub),
                                             height=296), key="top5_ind", config={"displayModeBar": False})

    with st.container(key="panel-avail"):
        st.markdown('<div class="panel-h">Занятость по отраслям</div>'
                    '<div class="panel-sub">Доля экспертов по статусу; свободные поднимаются в выдаче выше. '
                    'Числа — в подсказке и в таблице ниже</div>', unsafe_allow_html=True)
        st.plotly_chart(ui.availability_figure(df), key="avail", config={"displayModeBar": False})

    with st.expander("Таблица: компетенции и занятость"):
        t1, t2 = st.columns(2)
        t1.dataframe(skills.value_counts().head(20).rename_axis("Навык").reset_index(name="Экспертов"),
                     hide_index=True)
        table = pd.crosstab(df["industry"], df["availability"]).reindex(columns=list(ui.STATUS), fill_value=0)
        table.columns = [ui.STATUS[c][1] for c in table.columns]
        t2.dataframe(table.rename_axis("Отрасль"))

# ---------------------------------------------------------------------- вкладка «Метрики»
with tab_metrics:
    m = load_metrics(METRICS_JSON.stat().st_mtime if METRICS_JSON.exists() else 0.0)
    if not m:
        st.info("Нет results/metrics.json — запустите `python evaluate.py`.")
    else:
        names = {"hit3": "Hit@3", "mrr": "MRR", "ndcg5": "nDCG@5", "p3": "P@3", "r5": "R@5"}
        set_names = {"reference": "Эталоны", "dev": "Dev", "control": "Контрольные"}
        metric = st.segmented_control("Метрика", ["hit3", "mrr", "ndcg5", "p3"], default="hit3",
                                      format_func=names.get, key="metric") or "hit3"
        rows = []
        for key, title in set_names.items():
            s = m["sets"].get(key)
            if not s:
                continue
            b, a = s["variants"]["tfidf"], s["variants"]["hybrid"]
            fmt = (lambda v: f"{v['passed']}/{v['total']}") if metric == "hit3" else (lambda v: f"{v[metric]:.2f}")
            rows.append({"set": f"{title} ({a['total']})", "before": b[metric], "after": a[metric],
                         "before_text": fmt(b), "after_text": fmt(a)})
        left, right = st.columns([1.15, 1])
        with left, st.container(key="panel-ba"):
            st.markdown(f'<div class="panel-h">До и после: {names[metric]}</div>'
                        '<div class="panel-sub">TF-IDF по словам против гибрида с синонимами</div>',
                        unsafe_allow_html=True)
            st.plotly_chart(ui.before_after_figure(rows, names[metric]), key="ba", config={"displayModeBar": False})
        with right, st.container(key="panel-sets"):
            st.markdown('<div class="panel-h">Что за наборы</div>', unsafe_allow_html=True)
            st.markdown(
                "- **Эталоны** — 7 запросов в духе кейса (короткий, длинный, с опечатками, синонимы, KZ, EN).\n"
                "- **Dev** — 20 бытовых перефразировок, на них подбирались веса.\n"
                "- **Контрольные** — 20 других бытовых перефразировок, записаны до первого прогона. "
                "Первый замер 20.11, один повторный прогон 25.11 после правки B3, без подстройки.\n\n"
                "«Прошли» — релевантный эксперт в топ-3 (правило кейса).")
            if m.get("note"):
                st.caption(m["note"])

        pick = st.segmented_control("Набор запросов", list(set_names), default="reference",
                                    format_func=set_names.get, key="metric_set") or "reference"
        variants = m["sets"][pick]["variants"]
        table = pd.DataFrame([{
            "Вариант": v["label"], "Hit@3": v["hit3"], "P@3": v["p3"], "R@5": v["r5"], "MRR": v["mrr"],
            "nDCG@5": v["ndcg5"], "Прошли": f"{v['passed']}/{v['total']}", "мс": v["avg_ms"],
        } for v in variants.values()])
        st.dataframe(table, hide_index=True, column_config={
            c: st.column_config.NumberColumn(format="%.3f") for c in ("Hit@3", "P@3", "R@5", "MRR", "nDCG@5")
        } | {"мс": st.column_config.NumberColumn(format="%.1f")})
        st.caption(m.get("noise_note", ""))
        when = f"сформирован {m.get('generated_at', '').replace('T', ' ')}"
        if m.get("reference_dev_updated_at"):
            when = (f"контрольные замерены {m['generated_at'].replace('T', ' ')}, эталоны и dev обновлены "
                    f"{m['reference_dev_updated_at'].replace('T', ' ')}")
        st.caption(f"{m.get('data_note', '')} Отчёт: results/metrics.json, {when}.")


def readme_for_streamlit(md: str) -> str:
    """README для вкладки «О проекте»: без картинок (относительные пути Streamlit не отдаёт), галереи-таблицы
    со скриншотами, HTML-тегов и схемы mermaid (её рисует GitHub, Streamlit показал бы исходник)."""
    out, skip = [], False
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("```mermaid"):
            skip = True
            continue
        if skip:
            skip = s != "```"
            continue
        if s.startswith("![") or s.startswith("<img") or (s.startswith("|") and ("![" in s or s in ("| | |", "|---|---|"))):
            continue
        if s.startswith("|") and s.count("|") == 3 and "**" not in s:
            continue  # подписи под скриншотами галереи (две колонки; в таблице метрик колонок больше)
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


# ---------------------------------------------------------------------- вкладка «О проекте»
with tab_about:
    st.markdown('<div class="chips" style="margin:4px 0 14px 0"><span class="chip synthetic">🧪 Данные синтетические: '
                'имена, компании и проекты вымышлены</span><span class="chip offline">🔒 Работает офлайн</span></div>',
                unsafe_allow_html=True)
    if README.exists():
        st.markdown(readme_for_streamlit(README.read_text(encoding="utf-8")))
    else:
        st.markdown(f"""
### AIID Expert Match
Кейс AIID «Интеллектуальный подбор экспертов» (AI in Engineering Hackathon 2026).
Пользователь описывает задачу обычным языком, система за доли секунды выдаёт топ-3/5 экспертов
и объясняет, почему каждый подходит.

**Как устроен поиск**
- Разбор запроса: словарь синонимов RU/KZ/EN по 23 предметным областям и 13 отраслям, исправление опечаток.
- Ранжирование: гибрид BM25 + TF-IDF по символьным n-граммам + эмбеддинги model2vec
  (`{MODEL_ID}`, лицензия MIT), без torch и без интернета.
- Учёт занятости: частично занятым ×0,93, занятым ×0,85; фильтр по отрасли.
- Обоснования — только факты профиля: совпавшие навыки (в т.ч. «вы искали X → у эксперта Y»),
  ближайший к запросу проект, отрасль, стаж и занятость.

**Данные** — синтетические: {demo_engine.n} экспертов (`data/experts.csv`), схема в `data/SCHEMA.md`.
Свою базу можно загрузить в боковой панели.

**Качество** — вкладка «Метрики» и `results/metrics.json`; отметки 👍/👎 — `results/feedback.csv`.
""")
