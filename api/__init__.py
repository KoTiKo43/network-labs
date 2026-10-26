"""REST API слоя форума (ЛР2).

Пакет api/ не трогает базу напрямую: всё через database.crud.
Запуск из корня репозитория:
    uvicorn api.main:app --reload
"""