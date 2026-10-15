# Лабы по Технологиям сетевого программирования

Студенты: Акимов Никита, Балакирев Илья

## ЛР1 - Слой доступа к данным (PosgreSQL + SQLAlchemy + Alembic)

### Структура проекта

```bash
networks-labs/
├── alembic/ # миграции схемы БД
│ ├── env.py # настройка: URL из database.db, metadata моделей
│ └── versions/
│ └── 0001_initial_tables.py # начальная схема (5 таблиц)
├── alembic.ini
├── requirements.txt
└── database/ # пакет слоя данных (запуск из корня!)
├── init.py # реэкспорт Base, engine, SessionLocal, get_db
├── db.py # engine, сессии, DATABASE_URL
├── models.py # ORM-модели: users, posts, comments, tags, post_tags (M:N)
├── crud.py # CRUD + проверка прав (USER/ADMIN) + статистика
├── init_db.py # быстрый create_all/--reset (не через миграции)
├── seed.py # тестовые данные
└── main.py # демо всех сценариев
```

### Быстрый старт

**Шаг 1.** Создать БД в PostgreSQL (один раз):

```sql
CREATE USER forum_user WITH PASSWORD 'forum_pass';
CREATE DATABASE forum_db OWNER forum_user;
```

**Шаг 2.** Окружение:

```bash
python -m venv venv
.\venv\Scripts\Activate.ps1 # Windows PowerShell
source venv/bin/activate # Linux/bash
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

**Все команды выполняются из КОРНЯ репозитория**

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
python -m database.init_db --reset # drop_all + create_all
```

Внимание: этот путь не создаёт запись в `alembic_version`. Если схема уже
создана так, а хотите перейти на Alembic - выполните `alembic stamp head`.

### Переменные окружения

- `DATABASE_URL` - строка подключения (по умолчанию `postgresql+psycopg2://forum_user:forum_pass@localhost:5432/forum_db`);
- `SQL_ECHO=1` - печатать каждый SQL-запрос в консоль (наглядно на защите).

### Типовые проблемы

- `connection refused` - не запущен PostgreSQL;
- `password authentication failed` - пароль не совпадает с `CREATE USER`;
- `relation "users" already exists` - схема уже есть: `alembic downgrade base` или пересоздайте БД.
