"""Оформление Streamlit-приложения: CSS, HTML-карточки, экран загрузки, графики plotly в одном стиле."""
from __future__ import annotations

import difflib
import html
import re

import pandas as pd
import plotly.graph_objects as go

from src.textproc import normalize

PRIMARY = "#4F46E5"
INK, INK_2, MUTED = "#111827", "#4B5563", "#6B7280"
GRID, AXIS, SURFACE = "#EEF0F4", "#D1D5DB", "#FFFFFF"
BEFORE = "#EB6834"          # «до» — проверено валидатором палитры в паре с PRIMARY (все проверки PASS)
STATUS = {                  # статусная палитра: цвет всегда вместе с подписью
    "свободен": ("#0CA30C", "Свободен", "good"),
    "частично занят": ("#FAB219", "Частично занят", "warn"),
    "занят": ("#D03B3B", "Занят", "crit"),
}
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

CSS = """
<style>
:root {
  --primary: #4F46E5; --primary-50: #EEF2FF; --primary-100: #E0E7FF; --primary-700: #3730A3;
  --ink: #111827; --ink-2: #4B5563; --muted: #6B7280; --line: #E5E7EB; --bg: #F7F8FA; --card: #FFFFFF;
}
html, body, [data-testid="stAppViewContainer"] { background: var(--bg); }
.stAppDeployButton, [data-testid="stAppDeployButton"], #MainMenu, footer { display: none !important; }
[data-testid="stHeader"] { background: transparent; }
.block-container, [data-testid="stMainBlockContainer"] {
  max-width: 1180px; padding-top: 1.4rem; padding-bottom: 3rem;
}
@media (max-width: 640px) {
  .block-container, [data-testid="stMainBlockContainer"] { padding: 0.8rem 1rem 2rem 1rem; }
}

/* ---------- шапка ---------- */
.hero { display: flex; flex-direction: column; gap: 12px; margin: 4px 0 6px 0; }
.hero-row { display: flex; align-items: center; gap: 14px; }
.logo { width: 52px; height: 52px; border-radius: 14px; flex: none; color: #fff; font-weight: 800;
  font-size: 20px; display: flex; align-items: center; justify-content: center; letter-spacing: .5px;
  background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%); box-shadow: 0 6px 16px rgba(79,70,229,.25); }
.hero h1 { font-size: 30px; line-height: 1.15; margin: 0; padding: 0; color: var(--ink); font-weight: 800; }
.hero p { margin: 2px 0 0 0; color: var(--ink-2); font-size: 15px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px;
  font-size: 13px; color: var(--ink-2); background: #fff; border: 1px solid var(--line); white-space: nowrap; }
.chip.offline { color: #065F46; background: #ECFDF5; border-color: #A7F3D0; font-weight: 600; }
.chip.synthetic { color: #92400E; background: #FFFBEB; border-color: #FDE68A; font-weight: 600; }
@media (max-width: 640px) { .hero h1 { font-size: 24px; } .logo { width: 44px; height: 44px; font-size: 17px; } }

/* кнопка раскрытия боковой панели — плавающая, не наезжает на текст при прокрутке */
[data-testid="stExpandSidebarButton"] { background: #fff !important; border: 1px solid var(--line) !important;
  border-radius: 10px !important; box-shadow: 0 2px 8px rgba(16,24,40,.08); }

/* ---------- поле запроса и примеры ---------- */
.st-key-query textarea { font-size: 17px !important; line-height: 1.45 !important; }
.st-key-examples { gap: 8px !important; }
.st-key-examples button { border-radius: 999px !important; background: #fff !important; color: var(--primary-700) !important;
  border: 1px solid #C7D2FE !important; padding: 4px 14px !important; min-height: 34px !important; }
.st-key-examples button:hover { background: var(--primary-50) !important; border-color: var(--primary) !important; }
.st-key-examples button p { font-size: 14px !important; }
.section-label { font-size: 13px; color: var(--muted); margin: 2px 0 6px 0; }

/* ---------- сводка запроса ---------- */
.qsum { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 6px 0 2px 0; font-size: 14px; color: var(--ink-2); }
.qsum .tag { background: var(--primary-50); color: var(--primary-700); border-radius: 999px; padding: 3px 10px; font-size: 13px; }
.qsum .fix { background: #FFFBEB; color: #92400E; border-radius: 999px; padding: 3px 10px; font-size: 13px; }
.timing { color: var(--muted); font-size: 14px; margin: 4px 0 12px 0; }

/* ---------- карточка эксперта ---------- */
[class*="st-key-card-"] { background: var(--card); border: 1px solid #ECEEF3; border-radius: 16px;
  box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06); padding: 20px 22px 14px 22px; }
.xcard { display: grid; grid-template-columns: minmax(220px, 270px) 1fr; gap: 26px; }
@media (max-width: 760px) { .xcard { grid-template-columns: 1fr; gap: 14px; } [class*="st-key-card-"] { padding: 16px; } }
.xc-top { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.rank { font-size: 12px; font-weight: 700; color: var(--primary-700); background: var(--primary-50); border-radius: 8px; padding: 2px 8px; }
.xc-name { font-size: 19px; font-weight: 700; color: var(--ink); line-height: 1.25; }
.xc-title { font-size: 14px; color: var(--ink-2); margin-top: 2px; }
.xc-meta { font-size: 13px; color: var(--muted); margin: 8px 0 10px 0; }
.badge { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; border-radius: 999px; padding: 3px 10px; }
.badge i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.badge.good { background: #E8F7EE; color: #166534; } .badge.good i { background: #0CA30C; }
.badge.warn { background: #FEF6E0; color: #92400E; } .badge.warn i { background: #FAB219; }
.badge.crit { background: #FDECEC; color: #991B1B; } .badge.crit i { background: #D03B3B; }
.match { display: flex; align-items: baseline; gap: 8px; margin-top: 14px; }
.pct { font-size: 44px; font-weight: 800; color: var(--ink); line-height: 1; letter-spacing: -1px; }
.pct-label { font-size: 13px; color: var(--muted); }
.meter { height: 8px; border-radius: 999px; background: var(--primary-100); margin-top: 10px; overflow: hidden; }
.meter > div { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #4F46E5, #6366F1); }
.xc-note { font-size: 12px; color: var(--muted); margin-top: 6px; }
.why-h { font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); margin-bottom: 6px; }
ul.why { margin: 0 0 10px 0; padding-left: 18px; }
ul.why li { margin: 0 0 7px 0; font-size: 15px; line-height: 1.5; color: var(--ink); }
.hl { background: var(--primary-50); color: var(--primary-700); font-weight: 650; border-radius: 6px; padding: 0 2px; }
.hq { color: var(--primary-700); font-weight: 600; }
.frag { color: #374151; font-style: italic; }
.ind { font-weight: 600; color: var(--ink); }
.pills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.pill { font-size: 13px; padding: 4px 10px; border-radius: 999px; background: #F3F4F6; color: #4B5563; border: 1px solid #E5E7EB; }
.pill.on { background: var(--primary-50); color: var(--primary-700); border-color: #C7D2FE; font-weight: 650; }
[class*="st-key-card-"] button { min-height: 34px; padding: 2px 14px; border-radius: 10px; }
[class*="st-key-card-"] button p { font-size: 14px; }

/* ---------- панели дашборда ---------- */
[class*="st-key-panel-"] { background: var(--card); border: 1px solid #ECEEF3; border-radius: 16px;
  box-shadow: 0 1px 2px rgba(16,24,40,.05); padding: 16px 18px 8px 18px; }
.tiles { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin: 4px 0 16px 0; }
@media (max-width: 760px) { .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.tile { background: #fff; border: 1px solid #ECEEF3; border-radius: 14px; padding: 14px 16px; }
.tile .lbl { font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 6px; }
.tile .val { font-size: 28px; font-weight: 750; color: var(--ink); margin-top: 4px; }
.tile .sub { font-size: 12.5px; color: var(--muted); }
.tile i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.panel-h { font-size: 16px; font-weight: 700; color: var(--ink); margin: 0 0 2px 0; }
.panel-sub { font-size: 13px; color: var(--muted); margin: 0 0 8px 0; }
.empty { background: #fff; border: 1px dashed #C7D2FE; border-radius: 16px; padding: 22px; color: var(--ink-2); font-size: 15px; }
.note { font-size: 13px; color: var(--muted); }

/* ---------- экран загрузки ---------- */
.boot { max-width: 560px; margin: 8vh auto 0 auto; background: #fff; border: 1px solid #ECEEF3; border-radius: 20px;
  box-shadow: 0 12px 40px rgba(16,24,40,.08); padding: 32px 32px 26px 32px; text-align: left; }
.boot .logo { margin-bottom: 16px; }
.boot h2 { margin: 0 0 6px 0; font-size: 24px; color: var(--ink); font-weight: 800; padding: 0; }
.boot p { margin: 0 0 18px 0; color: var(--ink-2); font-size: 15px; }
.steps { list-style: none; padding: 0; margin: 0 0 18px 0; }
.steps li { display: flex; align-items: center; gap: 10px; font-size: 15px; color: var(--muted); padding: 6px 0; }
.steps li.done { color: var(--ink); } .steps li.now { color: var(--ink); font-weight: 650; }
.dot { width: 20px; height: 20px; border-radius: 50%; flex: none; display: inline-flex; align-items: center; justify-content: center;
  font-size: 12px; border: 2px solid #E5E7EB; color: #fff; }
.done .dot { background: #0CA30C; border-color: #0CA30C; }
.now .dot { border-color: var(--primary-100); border-top-color: var(--primary); animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.track { height: 6px; border-radius: 999px; background: var(--primary-100); overflow: hidden; position: relative; }
.track > div { position: absolute; top: 0; bottom: 0; width: 38%; border-radius: 999px;
  background: linear-gradient(90deg, #4F46E5, #8B5CF6); animation: slide 1.4s ease-in-out infinite; }
@keyframes slide { 0% { left: -38%; } 100% { left: 100%; } }
.boot .foot { margin-top: 14px; font-size: 13px; color: var(--muted); }
</style>
"""


def esc(x) -> str:
    return html.escape(str(x), quote=True)


# ---------------------------------------------------------------------- шапка и загрузка
def hero_html(n_experts: int, model_name: str | None, custom_base: bool) -> str:
    model_chip = (f'<span class="chip">🧠 Модель: {esc(model_name)}</span>' if model_name
                  else '<span class="chip">🧠 Без модели: упрощённый режим</span>')
    base = "своя база" if custom_base else "демо-база"
    return f"""
<div class="hero">
  <div class="hero-row">
    <div class="logo">AE</div>
    <div><h1>AIID Expert Match</h1>
      <p>Подбор экспертов по задаче, описанной обычным языком — русский, қазақша, English</p></div>
  </div>
  <div class="chips">
    <span class="chip offline">🔒 Работает офлайн</span>
    <span class="chip synthetic">🧪 Данные синтетические</span>
    <span class="chip">👥 {n_experts} экспертов · {base}</span>
    {model_chip}
  </div>
</div>"""


BOOT_STEPS = ["Читаем базу экспертов", "Загружаем языковую модель (≈12 с, только при первом запуске)",
              "Строим поисковые индексы и эмбеддинги"]


def boot_html(step: int) -> str:
    items = []
    for i, text in enumerate(BOOT_STEPS):
        cls = "done" if i < step else "now" if i == step else ""
        mark = "✓" if i < step else ""
        items.append(f'<li class="{cls}"><span class="dot">{mark}</span>{esc(text)}</li>')
    return f"""
<div class="boot">
  <div class="logo">AE</div>
  <h2>Готовим AIID Expert Match</h2>
  <p>Всё работает на этом компьютере, без интернета и платных API. Первый запуск занимает около 15 секунд,
     дальше поиск отвечает мгновенно.</p>
  <ul class="steps">{''.join(items)}</ul>
  <div class="track"><div></div></div>
  <div class="foot">🔒 Офлайн · 🧪 данные синтетические</div>
</div>"""


# ---------------------------------------------------------------------- карточка эксперта
QUOTE_RE = re.compile(r"«([^»]+)»|“([^”]+)”")


def highlight(text: str, skills: set[str], requirements: set[str], industry: str = "") -> str:
    """Экранирует текст пункта и подсвечивает цитаты: навыки эксперта — заливкой, слова запроса — цветом,
    отрасль — полужирным, цитату из опыта — курсивом."""
    out, pos = [], 0
    for m in QUOTE_RE.finditer(text):
        out.append(esc(text[pos:m.start()]))
        inner = m.group(1) or m.group(2)
        left, right = ("«", "»") if m.group(1) else ("“", "”")
        key = normalize(inner)
        cls = ("hl" if key in skills else "hq" if key in requirements
               else "ind" if key == normalize(industry) else "frag")
        out.append(f'<span class="{cls}">{left}{esc(inner)}{right}</span>')
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def _years(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} год"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return f"{n} года"
    return f"{n} лет"


def _fmt_factor(f: float) -> str:
    return f"{f:.2f}".replace(".", ",")


def card_html(r, bullets: list[str]) -> str:
    e = r.expert
    color, label, cls = STATUS.get(e["availability"], STATUS["свободен"])
    via = {m["skill"]: m for m in r.matched_skills}
    hl_skills = {normalize(ev.item) for ev in r.evidence if ev.field in ("skills", "title")}
    reqs = {normalize(ev.requirement) for ev in r.evidence} | {normalize(x) for x in r.missing_requirements}

    pills = []
    ordered = [s for s in e["skills_list"] if s in via] + [s for s in e["skills_list"] if s not in via]
    for s in ordered:
        m = via.get(s)
        if m:
            tip = {"literal": "совпало с запросом", "synonym": f"синоним: вы искали «{m['query']}»",
                   "related": f"смежный навык к «{m['query']}»"}.get(m["via"], "совпало")
            pills.append(f'<span class="pill on" title="{esc(tip)}">✓ {esc(s)}</span>')
        else:
            pills.append(f'<span class="pill">{esc(s)}</span>')

    why = "".join(f"<li>{highlight(b, hl_skills, reqs, e['industry'])}</li>" for b in bullets)
    pct = max(0, min(100, r.match_percent))
    note = (f'<div class="xc-note">в рейтинге ×{_fmt_factor(r.availability_factor)} за занятость</div>'
            if r.availability_factor < 1 else "")
    meta = " · ".join(esc(x) for x in (e["industry"], "стаж " + _years(int(e["experience_years"] or 0)),
                                       e.get("city", "")) if x)
    return f"""
<div class="xcard">
  <div>
    <div class="xc-top"><span class="rank">#{r.rank}</span>
      <span class="badge {cls}"><i></i>{esc(label)}</span></div>
    <div class="xc-name">{esc(e['name'])}</div>
    <div class="xc-title">{esc(e['title'])}</div>
    <div class="xc-meta">{meta}</div>
    <div class="match"><span class="pct">{pct}%</span><span class="pct-label">совпадение с запросом</span></div>
    <div class="meter"><div style="width:{pct}%"></div></div>
    {note}
  </div>
  <div>
    <div class="why-h">Почему подходит</div>
    <ul class="why">{why}</ul>
    <div class="pills">{''.join(pills)}</div>
  </div>
</div>"""


def _looks_like_typo(a: str, b: str) -> bool:
    """Показываем только исправления опечаток («аналтик → аналитик»), а не другие формы слова
    («строим → строила», «ритейла → ритейл»): для поиска они равнозначны, а на экране сбивают с толку."""
    if a.startswith(b) or b.startswith(a):
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.84


def query_summary_html(info) -> str:
    parts = []
    if info.concepts:
        parts.append("Поняли запрос так:")
        parts += [f'<span class="tag">{esc(c)}</span>' for c in info.concepts[:8]]
    fixes = [(a, b) for a, b in info.corrections if _looks_like_typo(a, b)]
    if fixes:
        parts += [f'<span class="fix">исправили: {esc(a)} → {esc(b)}</span>' for a, b in fixes[:4]]
    return f'<div class="qsum">{"".join(parts)}</div>' if parts else ""


def tiles_html(tiles: list[tuple[str, str, str, str | None]]) -> str:
    """tiles: (подпись, значение, пояснение, цвет-маркер или None)."""
    out = []
    for label, value, sub, dot in tiles:
        marker = f'<i style="background:{dot}"></i>' if dot else ""
        out.append(f'<div class="tile"><div class="lbl">{marker}{esc(label)}</div>'
                   f'<div class="val">{esc(value)}</div><div class="sub">{esc(sub)}</div></div>')
    return f'<div class="tiles">{"".join(out)}</div>'


# ---------------------------------------------------------------------- графики
def _style(fig: go.Figure, height: int, legend: bool = False) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=4, r=40, t=36 if legend else 8, b=8),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=13, color=INK),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#E5E7EB", font=dict(family=FONT, color=INK, size=13)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left", title=None,
                    font=dict(color=INK_2, size=13)),
        bargap=0.45,
    )
    fig.update_xaxes(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS, tickfont=dict(color=MUTED),
                     fixedrange=True)
    fig.update_yaxes(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS, tickfont=dict(color=INK_2),
                     fixedrange=True)
    return fig


def top_skills_figure(counts: pd.Series, total: int, height: int = 340) -> go.Figure:
    """Одна серия: горизонтальные столбики ≤24px, скруглённый конец, значение у конца."""
    s = counts.sort_values(ascending=True)
    fig = go.Figure(go.Bar(
        x=s.values, y=s.index, orientation="h", marker=dict(color=PRIMARY, cornerradius=4),
        width=0.36, text=[f"{v}" for v in s.values], textposition="outside",
        textfont=dict(color=INK_2, size=13), cliponaxis=False,
        customdata=[f"{v / total:.0%}" for v in s.values],
        hovertemplate="<b>%{y}</b><br>%{x} экспертов · %{customdata} базы<extra></extra>",
    ))
    _style(fig, height)
    fig.update_xaxes(showgrid=True, title=None, rangemode="tozero")
    fig.update_yaxes(showgrid=False, ticksuffix="  ")
    return fig


def _wrap(label: str, width: int = 14) -> str:
    """Длинное название отрасли — в две строки, чтобы подписи не съедали график на телефоне."""
    if len(label) <= width or " " not in label:
        return label
    words, first = label.split(), ""
    while words and len(first) + len(words[0]) <= width:
        first = f"{first} {words.pop(0)}".strip()
    return f"{first}<br>{' '.join(words)}" if first and words else label


def availability_figure(df: pd.DataFrame, height: int = 540) -> go.Figure:
    """Доли занятости по отраслям (100%-стек): статусные цвета с подписями в легенде, 2px зазор поверхности.
    Абсолютные числа — в подсказке и в таблице под графиком."""
    order = df["industry"].value_counts().index[::-1]
    labels = [_wrap(x) for x in order]
    totals = [int((df["industry"] == ind).sum()) for ind in order]
    fig = go.Figure()
    for status, (color, label, _) in STATUS.items():
        vals = [int(((df["industry"] == ind) & (df["availability"] == status)).sum()) for ind in order]
        shares = [100 * v / t if t else 0 for v, t in zip(vals, totals)]
        fig.add_trace(go.Bar(
            name=label, x=shares, y=labels, orientation="h",
            marker=dict(color=color, line=dict(color=SURFACE, width=2)),
            customdata=list(zip(vals, totals, order)),
            hovertemplate=f"<b>%{{customdata[2]}}</b><br>{label}: %{{customdata[0]}} из %{{customdata[1]}} "
                          f"· %{{x:.0f}}%<extra></extra>",
        ))
    _style(fig, height, legend=True)
    fig.update_layout(barmode="stack", bargap=0.3, legend_traceorder="normal")
    fig.update_xaxes(title=None, range=[0, 100], tickvals=[0, 25, 50, 75, 100],
                     ticktext=["0%", "25%", "50%", "75%", "100%"])
    fig.update_yaxes(showgrid=False, ticksuffix="  ")
    return fig


def before_after_figure(rows: list[dict], metric_label: str, height: int = 380) -> go.Figure:
    """Две серии «до» и «после» по наборам запросов; значения на концах столбиков, одна ось."""
    sets = [r["set"] for r in rows]
    fig = go.Figure()
    series = (("before", "До: TF-IDF по словам", BEFORE, -0.155), ("after", "После: гибрид + синонимы", PRIMARY, 0.015))
    for key, name, color, offset in series:
        fig.add_trace(go.Bar(
            name=name, x=sets, y=[r[key] for r in rows], marker=dict(color=color, cornerradius=4),
            width=0.14, offset=offset,   # тонкие столбики (~24px при ширине графика ~550px), 2% зазор
            text=[r[f"{key}_text"] for r in rows], textposition="outside", cliponaxis=False,
            constraintext="none",        # подписи одного размера, plotly не ужимает их под ширину столбика
            textfont=dict(color=INK_2, size=13),
            hovertemplate=f"<b>%{{x}}</b><br>{name}<br>{metric_label}: %{{text}}<extra></extra>",
        ))
    _style(fig, height, legend=True)
    fig.update_layout(barmode="group")
    fig.update_yaxes(range=[0, 1.12], tickformat=".0%", showgrid=True)
    fig.update_xaxes(showgrid=False)
    return fig
