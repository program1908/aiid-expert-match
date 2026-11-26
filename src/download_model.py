"""Однократная загрузка модели эмбеддингов в models/ (интернет нужен только для этого шага).

Запуск:  .venv\\Scripts\\python.exe -m src.download_model

Качаются только файлы, нужные model2vec: model.safetensors, tokenizer.json, config.json (~531 МБ).
Свой загрузчик вместо snapshot_download: при обрыве он докачивает файл с места остановки
(HTTP Range, файл *.part), повторяет попытки и проверяет размер и SHA-256 по метаданным репозитория.
"""
from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

import requests

from src.config import MODEL_DIR, MODEL_FILES, MODEL_ID

URL = "https://huggingface.co/{repo}/resolve/main/{name}"
CHUNK = 1 << 20


def model_ready() -> bool:
    return all((MODEL_DIR / f).exists() for f in MODEL_FILES)


def remote_meta() -> dict[str, tuple[int | None, str | None]]:
    """Размер и sha256 файлов модели (sha256 есть только у больших LFS-файлов)."""
    from huggingface_hub import HfApi

    info = HfApi().model_info(MODEL_ID, files_metadata=True)
    return {s.rfilename: (s.size, s.lfs.sha256 if s.lfs else None) for s in info.siblings}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK * 8), b""):
            h.update(block)
    return h.hexdigest()


def fetch(name: str, size: int | None, digest: str | None, attempts: int = 30) -> bool:
    dest = MODEL_DIR / name
    part = dest.with_name(name + ".part")
    url = URL.format(repo=MODEL_ID, name=name)
    for attempt in range(1, attempts + 1):
        have = part.stat().st_size if part.exists() else 0
        if size is None or have < size:
            try:
                headers = {"Range": f"bytes={have}-"} if have else {}
                with requests.get(url, headers=headers, stream=True, timeout=(20, 60)) as r:
                    if r.status_code == 416:          # уже всё скачано
                        pass
                    else:
                        r.raise_for_status()
                        if have and r.status_code != 206:     # сервер не поддержал Range — заново
                            have = 0
                        t0, got, mark = time.time(), 0, 0
                        with part.open("ab" if have else "wb") as f:
                            for chunk in r.iter_content(CHUNK):
                                f.write(chunk)
                                got += len(chunk)
                                if size and got - mark >= 32 * CHUNK:
                                    mark = got
                                    speed = got / max(time.time() - t0, 1e-6) / 2**20
                                    print(f"  {name}: {(have + got) / 2**20:6.1f} / {size / 2**20:.1f} МБ, "
                                          f"{speed:.1f} МБ/с", flush=True)
            except requests.RequestException as exc:
                wait = min(30, 3 * attempt)
                print(f"  обрыв ({type(exc).__name__}), попытка {attempt}/{attempts}, повтор через {wait} с",
                      flush=True)
                time.sleep(wait)
                continue
        have = part.stat().st_size if part.exists() else 0
        if size is not None and have < size:
            continue
        if size is not None and have > size or (digest and sha256(part) != digest):
            print(f"  {name}: контрольная сумма не сошлась — качаю заново", flush=True)
            part.unlink()
            continue
        part.replace(dest)
        return True
    return False


def download() -> bool:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    meta = remote_meta()
    ok = True
    for name in MODEL_FILES:
        size, digest = meta.get(name, (None, None))
        dest = MODEL_DIR / name
        if dest.exists() and (size is None or dest.stat().st_size == size):
            print(f"  {name}: уже есть")
            continue
        print(f"  {name}: {size / 2**20:.1f} МБ" if size else f"  {name}")
        ok &= fetch(name, size, digest)
    return ok and model_ready()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if model_ready():
        print(f"модель уже есть: {MODEL_DIR}")
        sys.exit(0)
    print(f"скачиваю {MODEL_ID} → {MODEL_DIR}")
    try:
        ok = download()
    except Exception as exc:
        print(f"ошибка: {exc}")
        ok = False
    print("готово" if ok else "не удалось скачать модель — поиск будет работать без эмбеддингов")
    sys.exit(0 if ok else 1)
