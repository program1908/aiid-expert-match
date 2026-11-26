"""Гибридный поиск экспертов: BM25 + символьный TF-IDF + эмбеддинги model2vec + синонимы + занятость.

    engine = ExpertSearch()                       # база data/experts.csv, модель из models/ (если есть)
    results = engine.search("нужен эксперт по SIEM в банке", k=5, industry=None)

Сигналы (каждый в 0..1, абсолютный, а не «лучший = 1»):
  bm25     — доля требований запроса, найденных в профиле, взвешенная по idf. Требование —
             понятие из словаря синонимов (все его RU/KZ/EN варианты) или отдельное слово.
             Наличие слова в профиле считается по формуле BM25 (насыщение по tf, длина документа).
  char     — косинус TF-IDF по символьным n-граммам (ловит опечатки и формы слов).
  semantic — косинус эмбеддингов model2vec (профиль целиком и лучший фрагмент).
char и semantic калибруются на самой базе: (сходство − медиана по базе) / типичный отрыв
«своего» эксперта от фона. Поэтому на запрос без совпадений проценты получаются низкими.

Релевантность = взвешенная сумма сигналов; процент совпадения = 100 × релевантность;
итоговый скор = релевантность × множитель занятости (см. src/config.py).
Для казахских и английских запросов (detect_lang) char не учитывается, а его вес делится между bm25 и
semantic пропорционально: профили почти все на русском, и n-граммы казахского/английского запроса совпадают
с ними только случайно (общие суффиксы, «тау-кен» ↔ «кен орындары»). См. effective_weights.
Если модели нет в models/, поиск работает на BM25 + char, без ошибок и без обращений в сеть.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import MODEL_FILES, SearchConfig
from src.loader import load_experts
from src.synonyms import SynonymIndex
from src.textproc import STOPWORDS, TOKEN_RE, Speller, content_words, detect_lang, normalize, stem, stems, words

log = logging.getLogger(__name__)
KIND_ORDER = {"literal": 3, "synonym": 2, "related": 1, "context": 0}
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def effective_weights(weights: dict[str, float], lang: str, has_model: bool) -> dict[str, float]:
    """Веса сигналов для запроса на языке lang (ru / kz / en).

    Русский запрос — веса как в конфиге. Казахский или английский — char выключен, его вес делится между
    bm25 и semantic пропорционально их весам (0.1/0.45/0.45 → 0.18/0/0.82): сумма остаётся 1, поэтому
    проценты сопоставимы с русскими запросами. Без модели char — единственный смысловой сигнал, его не трогаем.
    """
    if lang == "ru" or not has_model or not weights.get("char"):
        return dict(weights)
    rest = {k: v for k, v in weights.items() if k != "char"}
    total = sum(rest.values())
    if total <= 0:
        return dict(weights)
    return {**{k: v / total for k, v in rest.items()}, "char": 0.0}


def load_model(model_dir=None):
    """Модель model2vec из локальной папки или None (тогда поиск работает без эмбеддингов).

    Только локальные файлы, без обращений в сеть. Загрузка ~12 с — вызывающий код кеширует результат.
    """
    from src.config import MODEL_DIR
    d = Path(model_dir or MODEL_DIR)
    if not all((d / f).exists() for f in MODEL_FILES):
        log.info("модель не найдена в %s — семантический сигнал выключен", d)
        return None
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    try:
        from model2vec import StaticModel
        return StaticModel.from_pretrained(str(d))
    except Exception as exc:                          # тихо работаем без модели
        log.warning("модель не загрузилась (%s) — семантический сигнал выключен", exc)
        return None


@dataclass(frozen=True)
class ProfileItem:
    """Фрагмент профиля: навык, должность, проект, предложение bio или отрасль."""
    field: str                 # skills | title | projects | bio | industry
    text: str
    stems: frozenset[str]      # все основы фрагмента
    free: frozenset[str]       # основы вне словарных фраз (для одиночных слов запроса)


@dataclass
class Evidence:
    """Чем профиль закрывает требование запроса — только факты профиля."""
    requirement: str           # как требование звучало в запросе
    kind: str                  # literal | synonym | related | context
    field: str                 # где найдено: skills | title | projects | bio | industry
    item: str                  # текст навыка / проекта / предложения профиля
    term: str                  # какая запись словаря (или слово) совпала


@dataclass
class Unit:
    """Одно требование запроса: понятие из словаря или отдельное слово."""
    label: str                                                  # как это звучало в запросе
    kind: str                                                   # "concept" | "term"
    groups: list[str]
    variants: list[tuple[tuple[str, ...], float, str, str]]     # (основы, вес, вид совпадения, запись)
    weight: float = 0.0                                         # важность (idf); 0 — нет в базе
    context: bool = False                                       # отрасль/контекст заказчика, не навык


@dataclass
class QueryInfo:
    query: str
    words: list[str]                     # значимые слова (после исправления опечаток)
    corrections: list[tuple[str, str]]   # (было, стало)
    stems: list[str]
    units: list[Unit]
    concepts: list[str]                  # найденные понятия словаря
    unknown: list[str]                   # требования, которых нет ни в одном профиле
    elapsed: float = 0.0


@dataclass
class SearchResult:
    rank: int
    expert: dict
    score: float                 # итоговый (с учётом занятости)
    relevance: float             # 0..1 без учёта занятости
    match_percent: int           # 100 × relevance
    bm25: float
    char: float
    semantic: float
    semantic_raw: float          # «сырой» косинус эмбеддингов
    availability_factor: float
    matched_skills: list[dict] = field(default_factory=list)       # {"skill", "query", "via"}
    matched_requirements: list[str] = field(default_factory=list)  # требования, закрытые профилем
    missing_requirements: list[str] = field(default_factory=list)  # ключевые понятия, которых нет в профиле
    missing_context: list[str] = field(default_factory=list)       # отрасль из запроса, не совпавшая с профилем
    evidence: list[Evidence] = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.expert["id"]

    def to_dict(self) -> dict:
        return asdict(self)


class ExpertSearch:
    def __init__(self, experts: pd.DataFrame | None = None, config: SearchConfig | None = None,
                 use_model: bool = True, use_synonyms: bool = True, model=None):
        """use_synonyms=False — без словаря синонимов (для сравнения); model — уже загруженная модель."""
        t0 = time.perf_counter()
        self.cfg = config or SearchConfig()
        self.df = (load_experts() if experts is None else experts).reset_index(drop=True)
        self.n = len(self.df)
        self.syn = SynonymIndex() if use_synonyms else SynonymIndex(groups=[])
        self._build_lexical()
        self._build_char()
        self.model = model if model is not None else (self._load_model() if use_model else None)
        self._build_semantic()
        self._calibrate()
        self.build_seconds = time.perf_counter() - t0

    @property
    def has_model(self) -> bool:
        return self.model is not None

    @property
    def weights(self) -> dict[str, float]:
        return self.cfg.weights if self.has_model else self.cfg.weights_no_model

    def weights_for(self, lang: str) -> dict[str, float]:
        """Веса для запроса на языке lang (см. effective_weights)."""
        return effective_weights(self.weights, lang, self.has_model)

    # ------------------------------------------------------------------ индексы
    def _build_lexical(self) -> None:
        df = self.df
        docs = []
        for r in df.itertuples():
            # title и навыки — дважды: это самые надёжные поля профиля
            toks = (stems(r.title) * 2 + stems("; ".join(r.skills_list)) * 2 + stems(r.bio)
                    + stems(r.projects) + stems(r.industry))
            docs.append(toks or ["_"])
        k1, b = self.cfg.bm25_k1, self.cfg.bm25_b
        self.bm25 = BM25Okapi(docs, k1=k1, b=b)
        self.idf: dict[str, float] = self.bm25.idf
        self._dl_norm = k1 * (1 - b + b * np.asarray(self.bm25.doc_len, dtype=float) / self.bm25.avgdl)
        self._presence_cache: dict[tuple, np.ndarray] = {}

        # Слова профиля внутри фраз словаря («защита персональных данных») «связаны»: одиночное слово
        # запроса («персональные скидки») совпадает с ними слабее, чем со свободным употреблением.
        self._phrases: dict[str, list[tuple[str, ...]]] = defaultdict(list)
        for vs in self.syn.variants.values():
            for v in vs:
                if len(v.stems) > 1:
                    self._phrases[v.stems[0]].append(v.stems)
        self.tf_free: list[Counter] = []
        for toks in docs:
            mask = self._bound_mask(toks)
            self.tf_free.append(Counter(t for t, is_bound in zip(toks, mask) if not is_bound))
        self._items_cache: dict[int, list[ProfileItem]] = {}

        vocab = set(STOPWORDS) | self.syn.vocabulary()
        for t in df["text"]:
            vocab.update(words(t))
        self.speller = Speller(vocab, known_stems=set(self.idf) | set(self.syn.by_stem))

    def _bound_mask(self, toks: list[str]) -> list[bool]:
        """True для основ, стоящих внутри многословной фразы словаря."""
        bound = [False] * len(toks)
        for i, t in enumerate(toks):
            for p in self._phrases.get(t, ()):
                if tuple(toks[i:i + len(p)]) == p:
                    bound[i:i + len(p)] = [True] * len(p)
        return bound

    def profile_items(self, i: int) -> list[ProfileItem]:
        """Фрагменты профиля эксперта i (кешируются)."""
        if i not in self._items_cache:
            r = self.df.iloc[i]
            raw = [("skills", s) for s in r["skills_list"]] + [("title", r["title"])]
            raw += [("projects", p.strip()) for p in str(r["projects"]).split(";") if p.strip()]
            raw += [("bio", s.strip()) for s in SENT_SPLIT.split(str(r["bio"])) if s.strip()]
            raw += [("industry", r["industry"])]
            items = []
            for fld, text in raw:
                st = stems(text)
                mask = self._bound_mask(st)
                items.append(ProfileItem(fld, text, frozenset(st),
                                         frozenset(t for t, b in zip(st, mask) if not b)))
            self._items_cache[i] = items
        return self._items_cache[i]

    def _presence(self, t: str, free_only: bool = False) -> np.ndarray:
        """Насколько основа t «присутствует» в каждом профиле: BM25-насыщение tf, 0..1.

        free_only — для одиночных слов запроса: вхождения внутри фраз словаря весят bound_term_weight.
        """
        lam = self.cfg.bound_term_weight if free_only else 1.0
        key = (t, lam)
        if key not in self._presence_cache:
            tf = np.array([d.get(t, 0) for d in self.bm25.doc_freqs], dtype=float)
            if lam != 1.0:
                free = np.array([d.get(t, 0) for d in self.tf_free], dtype=float)
                tf = free + lam * (tf - free)
            sat = tf * (self.cfg.bm25_k1 + 1) / (tf + self._dl_norm)
            self._presence_cache[key] = np.minimum(1.0, sat)
        return self._presence_cache[key]

    def _build_char(self) -> None:
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=self.cfg.char_ngram,
                                        sublinear_tf=True, lowercase=False)
        self.char_docs = self.char_vec.fit_transform([" ".join(content_words(t)) for t in self.df["text"]])

    def _char_matrix(self, texts: list[str]) -> np.ndarray:
        """Косинусы [профиль × запрос]."""
        q = self.char_vec.transform(texts)
        return (self.char_docs @ q.T).toarray()

    # ------------------------------------------------------------------ эмбеддинги
    def _load_model(self):
        return load_model(self.cfg.model_dir)

    def _encode(self, texts: list[str]) -> np.ndarray:
        emb = np.asarray(self.model.encode(texts), dtype=np.float32)
        norms = np.linalg.norm(emb, axis=1, keepdims=True)
        return emb / np.where(norms == 0, 1, norms)

    def _build_semantic(self) -> None:
        self.doc_emb = self.chunk_emb = None
        self.chunks: list[str] = []
        self.chunk_owner = np.zeros(0, dtype=int)
        if not self.has_model:
            return
        owner = []
        for i, r in enumerate(self.df.itertuples()):
            parts = [f"{r.title}. {'; '.join(r.skills_list)}"]
            parts += [s.strip() for s in SENT_SPLIT.split(r.bio) if s.strip()]
            parts += [p.strip() for p in r.projects.split(";") if p.strip()]
            self.chunks += parts
            owner += [i] * len(parts)
        self.chunk_owner = np.asarray(owner)
        self._chunk_starts = np.flatnonzero(np.r_[True, np.diff(self.chunk_owner) != 0])

        texts = list(self.df["text"]) + self.chunks
        key = hashlib.sha1((Path(self.cfg.model_dir).name + "\x00" + "\x00".join(texts)).encode()).hexdigest()
        emb = self._read_cache(key, len(texts))
        if emb is None:
            emb = self._encode(texts)
            self._write_cache(key, emb)
        self.doc_emb, self.chunk_emb = emb[: self.n], emb[self.n:]

    def _read_cache(self, key: str, rows: int) -> np.ndarray | None:
        path = self.cfg.emb_cache
        if not path:
            return None
        meta = Path(path).with_suffix(".json")
        try:
            if json.loads(meta.read_text(encoding="utf-8")).get("key") == key:
                emb = np.load(path)
                if emb.shape[0] == rows:
                    return emb
        except (OSError, ValueError):
            pass
        return None

    def _write_cache(self, key: str, emb: np.ndarray) -> None:
        path = self.cfg.emb_cache
        if not path:
            return
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            np.save(path, emb)
            Path(path).with_suffix(".json").write_text(
                json.dumps({"key": key, "rows": int(emb.shape[0]), "experts": self.n,
                            "model": Path(self.cfg.model_dir).name}, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            log.warning("не удалось сохранить кеш эмбеддингов: %s", exc)

    def _sem_matrix(self, texts: list[str]) -> np.ndarray:
        """Сходство [профиль × запрос] по режиму semantic_mode."""
        q = self._encode(texts)
        doc = self.doc_emb @ q.T
        if self.cfg.semantic_mode == "doc":
            return doc
        best_chunk = np.maximum.reduceat(self.chunk_emb @ q.T, self._chunk_starts, axis=0)
        if self.cfg.semantic_mode == "chunk":
            return best_chunk
        return (doc + best_chunk) / 2

    # ------------------------------------------------------------------ калибровка
    def _calibrate(self) -> None:
        """Типичный отрыв «своего» профиля от медианы базы, если запрос — должность эксперта.

        Делим на него, чтобы сигналы char/semantic стали сопоставимы по шкале с BM25-покрытием.
        """
        pseudo = [" ".join(content_words(t)) for t in self.df["title"]]
        idx = np.arange(self.n)

        def scale(m: np.ndarray) -> float:
            gaps = m[idx, idx] - np.median(m, axis=0)
            return float(max(np.median(gaps), 1e-6))

        self.char_scale = scale(self._char_matrix(pseudo))
        self.sem_scale = scale(self._sem_matrix(pseudo)) if self.has_model else 1.0

    @staticmethod
    def _calibrated(raw: np.ndarray, scale: float) -> np.ndarray:
        return np.clip((raw - np.median(raw)) / scale, 0.0, 1.0)

    # ------------------------------------------------------------------ разбор запроса
    @staticmethod
    def _query_spans(query: str, n_words: int) -> list[tuple[int, int]] | None:
        """Где в исходном запросе стоит каждое значимое слово (для дословных меток требований)."""
        norm = normalize(query)
        if len(norm) != len(query):
            return None
        spans = [(m.start(), m.end()) for m in TOKEN_RE.finditer(norm)
                 if len(m.group()) > 1 and m.group() not in STOPWORDS]
        return spans if len(spans) == n_words else None

    @staticmethod
    def _label(query: str, spans, positions, fallback: str) -> str:
        """Дословный фрагмент запроса: первая непрерывная группа слов понятия («снимкам с камер»)."""
        if not spans:
            return fallback
        ps = sorted(positions)
        end = ps[0]
        for p in ps[1:]:
            if p != end + 1:
                break
            end = p
        return query[spans[ps[0]][0]:spans[end][1]]

    def analyze(self, query: str) -> QueryInfo:
        raw = content_words(query)
        fixed, corrections = [], []
        for w in raw:
            c = self.speller.correct(w)
            if c != w:
                corrections.append((w, c))
            fixed.append(c)
        st = [stem(w) for w in fixed]
        spans = self._query_spans(query, len(raw))

        units: list[Unit] = []
        covered: set[int] = set()
        concepts: list[str] = []
        for m in self.syn.detect(st):
            covered |= m.positions
            label = self._label(query, spans, m.positions, " ".join(fixed[p] for p in sorted(m.positions)))
            variants: dict[tuple[str, ...], tuple[tuple[str, ...], float, str, str]] = {}

            def add(v_stems, weight, kind, term):
                if v_stems and (v_stems not in variants or variants[v_stems][1] < weight):
                    variants[v_stems] = (v_stems, weight, kind, term)

            add(tuple(st[p] for p in sorted(m.positions)), 1.0, "literal", label)
            for g in m.groups:
                concepts.append(self.syn.title(g))
                for v in self.syn.variants[g]:
                    literal = v.term in m.matched_terms
                    add(v.stems, 1.0 if literal else self.cfg.synonym_weight, "literal" if literal else "synonym",
                        v.term)
            for g in m.groups:
                for r in self.syn.related.get(g, ()):
                    if r not in m.groups:
                        for v in self.syn.variants.get(r, ()):
                            add(v.stems, self.cfg.related_weight, "related", v.term)
            units.append(Unit(label, "concept", list(m.groups), list(variants.values())))

        seen_terms: set[str] = set()
        for i, s in enumerate(st):
            if i in covered or s in seen_terms:
                continue
            seen_terms.add(s)
            label = self._label(query, spans, [i], fixed[i])
            units.append(Unit(label, "term", [], [((s,), 1.0, "literal", fixed[i])]))

        for u in units:
            u.weight = self._unit_weight(u)
            if u.groups and all(g.startswith("ind_") for g in u.groups):
                u.context = True
                u.weight *= self.cfg.industry_concept_weight
            elif u.kind == "term":
                u.weight *= self.cfg.term_unit_weight
        return QueryInfo(query=query, words=fixed, corrections=corrections, stems=st, units=units,
                         concepts=list(dict.fromkeys(concepts)),
                         unknown=[u.label for u in units if u.weight == 0])

    def _unit_weight(self, u: Unit) -> float:
        def v_idf(v_stems):
            return float(np.mean([self.idf[t] for t in v_stems])) if all(t in self.idf for t in v_stems) else None

        for kind, mult in (("literal", 1.0), ("synonym", 1.0), ("related", self.cfg.related_weight)):
            vals = [x for x in (v_idf(v[0]) for v in u.variants if v[2] == kind) if x is not None]
            if vals:
                return max(vals) * mult
        return 0.0

    # ------------------------------------------------------------------ сигналы
    def _lexical(self, info: QueryInfo) -> tuple[np.ndarray, list[np.ndarray]]:
        num, den, per_unit = np.zeros(self.n), 0.0, []
        for u in info.units:
            s = np.zeros(self.n)
            if u.weight > 0:
                free_only = u.kind == "term"
                for v_stems, w, _, _ in u.variants:
                    if all(t in self.idf for t in v_stems):
                        # фраза засчитывается, только если в профиле есть все её слова
                        s = np.maximum(s, w * np.min([self._presence(t, free_only) for t in v_stems], axis=0))
                num += u.weight * s
                den += u.weight
            per_unit.append(s)
        return (num / den if den else num), per_unit

    def _char(self, info: QueryInfo) -> np.ndarray:
        text = " ".join(dict.fromkeys(content_words(info.query) + info.words))
        if not text:
            return np.zeros(self.n)
        return self._calibrated(self._char_matrix([text])[:, 0], self.char_scale)

    def _semantic_text(self, info: QueryInfo) -> str:
        """Текст запроса для эмбеддингов: слова запроса + названия найденных понятий-навыков.

        Отрасли-контекст («нефти», «банков», «акимат») в расширение не добавляются: они уже есть в словах
        запроса, а повторное название отрасли перетягивало выдачу к отрасли в ущерб навыку
        («нужен кто-то по нефти и ИИ» → нефтяники без ИИ).
        """
        text = " ".join(info.words)
        if self.cfg.semantic_expand and info.concepts:
            context = {self.syn.title(g) for u in info.units if u.context for g in u.groups}
            skills = [c for c in info.concepts if c not in context]
            if skills:
                text += ". " + "; ".join(skills)
        return text.strip()

    def _semantic(self, info: QueryInfo) -> tuple[np.ndarray, np.ndarray]:
        text = self._semantic_text(info)
        if not self.has_model or not text:
            return np.zeros(self.n), np.zeros(self.n)
        raw = self._sem_matrix([text])[:, 0]
        return self._calibrated(raw, self.sem_scale), raw

    def signals(self, query: str) -> tuple[QueryInfo, dict[str, np.ndarray], list[np.ndarray]]:
        """Все сигналы по всем экспертам (для подбора весов и отладки)."""
        info = self.analyze(query)
        lex, per_unit = self._lexical(info)
        sem, sem_raw = self._semantic(info)
        return info, {"bm25": lex, "char": self._char(info), "semantic": sem, "semantic_raw": sem_raw}, per_unit

    # ------------------------------------------------------------------ поиск
    def search(self, query: str, k: int = 5, industry=None, consider_availability: bool = True,
               exclude=()) -> list[SearchResult]:
        return self.search_with_info(query, k, industry, consider_availability, exclude)[0]

    def search_with_info(self, query: str, k: int = 5, industry=None, consider_availability: bool = True,
                         exclude=()) -> tuple[list[SearchResult], QueryInfo]:
        t0 = time.perf_counter()
        info, sig, _ = self.signals(query)
        w = self.weights_for(detect_lang(query))
        relevance = sum(w.get(name, 0.0) * sig[name] for name in ("bm25", "char", "semantic"))

        factors = np.ones(self.n)
        if consider_availability:
            f = self.cfg.availability_factors
            factors = self.df["availability"].map(lambda a: f.get(a, 1.0)).to_numpy(dtype=float)
        score = relevance * factors

        mask = np.ones(self.n, dtype=bool)
        if industry:
            wanted = {industry.lower()} if isinstance(industry, str) else {i.lower() for i in industry}
            mask &= self.df["industry"].str.lower().isin(wanted).to_numpy()
        if exclude:
            mask &= ~self.df["id"].isin(set(exclude)).to_numpy()

        rating = pd.to_numeric(self.df["rating"], errors="coerce").fillna(0).to_numpy()
        order = [i for i in np.argsort(-(score + 1e-6 * rating), kind="stable") if mask[i]][:k]

        results = []
        for rank, i in enumerate(order, 1):
            ev, missing, missing_ctx = self.requirement_evidence(i, info)
            results.append(SearchResult(
                rank=rank,
                expert=self.df.iloc[i].drop(labels=["text"]).to_dict(),
                score=round(float(score[i]), 4),
                relevance=round(float(relevance[i]), 4),
                match_percent=int(round(100 * float(relevance[i]))),
                bm25=round(float(sig["bm25"][i]), 4),
                char=round(float(sig["char"][i]), 4),
                semantic=round(float(sig["semantic"][i]), 4),
                semantic_raw=round(float(sig["semantic_raw"][i]), 4),
                availability_factor=float(factors[i]),
                matched_skills=[{"skill": e.item, "query": e.requirement, "via": e.kind}
                                for e in ev if e.field == "skills"],
                matched_requirements=[e.requirement for e in ev],
                missing_requirements=missing,
                missing_context=missing_ctx,
                evidence=ev,
            ))
        info.elapsed = time.perf_counter() - t0
        return results, info

    # ------------------------------------------------------------------ разбор требований (для обоснований)
    def requirement_evidence(self, i: int, info: QueryInfo) -> tuple[list[Evidence], list[str], list[str]]:
        """Какие требования запроса закрывает профиль эксперта i и чем именно.

        Возвращает (доказательства, ключевые понятия без совпадения, отрасли из запроса без совпадения).
        Обычные слова вне словаря без совпадения не считаются «пропущенными требованиями»: в бытовом
        запросе это чаще описание ситуации, чем требование.
        """
        items = self.profile_items(i)
        evidence, missing, missing_ctx = [], [], []
        for u in info.units:
            if u.weight <= 0:
                continue
            e = self._find_evidence(u, items)
            if e:
                evidence.append(e)
            elif u.context:
                missing_ctx.append(u.label)
            elif u.kind == "concept":
                missing.append(u.label)
        evidence.sort(key=lambda e: -KIND_ORDER[e.kind])
        return evidence, missing, missing_ctx

    @staticmethod
    def _find_evidence(u: Unit, items: list[ProfileItem]) -> Evidence | None:
        if u.kind == "term":
            # одиночное слово: только свободное употребление, не внутри словарной фразы
            # («персональные» не совпадает с «защитой персональных данных»)
            t = u.variants[0][0][0]
            for fld in ("skills", "title", "projects", "bio"):
                for it in items:
                    if it.field == fld and t in it.free:
                        return Evidence(u.label, "literal", fld, it.text, u.label)
            return None

        variants = sorted(u.variants, key=lambda v: (-KIND_ORDER[v[2]], -v[1]))
        phrases = [set(v[0]) for v in u.variants if len(v[0]) > 1]

        def hit(v_stems, it: ProfileItem) -> bool:
            if not set(v_stems) <= it.stems:
                return False
            if len(v_stems) > 1:
                return True
            # одно слово понятия считается, если стоит в профиле свободно или внутри фразы
            # того же понятия («банк» в «банке второго уровня»), но не внутри чужой фразы
            s = v_stems[0]
            return s in it.free or any(s in p and p <= it.stems for p in phrases)

        if u.context:
            # отрасль — контекст: ищем в отрасли эксперта, затем в проектах и bio
            for fld in ("industry", "projects", "bio"):
                for it in items:
                    if it.field != fld:
                        continue
                    for v_stems, _, kind, term in variants:
                        if kind != "related" and hit(v_stems, it):
                            return Evidence(u.label, "context", fld, it.text, term)
            return None

        # навык: сначала прямое совпадение или синоним в навыках/должности, затем в опыте,
        # и только потом смежное понятие в навыках
        passes = ((("skills", "title"), ("literal", "synonym")),
                  (("projects", "bio"), ("literal", "synonym")),
                  (("skills", "title"), ("related",)))
        for fields, kinds in passes:
            for fld in fields:
                for it in items:
                    if it.field != fld:
                        continue
                    for v_stems, _, kind, term in variants:
                        if kind in kinds and hit(v_stems, it):
                            return Evidence(u.label, kind, fld, it.text, term)
        return None


# ---------------------------------------------------------------------- CLI
def _print_results(engine: ExpertSearch, query: str, k: int, industry=None) -> None:
    results, info = engine.search_with_info(query, k=k, industry=industry)
    print(f"\n» {query}")
    if info.corrections:
        print("  опечатки: " + ", ".join(f"{a}→{b}" for a, b in info.corrections))
    print(f"  понятия: {', '.join(info.concepts) or '—'}"
          + (f" | нет в базе: {', '.join(info.unknown)}" if info.unknown else ""))
    print(f"  время ответа: {info.elapsed * 1000:.0f} мс")
    for r in results:
        e = r.expert
        tags = ", ".join(f"{m['skill']}" + ("" if m["via"] == "literal" else f" ←{m['query']}")
                         for m in r.matched_skills[:4])
        print(f"  {r.rank}. {r.match_percent:3d}%  {e['id']} {e['name']} — {e['title']} | {e['industry']} | "
              f"{e['availability']}  [bm25 {r.bm25:.2f} · char {r.char:.2f} · sem {r.semantic:.2f}]")
        if tags:
            print(f"       навыки: {tags}")


if __name__ == "__main__":
    import argparse
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Поиск экспертов из командной строки")
    ap.add_argument("queries", nargs="*")
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--industry")
    ap.add_argument("--no-model", action="store_true", help="без эмбеддингов (как если бы модели не было)")
    args = ap.parse_args()

    t0 = time.perf_counter()
    eng = ExpertSearch(use_model=not args.no_model)
    print(f"Загрузка: {eng.n} экспертов, модель: {'да' if eng.has_model else 'нет'}, "
          f"{time.perf_counter() - t0:.1f} с; веса {eng.weights}")
    for q in args.queries or ["Нужен эксперт по кибербезопасности банков, желательно с опытом внедрения SIEM"]:
        _print_results(eng, q, args.k, args.industry)
