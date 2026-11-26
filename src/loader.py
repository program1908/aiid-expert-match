"""Загрузка CSV экспертов и эталонных запросов в единую схему (см. data/SCHEMA.md).

Сводка по базе:  .venv\\Scripts\\python.exe -m src.loader
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import IO, Union

import pandas as pd

Source = Union[str, Path, bytes, IO]

ROOT = Path(__file__).resolve().parent.parent
EXPERTS_CSV = ROOT / "data" / "experts.csv"
REFERENCE_CSV = ROOT / "data" / "reference_queries.csv"

EXPERT_COLUMNS = [
    "id", "name", "title", "industry", "skills", "experience_years", "bio",
    "projects", "languages", "city", "availability", "available_from", "rating",
]
# необязательные колонки (контакты и цвет аватара): в поиске не участвуют, в поле text не входят
CONTACT_COLUMNS = ["email", "phone", "telegram", "avatar_color"]
AVAILABILITY_LEVELS = ["свободен", "частично занят", "занят"]

EXPERT_ALIASES = {
    "id": ["id", "expert_id", "эксперт_id", "№", "номер", "код"],
    "name": ["name", "full_name", "fio", "фио", "имя", "эксперт", "аты_жөні", "аты-жөні"],
    "title": ["title", "position", "role", "job_title", "должность", "позиция", "роль", "лауазымы"],
    "industry": ["industry", "sector", "domain", "отрасль", "сфера", "сектор", "сала"],
    "skills": ["skills", "competencies", "expertise", "навыки", "компетенции", "экспертиза",
               "дағдылар", "құзыреттер"],
    "experience_years": ["experience_years", "experience", "years", "years_of_experience", "стаж",
                         "опыт", "опыт_лет", "стаж_лет", "тәжірибе"],
    "bio": ["bio", "description", "about", "summary", "описание", "о_себе", "биография", "резюме",
            "сипаттама"],
    "projects": ["projects", "cases", "проекты", "кейсы", "жобалар"],
    "languages": ["languages", "langs", "языки", "тілдер"],
    "city": ["city", "location", "город", "локация", "қала"],
    "availability": ["availability", "status", "busy", "занятость", "статус", "доступность", "загрузка"],
    "available_from": ["available_from", "free_from", "доступен_с", "свободен_с"],
    "rating": ["rating", "score", "рейтинг", "оценка"],
    "email": ["email", "e_mail", "mail", "почта", "эл_почта", "электронная_почта", "пошта"],
    "phone": ["phone", "phone_number", "tel", "телефон", "тел"],
    "telegram": ["telegram", "tg", "телеграм", "телеграмм"],
    "avatar_color": ["avatar_color", "цвет_аватара"],
}
REFERENCE_ALIASES = {
    "query_id": ["query_id", "qid", "id", "№"],
    "query": ["query", "запрос", "text", "question", "вопрос", "сұраныс"],
    "relevant_ids": ["relevant_ids", "relevant", "relevant_experts", "expert_ids", "ids", "эксперты",
                     "релевантные", "answer", "ответ"],
    "style": ["style", "тип", "стиль"],
    "lang": ["lang", "language", "язык"],
    "criteria": ["criteria", "критерий", "comment", "комментарий"],
}


# --------------------------------------------------------------------------- чтение CSV
def _read_text(src: Source) -> str:
    if isinstance(src, (str, Path)):
        raw = Path(src).read_bytes()
    elif isinstance(src, bytes):
        raw = src
    else:  # file-like (например, st.file_uploader)
        raw = src.read()
        raw = raw.encode("utf-8") if isinstance(raw, str) else raw
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _detect_sep(text: str) -> str:
    """Разделитель по строке заголовка: там не бывает ';' из списков навыков."""
    header = text.lstrip().split("\n", 1)[0]
    return max([",", ";", "\t", "|"], key=header.count)


def read_csv_any(src: Source) -> pd.DataFrame:
    text = _read_text(src)
    df = pd.read_csv(io.StringIO(text), sep=_detect_sep(text), dtype=str, keep_default_na=False)
    return df.apply(lambda col: col.str.strip())


def _norm_header(h: str) -> str:
    return re.sub(r"[\s\-]+", "_", str(h).strip().lower().replace("ё", "е"))


def _rename(df: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    lookup = {_norm_header(a): canon for canon, names in aliases.items() for a in names}
    mapping, taken = {}, set()
    for col in df.columns:
        canon = lookup.get(_norm_header(col))
        if canon and canon not in taken:
            mapping[col] = canon
            taken.add(canon)
    return df.rename(columns=mapping)


# --------------------------------------------------------------------------- нормализация значений
def normalize_availability(value: str) -> str:
    s = str(value).strip().lower().replace("ё", "е")
    if not s:
        return "свободен"
    num = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*%?", s)
    if num:  # загрузка в процентах
        load = float(num.group(1).replace(",", "."))
        load = load * 100 if load <= 1 else load
        return "свободен" if load < 30 else "частично занят" if load < 80 else "занят"
    if any(k in s for k in ("частич", "partial", "part-time", "part time", "ішінара", "жартылай")):
        return "частично занят"
    if any(k in s for k in ("не свобод", "недоступ", "not available", "unavailable", "бос емес")):
        return "занят"
    if any(k in s for k in ("не занят", "свобод", "free", "available", "доступ", "бос")):
        return "свободен"
    if any(k in s for k in ("занят", "busy", "occupied", "бос емес")):
        return "занят"
    return "свободен"


def split_list(value: str) -> list[str]:
    s = str(value)
    parts = re.split(r"[;|]" if re.search(r"[;|]", s) else r",", s)
    return [p.strip() for p in parts if p.strip()]


def _to_int(value: str) -> int:
    m = re.search(r"\d+", str(value))
    return int(m.group()) if m else 0


def _to_float(value: str) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    return float(m.group().replace(",", ".")) if m else float("nan")


def build_text(row: pd.Series) -> str:
    """Поле для поиска: title + skills + bio + projects + industry."""
    parts = [row["title"], "; ".join(row["skills_list"]), row["bio"], row["projects"], row["industry"]]
    return ". ".join(p.strip().rstrip(".") for p in parts if p and p.strip())


# --------------------------------------------------------------------------- публичные функции
def load_experts(path: Source = EXPERTS_CSV) -> pd.DataFrame:
    df = _rename(read_csv_any(path), EXPERT_ALIASES)
    known = EXPERT_COLUMNS + CONTACT_COLUMNS
    for col in known:
        if col not in df.columns:
            df[col] = ""
    extra = [c for c in df.columns if c not in known]
    df = df[known + extra].copy()

    df = df[(df["name"] != "") | (df["title"] != "") | (df["skills"] != "") | (df["bio"] != "")]
    df = df.reset_index(drop=True)
    missing_id = df["id"] == ""
    df.loc[missing_id, "id"] = [f"E{i + 1:03d}" for i in df.index[missing_id]]
    if df["id"].duplicated().any():  # дубли id ломают оценку и обратную связь
        df["id"] = [f"E{i + 1:03d}" for i in range(len(df))]

    df["skills_list"] = df["skills"].map(split_list)
    df["skills"] = df["skills_list"].map("; ".join)
    df["experience_years"] = df["experience_years"].map(_to_int)
    df["rating"] = df["rating"].map(_to_float)
    df["availability"] = df["availability"].map(normalize_availability)
    df["industry"] = df["industry"].replace("", "Не указана")
    df["text"] = df.apply(build_text, axis=1)
    return df


def load_reference(path: Source = REFERENCE_CSV) -> pd.DataFrame:
    df = _rename(read_csv_any(path), REFERENCE_ALIASES)
    if "query" not in df.columns or "relevant_ids" not in df.columns:
        raise ValueError(f"в файле эталонов нужны колонки query и relevant_ids, есть: {list(df.columns)}")
    for col in ("query_id", "style", "lang", "criteria"):
        if col not in df.columns:
            df[col] = ""
    df = df[df["query"] != ""].reset_index(drop=True)
    missing = df["query_id"] == ""
    df.loc[missing, "query_id"] = [f"Q{i + 1}" for i in df.index[missing]]
    df["relevant_ids"] = df["relevant_ids"].map(lambda s: [x for x in re.split(r"[;,|\s]+", s) if x])
    return df[["query_id", "query", "relevant_ids", "style", "lang", "criteria"]]


# --------------------------------------------------------------------------- сводка
def summary(experts: pd.DataFrame, refs: pd.DataFrame) -> str:
    out = []
    out.append(f"Экспертов: {len(experts)}")
    out.append(f"Отраслей: {experts['industry'].nunique()}")
    for ind, n in experts["industry"].value_counts().items():
        out.append(f"  {n:3d}  {ind}")
    out.append("Занятость:")
    counts = experts["availability"].value_counts()
    for level in AVAILABILITY_LEVELS:
        n = int(counts.get(level, 0))
        out.append(f"  {n:3d} ({n / len(experts):4.0%})  {level}")
    n_from = int((experts["available_from"] != "").sum())
    out.append(f"  дата освобождения указана у {n_from} экспертов")
    out.append(f"Уникальных навыков: {experts['skills_list'].explode().nunique()}, "
               f"стаж {experts['experience_years'].min()}–{experts['experience_years'].max()} лет, "
               f"длина text {experts['text'].str.len().min()}–{experts['text'].str.len().max()} симв.")

    out.append("\n3 примера строк:")
    for _, r in experts.sample(3, random_state=7).iterrows():
        out.append(f"- {r['id']} | {r['name']} | {r['title']} | {r['industry']} | стаж {r['experience_years']} | "
                   f"{r['availability']}{' с ' + r['available_from'] if r['available_from'] else ''} | "
                   f"рейтинг {r['rating']} | {r['city']}")
        out.append(f"    skills:   {r['skills']}")
        out.append(f"    bio:      {r['bio']}")
        out.append(f"    projects: {r['projects']}")

    ids = set(experts["id"])
    out.append(f"\nЭталонные запросы: {len(refs)}")
    for _, q in refs.iterrows():
        unknown = [x for x in q["relevant_ids"] if x not in ids]
        out.append(f"- {q['query_id']} [{q['style']}, {q['lang']}] «{q['query']}»")
        out.append(f"    релевантные ({len(q['relevant_ids'])}): {', '.join(q['relevant_ids'])}"
                   + (f"  ⚠ нет в базе: {unknown}" if unknown else ""))
        if q["criteria"]:
            out.append(f"    критерий: {q['criteria']}")
    return "\n".join(out)


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(summary(load_experts(), load_reference()))
