# ToDo и Short URL на FastAPI

Два независимых приложения. При старте каждое создаёт свою таблицу SQLite, если её ещё нет.

| Сервис | Код | База данных внутри контейнера | Swagger UI |
| --- | --- | --- | --- |
| ToDo | `todo_app/` | `/app/data/todo.sqlite3` | [localhost:8000/docs](http://localhost:8000/docs) |
| Short URL | `shorturl_app/` | `/app/data/links.sqlite3` | [localhost:8001/docs](http://localhost:8001/docs) |

## Запуск через Docker

Создайте именованные тома и запустите опубликованные образы. Если нужно освободить порты, остановите контейнеры командами `docker stop todo-service shorturl-service`. Чтобы запустить их снова, выполните `docker start todo-service shorturl-service`.

```bash
docker volume create todo_data
docker volume create shorturl_data

docker run -d --name todo-service -p 8000:80 \
  -v todo_data:/app/data mazaytsevs/todo-service:latest
docker run -d --name shorturl-service -p 8001:80 \
  -v shorturl_data:/app/data mazaytsevs/shorturl-service:latest
```

Тома сохраняются при перезапуске и удалении контейнеров. При создании нового контейнера укажите то же имя тома, чтобы подключить существующую базу.

Чтобы собрать образы из исходников, выполните в корне репозитория:

```bash
docker build -t mazaytsevs/todo-service:latest todo_app/
docker build -t mazaytsevs/shorturl-service:latest shorturl_app/
```

## Локальный запуск без Docker

Нужен Python 3.12. Выполните команды в двух терминалах из корня репозитория.

**ToDo**

```bash
cd todo_app
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --port 8000
```

**Short URL**

```bash
cd shorturl_app
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --port 8001
```

При таком запуске каждое приложение хранит базу в своём подкаталоге `data/`.

## API

| ToDo | Ответ |
| --- | --- |
| `POST /items` | `201`, созданная задача |
| `GET /items` | `200`, список задач |
| `GET /items/{item_id}` | `200`, задача |
| `PUT /items/{item_id}` | `200`, задача после полной замены |
| `DELETE /items/{item_id}` | `204`, пустое тело |

Для POST и PUT обязательное поле — `title`. Поля `description` и `completed` по умолчанию равны `null` и `false`. Несуществующая задача даёт `404`.

| Short URL | Ответ |
| --- | --- |
| `POST /shorten` | `201`, объект с `short_id`, `short_url` и `full_url` |
| `GET /{short_id}` | `307`, перенаправление на исходный URL |
| `GET /stats/{short_id}` | `200`, JSON с `short_id` и `full_url` |

`POST /shorten` принимает абсолютный URL со схемой HTTP или HTTPS. Неизвестный идентификатор даёт `404`.

## Примеры запросов

```bash
curl -fsS http://localhost:8000/items \
  -H 'Content-Type: application/json' -d '{"title":"Проверить API"}'
curl -fsS http://localhost:8000/items

curl -fsS http://localhost:8001/shorten \
  -H 'Content-Type: application/json' -d '{"url":"https://example.org/guide"}'
```

Подставьте значение `short_id` из ответа вместо `SHORT_ID`:

```bash
curl -sS -i http://localhost:8001/SHORT_ID
curl -fsS http://localhost:8001/stats/SHORT_ID
```
