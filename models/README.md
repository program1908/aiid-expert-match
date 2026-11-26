# models/

Здесь лежит модель эмбеддингов, она не хранится в git (около 531 МБ).

- Модель: [`minishlab/potion-multilingual-128M`](https://huggingface.co/minishlab/potion-multilingual-128M)
  (model2vec, статические эмбеддинги, без torch), лицензия MIT.
- Нужны три файла: `model.safetensors`, `tokenizer.json`, `config.json` → папка `models/potion-multilingual-128M/`.
- Скачать один раз (нужен интернет): `.venv\Scripts\python -m src.download_model` — с докачкой при обрыве
  и проверкой SHA-256. `run.bat` делает это сам.
- `expert_emb.npy` / `expert_emb.json` — кеш эмбеддингов экспертов, пересоздаётся автоматически.

Если модели нет, поиск работает без эмбеддингов (упрощённый режим, качество ниже).
