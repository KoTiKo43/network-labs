"""Заполнение БД тестовыми данными. Запуск: python seed.py"""
from database import crud
from database.db import SessionLocal


def seed() -> None:
    with SessionLocal() as db:
        # 1 ADMIN и 3 USER
        admin = crud.create_user(db, "admin", "admin@forum.local", "admin123", role="ADMIN")
        alice = crud.create_user(db, "alice", "alice@forum.local", "qwerty123")
        bob   = crud.create_user(db, "bob",   "bob@forum.local",   "qwerty123")
        troll = crud.create_user(db, "troll", "troll@forum.local", "qwerty123")
        print("Пользователи:", [u.username for u in (admin, alice, bob, troll)])

        # Справочник тегов (дисциплины/темы)
        for name in ("cs2", "dota-2", "valorant", "majors", "transfers"):
            crud.create_tag(db, name)

        # Посты со связью M:N с тегами
        p1 = crud.create_post(db, alice.id, "Финал мейджора по CS2: разбор Inferno",
                              "Разбираем решающую карту гранд-финала: раунды, экономика, ошибки...",
                              ["cs2", "majors"])
        p2 = crud.create_post(db, bob.id, "Как не тильтовать в Dota 2",
                              "Пять рабочих способов сохранять спокойствие после поражений...",
                              ["dota-2"])
        p3 = crud.create_post(db, alice.id, "Трансферы: главные ходы межсезонья",
                              "Собрали слухи и подтверждённые переходы топ-составов...",
                              ["cs2", "transfers"])
        crud.create_post(db, troll.id, "Продам скины дёшево",
                         "Пишите в личку, всё дешевле маркета!", None)

        # Комментарии и лайки
        c1 = crud.create_comment(db, p1.id, bob.id, "Классный разбор пятого раунда!")
        crud.create_comment(db, p1.id, alice.id, "Спасибо! Продолжение следует.",
                           parent_id = c1.id)
        crud.create_comment(db, p1.id, admin.id, "Прикрепил тег majors.")
        crud.create_comment(db, p2.id, alice.id, "Пункт про перерывы реально работает.")
        for _ in range(5):
            crud.like_post(db, p1.id)
        for _ in range(2):
            crud.like_post(db, p2.id)

        print("Тестовые данные добавлены:")
        for p in crud.list_posts(db, limit=10):
            print(f"  [{p.id}] {p.title} - лайков: {p.likes_count}")


if __name__ == "__main__":
    seed()
