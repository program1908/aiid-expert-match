"""Обработка текста RU/KZ/EN: нормализация, стоп-слова, грубый стемминг, исправление опечаток.

Стемминг намеренно простой: отрезаем одно русское окончание (или цепочку казахских суффиксов,
или английский суффикс) и обрезаем кириллическую основу до 7 символов. Этого достаточно,
чтобы «банков / банки / банк» и «прогнозирование / прогнозирования / прогноз» совпадали.
"""
from __future__ import annotations

import difflib
import re
from collections import defaultdict
from functools import lru_cache
from typing import Iterable

KZ_LETTERS = frozenset("әғқңөұүһі")
TOKEN_RE = re.compile(r"[0-9a-zа-яәғқңөұүһі]+")
CYR_RE = re.compile(r"[а-яәғқңөұүһі]")
# несклоняемые заимствования на гласную + «о» (видео, радио, аудио) не обрезаем:
# иначе «видео» → «виде» совпадает с «видеть»
INDECLINABLE_RE = re.compile(r"[аеиоуя]о$")
STEM_MAX = 7

STOP_RU = set("""
и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот
от меня еще нет о об из ему когда даже ну ли если уже или ни быть был него до вас нибудь уж вам ведь там
потом себя ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже
себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы
нее сейчас были куда зачем всех можно при хоть после над больше тот через эти нас про всего них какая
много три эту моя свою этой перед лучше чуть том такой им более всегда всю между это эта также который
которая которые которого которой которым котором нужен нужна нужно нужны требуется требуются ищу ищем
ищет найти подобрать подберите помогите помочь поможет хотим планируем нам наш наша наше наши
эксперт эксперта эксперты экспертов экспертом специалист специалиста специалисты специалистов
человек человека людей опыт опытом опыта опытный опытная опытного желательно обязательно важно
именно очень либо сделать делать работать работал работала работы работа работе работу уметь умеет
год года лет сфере сфера сферы области область направлении направление кто-то кого-то кто-нибудь
""".split())
STOP_KZ = set("""
және мен бен пен үшін бойынша керек қажет маман маманы мамандар сарапшы сарапшылар тәжірибелі
тәжірибесі тәжірибе бар жоқ бізге біз біздің іздеймін іздейміз ол бұл сол осы да де та те ма ме ба
бе па пе немесе әрі ғана өте жұмыс істеген саласында саласы саласындағы адам кім қандай көмек
көмектесетін
""".split())
STOP_EN = set("""
a an the for with to of in on and or we i our us my me you your need needs needed looking look seeking
seek want wanted someone somebody anyone expert experts specialist specialists professional experience
experienced who that which is are be been have has had can could will would should at by as from it its
this these those please help hire hiring find years year strong good background knowledge skill skills
""".split())
STOPWORDS = frozenset(STOP_RU | STOP_KZ | STOP_EN)

RU_SUFFIXES = sorted(set("""
иями ями ами ованием ованиям ованиях ования ование ованию овании ениями ением ениям ениях ения ение
ению ении ений аниями анием ания ание анию ании аний остями остью остей ости ость ировать ированный
ированная ированное ированные ированного ировал ировала ировка ировки ого его ому ему ыми ими ым им ых их ой ей ий ый ая яя ое
ее ые ие ую юю ов ев ом ем ам ям ах ях ию ия ии ья ье ьи ью ть ет ют ит ят ал ил ла ли ло а я о е ы и у ю ь й
""".split()), key=len, reverse=True)
KZ_SUFFIXES = sorted(set("""
лар лер дар дер тар тер ы і сы сі ын ін ың ің ымыз іміз ыңыз іңіз ның нің дың дің тың тің ға ге қа ке
на не ны ні ды ді ты ті да де та те нда нде дан ден тан тен нан нен мен бен пен ғы гі қы кі дағы дегі
тағы тегі ндағы ндегі лы лі лық лік дық дік тық тік
""".split()), key=len, reverse=True)
# окончания, которые почти не встречаются в русском: по ним казахское слово узнаём без спецбукв
KZ_ONLY_ENDINGS = ("ларын", "дарын", "тарын", "ларды", "дарды", "тарды", "ларда", "дарда", "тарда",
                   "лардан", "дардан", "тардан", "лары", "дары", "тары", "ында", "ынан", "ыны", "ымен")
EN_SUFFIXES = ("ations", "ation", "ments", "ment", "ings", "ing", "ers", "er", "ies", "es", "ed", "ly", "s")


def normalize(text) -> str:
    return str(text).lower().replace("ё", "е")


def words(text) -> list[str]:
    """Нормализованные слова длиной от 2 символов (дефисы и слэши разбивают слово)."""
    return [w for w in TOKEN_RE.findall(normalize(text)) if len(w) > 1]


def content_words(text) -> list[str]:
    return [w for w in words(text) if w not in STOPWORDS]


# язык запроса: нужен и движку (src/search.py — веса сигналов), и обоснованиям (src/explain.py)
LAT_RE = re.compile(r"[a-z]")
KZ_MARKERS = {"керек", "қажет", "маман", "сарапшы", "бойынша", "және", "үшін", "бізге", "іздеймін",
              "іздейміз", "тәжірибесі", "тәжірибелі"}


def detect_lang(query: str) -> str:
    """kz — казахские буквы или служебные слова; en — нет кириллицы и есть английское служебное слово
    («we need…», «with…»); иначе ru (по умолчанию: запрос «SIEM» или «Kafka Spark» — это ещё не английский,
    «внедрение SIEM в банке» и «Python для ML» — русские)."""
    t = normalize(query)
    ws = words(t)
    if KZ_LETTERS.intersection(t) or KZ_MARKERS.intersection(ws):
        return "kz"
    if not CYR_RE.search(t) and LAT_RE.search(t) and STOP_EN.intersection(ws):
        return "en"
    return "ru"


# глагольное «-ть» отрезаем, только если остаётся основа от 4 букв: иначе «нефть» → «неф», а «нефти» → «нефт»
RU_MIN_STEM = {"ть": 4}


def _strip_ru(w: str) -> str:
    for suf in RU_SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= RU_MIN_STEM.get(suf, 3):
            return w[: -len(suf)]
    return w


def _strip_kz(w: str) -> str:
    for _ in range(5):   # казахские суффиксы нанизываются: шаруашылық-ы-нда → шаруаш
        for suf in KZ_SUFFIXES:
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        else:
            break
    return w


def _stem_en(w: str) -> str:
    if len(w) <= 4 or w.isdigit():
        return w
    for suf in EN_SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not (suf == "s" and w.endswith("ss")):
            w = w[: -len(suf)]
            break
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w


@lru_cache(maxsize=100_000)
def stem(word: str) -> str:
    if not CYR_RE.search(word):
        return _stem_en(word)
    if KZ_LETTERS.intersection(word) or word.endswith(KZ_ONLY_ENDINGS):
        return _strip_kz(word)[:STEM_MAX]
    if INDECLINABLE_RE.search(word):
        return word[:STEM_MAX]
    return _strip_ru(word)[:STEM_MAX]


def stems(text) -> list[str]:
    """Основы значимых слов текста (без стоп-слов)."""
    return [stem(w) for w in content_words(text)]


class Speller:
    """Исправление опечаток в запросе по словарю базы (difflib, без внешних библиотек).

    Сначала ищем близкое слово целиком («специалст» → «специалист»), затем близкую основу
    («машиному» → основа «машин» ≈ «машинн» → «машинное»): так опечатка в окончании
    не мешает, даже если именно такой формы слова в базе нет.
    """

    def __init__(self, vocabulary: Iterable[str], known_stems: Iterable[str],
                 cutoff: float = 0.84, stem_cutoff: float = 0.88):
        # stem_cutoff 0.88: «машин»→«машинн» (0.91, пропущенная буква) — да,
        # «перевез»→«перевоз» (0.86, другое слово) — нет
        self.vocab = set(vocabulary)
        self.known_stems = set(known_stems)
        self.cutoff, self.stem_cutoff = cutoff, stem_cutoff
        self.buckets: dict[str, list[str]] = defaultdict(list)
        self.stem_word: dict[str, str] = {}
        for w in sorted(self.vocab):
            if len(w) >= 4:
                self.buckets[w[0]].append(w)
            self.stem_word.setdefault(stem(w), w)
        self.stem_buckets: dict[str, list[str]] = defaultdict(list)
        for s in self.known_stems:
            if len(s) >= 5 and s in self.stem_word:
                self.stem_buckets[s[0]].append(s)

    def correct(self, word: str) -> str:
        # английские слова не трогаем: база русскоязычная, «proper» не должно становиться «property»
        if (not CYR_RE.search(word) or word in self.vocab or word in STOPWORDS or len(word) < 5
                or stem(word) in self.known_stems):
            return word
        cands = [c for c in self.buckets.get(word[0], ()) if abs(len(c) - len(word)) <= 2]
        best = difflib.get_close_matches(word, cands, n=1, cutoff=self.cutoff)
        if best:
            return best[0]
        s = stem(word)
        if len(s) >= 5:
            best = difflib.get_close_matches(s, self.stem_buckets.get(s[0], ()), n=1, cutoff=self.stem_cutoff)
            if best:
                return self.stem_word[best[0]]
        return word
