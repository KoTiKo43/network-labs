# Лабы по Технологиям сетевого программирования

Студенты: Акимов Никита, Балакирев Илья

Проект «Киберспортивный форум» - распределённая система поверх PostgreSQL:
слой доступа к данным (ЛР1), REST API с JWT-аутентификацией (ЛР2) и
gRPC-сервис статистики в отдельном процессе (ЛР3).

## Структура репозитория

| Ветка | Содержимое |
| --- | --- |
| `feature/database` | ЛР1 - слой доступа к данным |
| `feature/api` | ЛР2 - REST API (FastAPI + JWT) |
| `feature/gRPC` | ЛР3 - gRPC-сервис статистики |
| `main` | слитые ЛР1+ЛР2; ЛР3 вольётся после защиты |

```bash
networks-labs/
├── alembic/                  # миграции схемы БД
│   ├── env.py                # URL БД + metadata моделей
│   └── versions/
│       └── 0001_initial_tables.py   # начальная схема (5 таблиц)
├── database/                 # ЛР1: слой доступа к данным
│   ├── db.py                 # engine, SessionLocal, get_db
│   ├── models.py             # ORM: users, posts, comments, tags, post_tags (M:N)
│   ├── crud.py               # CRUD + права (USER/ADMIN) + статистика
│   ├── init_db.py            # быстрый create_all/--reset (мимо миграций)
│   ├── seed.py               # тестовые данные
│   └── main.py               # демо всех сценариев ЛР1
├── api/                      # ЛР2: REST API
│   ├── main.py               # create_app: роутеры + глобальные хендлеры ошибок
│   ├── security.py           # JWT: выпуск/проверка (HS256, 60 минут)
│   ├── deps.py               # DI: get_current_user, require_admin
│   ├── schemas.py            # Pydantic-DTO: валидация входа, фильтр выхода
│   ├── grpc_client.py        # ЛР3: gRPC-клиент Statistics Service
│   └── routers/              # auth, users, posts, comments, tags, stats
├── grpc_service/             # ЛР3: gRPC-сервер - ОТДЕЛЬНЫЙ процесс
│   └── stats_server.py       # слушает :50051
├── protos/                   # ЛР3: контракт
│   └── stats.proto           # service StatisticsService + сообщения
├── stats_pb2.py              # ЛР3: СГЕНЕРИРОВАНО из proto - не редактировать
├── stats_pb2_grpc.py         # ЛР3: стабы клиентов и классы сервера
├── scripts/
│   ├── grpc_smoke_test.py    # прямой вызов gRPC, мимо HTTP
│   └── api_smoke_test.py     # полная цепочка HTTP -> gRPC -> SQL
├── postman/                  # коллекция и окружение Postman
├── alembic.ini
└── requirements.txt
```

**Все команды выполняются из КОРНЯ репозитория.**

---

## ЛР1 - Слой доступа к данным (PostgreSQL + SQLAlchemy + Alembic)

### Быстрый старт

**Шаг 1.** Создать БД в PostgreSQL (один раз):

```sql
CREATE USER forum_user WITH PASSWORD 'forum_pass';
CREATE DATABASE forum_db OWNER forum_user;
```

**Шаг 2.** Окружение:

```bash
python -m venv venv
.\venv\Scripts\Activate.ps1    # Windows PowerShell
source venv/bin/activate       # Linux/bash
pip install -r requirements.txt
```

**Шаг 3.** (необязательно) Если подключение отличается от дефолта:

```powershell
$env:DATABASE_URL = "postgresql+psycopg2://forum_user:forum_pass@localhost:5432/forum_db"
```

```bash
export DATABASE_URL="postgresql+psycopg2://forum_user:forum_pass@localhost:5432/forum_db"
```

**Шаг 4.** Схема БД - канонический способ через Alembic:

```bash
alembic upgrade head
```

**Шаг 5.** Тестовые данные и демо:

```bash
python -m database.seed
python -m database.main
```

### Команды Alembic

| Команда | Что делает |
| --- | --- |
| `alembic upgrade head` | применить все миграции |
| `alembic downgrade base` | откатить всё |
| `alembic downgrade -1` | откатить последнюю миграцию |
| `alembic current` / `alembic history` | текущая версия / история |
| `alembic revision --autogenerate -m "..."` | сгенерировать миграцию по изменившимся моделям (пустой diff = модели и схема совпадают) |
| `alembic stamp head` | пометить схему как актуальную БЕЗ выполнения миграций (если БД уже создана через `init_db.py`) |

После изменения `models.py` рабочий цикл такой: правишь модель ->
`alembic revision --autogenerate -m "описание"` -> смотришь сгенерированный
файл в `alembic/versions/` -> `alembic upgrade head`.

### Альтернатива Alembic (только для быстрой пересборки с нуля)

```bash
python -m database.init_db --reset    # drop_all + create_all
```

Внимание: этот путь не создаёт запись в `alembic_version`. Если схема уже
создана так, а хотите перейти на Alembic - выполните `alembic stamp head`.

### Типовые проблемы ЛР1

- `connection refused` - не запущен PostgreSQL;
- `password authentication failed` - пароль не совпадает с `CREATE USER`;
- `relation "users" already exists` - схема уже есть: `alembic downgrade base` или пересоздайте БД.

---

## ЛР2 - REST API (FastAPI + Pydantic + JWT)

### Что это

HTTP-интерфейс поверх слоя данных ЛР1. Аутентификация - JWT (HS256):
`POST /login` отдаёт токен на 60 минут, дальше клиент прикладывает его
в заголовке `Authorization: Bearer <token>`. Сервер сессий не хранит
(stateless): каждый запрос проверяет подпись токена, срок и актуальность
пользователя в БД.

Разделение слоёв: Pydantic-DTO (`api/schemas.py`) - на границе HTTP
(валидация входа, фильтр выхода: `password_hash` наружу не попадает),
ORM-модели (`database/models.py`) - внутри, crud (`database/crud.py`) -
бизнес-логика и права.

### Быстрый старт

БД и схема - как в ЛР1 (шаги 1–4), затем:

```bash
python -m database.seed                  # тестовые пользователи и посты
$env:JWT_SECRET = "любая-длинная-строка" # Windows; в bash: export JWT_SECRET=...
uvicorn api.main:app --reload            # http://localhost:8000
```

Пользователи из сидов: `admin/admin123` (ADMIN), `alice/qwerty123`,
`bob/qwerty123`, `troll/qwerty123`.

Интерактивная документация: **http://localhost:8000/docs** - все эндпоинты
по тегам, кнопка Authorize (вставить токен из `/login` без слова Bearer),
Try it out для любого запроса.

### Эндпоинты

| Метод | Путь | Доступ | Что делает |
| --- | --- | --- | --- |
| POST | `/register` | - | регистрация (201; дубль - 409) |
| POST | `/login` | - | выдать JWT |
| GET | `/users/me` | токен | кто я |
| GET | `/users` | ADMIN | список пользователей |
| POST / DELETE | `/users/{id}/ban` | ADMIN | бан / разбан |
| GET | `/posts?tag=&limit=&offset=` | - | лента: фильтр по тегу, пагинация |
| POST | `/posts` | токен | создать пост (201) |
| GET | `/posts/{id}` | - | карточка поста |
| PATCH | `/posts/{id}` | автор или ADMIN | правка (частичная) |
| DELETE | `/posts/{id}` | автор или ADMIN | удаление (204) |
| POST | `/posts/{id}/like` / `unlike` | токен | лайк / снять лайк |
| GET / POST | `/posts/{id}/comments` | - / токен | комментарии поста |
| PATCH / DELETE | `/comments/{id}` | автор или ADMIN | правка / удаление комментария |
| GET | `/tags` | - | справочник тегов |
| GET | `/health` | - | живость сервиса |

Коды ответов: 201 создано, 204 удалено, 401 нет/битый/просроченный токен,
403 нет прав или забанен, 404 нет ресурса, 409 конфликт регистрации,
422 провал валидации Pydantic.

### Как работает авторизация

1. `POST /register` → пользователь в БД (пароль - bcrypt-хеш).
2. `POST /login` → `create_access_token()`: payload `{sub, role, exp}`
   подписывается HMAC-SHA256 секретом (`JWT_SECRET`).
3. Клиент шлёт заголовок `Authorization: Bearer <token>`.
4. `get_current_user` (api/deps.py): проверка подписи и срока ->
   поиск пользователя по `sub` в БД -> проверка бана. Цепочка зависимостей:
   `get_db -> get_current_user -> require_admin -> обработчик`.

Разобрать свой токен по частям можно на jwt.io (HEADER / PAYLOAD /
SIGNATURE). Секрет - тот же, что в `JWT_SECRET`.

### Postman

Коллекция и окружение лежат в `postman/`. В окружении две переменные:
`baseUrl` (по умолчанию `http://localhost:8000`) и `token` - запросы Login
сохраняют в неё `access_token` скриптом Post-response, остальные запросы
наследуют Bearer-авторизацию от коллекции.

### (доп) nginx reverse proxy

Конфиг выносится в `nginx.conf`; суть: `location /` → `proxy_pass` на
`upstream` с `server 127.0.0.1:8000`. Запуск с диска C:\nginx:
`cd C:\nginx` → `start nginx`; проверка конфига `.\nginx.exe -t`;
перезагрузка `.\nginx.exe -s reload`. Проверка связки:
`curl http://localhost/health`.

---

## ЛР3 - Сервисное взаимодействие (gRPC + Protocol Buffers)

### Архитектура

```
Postman / cURL / /docs
        │  HTTP/1.1
        ▼
API Service  (uvicorn, :8000)  ── api/routers/stats.py
        │  gRPC поверх HTTP/2, таймаут 5 c   ── api/grpc_client.py
        ▼
Statistics Service  (:50051, ОТДЕЛЬНЫЙ процесс)  ── grpc_service/stats_server.py
        │  SQL (SQLAlchemy, свои сессии)
        ▼
PostgreSQL  ←── тот же инстанс, что у API Service
```

Ключевой момент задания: при запросах `/stats/...` API Service **сам к базе
за статистикой не ходит** - только вызывает отдельный сервис по gRPC.
Контракт описан в `protos/stats.proto` (три unary-метода), из него
сгенерированы `stats_pb2.py` / `stats_pb2_grpc.py`. Каждый вызов логируется
в консоль второго процесса - это видно на демонстрации.

### Быстрый старт (два терминала)

```bash
# терминал 1 - API Service (как в ЛР2)
uvicorn api.main:app --reload

# терминал 2 - Statistics Service
python -m grpc_service.stats_server
```

Проверка (третий терминал или Postman):

```bash
curl "http://localhost:8000/stats/top-posts?limit=3"
curl  http://localhost:8000/stats/tags
curl "http://localhost:8000/stats/authors?limit=5"
```

### Эндпоинты статистики

| Метод | Путь | gRPC-метод | Результат |
| --- | --- | --- | --- |
| GET | `/stats/top-posts?limit=N` | `GetTopPosts` | топ постов по лайкам |
| GET | `/stats/tags` | `GetTagStats` | число постов у каждого тега |
| GET | `/stats/authors?limit=N` | `GetAuthorStats` | рейтинг авторов (посты + комментарии) |

`limit` - целое от 1 до 100 (иначе 422).

Поведение при отказе Statistics Service:

| HTTP | Причина |
| --- | --- |
| 503 | сервис не запущен или упал (grpc-код UNAVAILABLE) |
| 504 | вызов не уложился в `GRPC_TIMEOUT` секунд (DEADLINE_EXCEEDED) |

Остальное API при этом продолжает работать - отказ изолирован.

### Перегенерация кода из proto

После правки `protos/stats.proto` (из корня репозитория):

```bash
python -m grpc_tools.protoc -I protos --python_out=. --grpc_python_out=. protos/stats.proto
```

Сгенерированные `stats_pb2*.py` коммитим сознательно - чтобы проект
запускался без локальной кодогенерации. Руками их не редактировать.

### Проверка

```bash
python scripts/grpc_smoke_test.py   # прямой gRPC, мимо HTTP
python scripts/api_smoke_test.py    # полная цепочка HTTP -> gRPC -> SQL
```

Демо отказоустойчивости: остановить Statistics Service (Ctrl+C во втором
терминале) → `/stats/*` отвечают 503, `/health` и `/posts` - 200;
запустить снова → статистика возвращается.

### Переменные окружения (все лабы)

| Переменная | По умолчанию | Что задаёт |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg2://forum_user:forum_pass@localhost:5432/forum_db` | подключение к БД |
| `SQL_ECHO` | `0` | `1` - печатать каждый SQL-запрос |
| `JWT_SECRET` | `dev-secret-change-me` | секрет подписи JWT (в бою - обязателен) |
| `GRPC_TARGET` | `localhost:50051` | адрес Statistics Service для клиента |
| `GRPC_TIMEOUT` | `5` | таймаут gRPC-вызова, секунды |
| `GRPC_HOST` / `GRPC_PORT` | `0.0.0.0` / `50051` | адрес, который слушает сервер |

### Типовые проблемы ЛР3

- `503 Statistics Service недоступен` - не запущен второй процесс:
  `python -m grpc_service.stats_server`;
- `Порт 50051 занят` при старте сервера - порт занят другим процессом;
- после правки proto ответы не изменились - забыта перегенерация
  (команда выше);
- `ImportError: stats_pb2` - запуск не из корня репозитория.

## ЛР4 - Асинхронные уведомления (RabbitMQ + WebSocket)

### Что добавлено

Значимые события форума (комментарий, ответ в ветке, лайк) публикуются
API Service в RabbitMQ; отдельный Notification Service потребляет их,
сохраняет в историю и доставляет подключённым клиентам по WebSocket
в реальном времени.

```
Postman ──HTTP──► API Service ──publish──► RabbitMQ ──consume──► Notification Service ──WS──► клиенты
   (FastAPI :8000,  exchange       (брокер :5672)     (консюмер + WS-сервер :8001)    (браузер/
    JWT, CRUD)     forum.events)                                                     консоль)
```

Топология брокера: direct-exchange `forum.events` (durable), очередь
`forum.notifications` (durable), routing key = имя события
(`post.commented`, `comment.replied`, `post.liked`). Exchange декларируют
обе стороны (декларации идемпотентны), очередь и биндинги - потребитель.

| Событие | Когда публикуется | Кому уведомление |
|---|---|---|
| `post.commented` | комментарий под чужим постом | автору поста |
| `comment.replied` | ответ на чужой комментарий | автору комментария |
| `post.liked` | лайк чужого поста | автору поста |

Свои действия себе не уведомляются; если автор ответа и автор поста -
один человек, уходит только более специфичное уведомление (без дублей).

### Новые файлы

```
├── messaging/                    # публикация событий (сторона API)
│   └── publisher.py              # pika: один канал на процесс, реконнект,
│                                 # брокер лежит -> предупреждение, запрос живёт
├── notification_service/         # отдельный процесс (ЛР4)
│   ├── main.py                   # FastAPI: WS /ws?token=, /health, / (клиент)
│   ├── consumer.py               # aio-pika: durable-очередь, ack после записи в БД
│   ├── manager.py                # реестр WS-сокетов: user_id -> set[WebSocket]
│   ├── storage.py                # история уведомлений (таблица notifications)
│   └── static/index.html         # браузерный клиент (логин + живые уведомления)
├── scripts/ws_client.py          # консольный WS-клиент (автопереподключение)
└── alembic/versions/0002_notifications.py   # таблица notifications
```

Изменены: `api/routers/posts.py` (публикация после коммита),
`database/models.py` (модель Notification), `requirements.txt`
(+ pika, aio-pika, websockets).

### Установка RabbitMQ (Windows)

Вариант с Docker (рекомендуется, готовит к ЛР5):

```powershell
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

Management UI: http://localhost:15672 (guest/guest) - очередь и сообщения
видны в браузере, удобно показывать на защите.

Вариант нативно: установить Erlang (erlang.org) и RabbitMQ
(rabbitmq.com/install-windows.html), затем в службах Windows запустить
«RabbitMQ».

### Запуск (4 процесса, все - из корня репозитория)

1. RabbitMQ (см. выше) и PostgreSQL запущены, схема актуальна:

   ```bash
   alembic upgrade head          # применит 0002_notifications
   ```

2. Notification Service (раньше API: очередь должна существовать
   до первой публикации):

   ```bash
   python -m notification_service.main      # :8001
   ```

3. API Service:

   ```bash
   uvicorn api.main:app --port 8000
   ```

4. Клиент - на выбор:

   ```bash
   python scripts/ws_client.py --username alice       # консоль
   ```

   или открыть http://localhost:8001/ в браузере (страница сама
   логинится через REST и подключается по WS).

### Демо-сценарий

1. В консольном клиенте (или на странице :8001) сидит alice.
2. Из Swagger/Postman bob комментирует пост alice → у alice мгновенно
   появляется «bob прокомментировал ваш пост …». В консолях видно всю
   цепочку: `[events] опубликовано` → `[consumer] …` → `[ws]`.
3. bob ставит лайк → уведомление о лайке.
4. Остановить Notification Service (Ctrl+C), bob комментирует ещё раз,
   поднять сервис обратно → уведомление доставлено (durable-очередь
   ничего не потеряла).
5. Остановить RabbitMQ, bob комментирует → комментарий сохранён (201),
   в логе API предупреждение, лента работает: уведомления вторичны.

### Отказоустойчивость (проверено прогоном)

- **Брокер недоступен** - REST API работает; событие теряется с
  предупреждением в консоли (осознанное упрощение; в проде - outbox).
- **Notification Service упал** - события копятся в durable-очереди,
  после подъёма обрабатываются (плюс клиент сам переподключается).
- **Клиент оффлайн** - уведомления копятся в таблице `notifications`,
  при подключении приходят непрочитанные.

### Переменные окружения

- `RABBITMQ_URL` - `amqp://guest:guest@127.0.0.1:5672/%2F` (по умолчанию);
- `NOTIFICATION_PORT` - порт WS-сервера (по умолчанию 8001);
- `JWT_SECRET` - общий с API Service (по умолчанию dev-значение).
