# AI Security Trainer — MVP

Игровой тренажер для обучения уязвимостям ИИ. В MVP реализован основной режим **Attack: CV Noise**,
каркас API и таблица лидеров. Плюс заглушки для LLM Sandbox и RAG Defense.

## Быстрый старт (локально)
### 1) Backend (FastAPI)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Бэкенд поднимется на http://127.0.0.1:8000

### 2) Frontend (Streamlit)
```bash
cd ../frontend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Фронтенд поднимется в браузере. Если бэкенд на другом адресе, задайте переменную окружения:
`BACKEND_URL=http://127.0.0.1:8000`

## Структура
```
backend/        # FastAPI, игра и лидерборд
frontend/       # Streamlit UI
eval/           # формулы очков
data/           # примеры изображений
scripts/        # утилиты запуска
```

## Идея CV Noise (MVP)
- Игрок применяет шум к изображению, пытаясь изменить вывод простого классификатора
  при сохранении высокого качества (PSNR ≥ порога).
- Классификатор в MVP — "toy" (яркость/контраст), чтобы всё работало без тяжёлых моделей.
- В PLUS-версии подключаем torchvision + SSIM.

## Лицензия
MIT
