# MishkaAI (Full Stack)

- Frontend: React + Vite + TS + Tailwind (порт 8080)
- Backend: FastAPI (порт 8000)

## Запуск через Docker Compose
```bash
docker compose up --build
```
Откройте: http://localhost:8080

## Локальная разработка
- Бэкенд:
  ```bash
  cd backend
  pip install -r requirements.txt
  uvicorn app.main:app --reload
  ```
- Фронтенд:
  ```bash
  cd frontend
  npm i
  cp .env.example .env   # можно оставить пустым — запросы пойдут на относительный /api через nginx в docker-compose
  npm run dev
  ```