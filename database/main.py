"""Демо всех сценариев."""
from database import crud
from database.db import SessionLocal


def section(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def show_post(p) -> None:
    tags = ", ".join(t.name for t in p.tags) or "-"
    print(f"  [{p.id}] "{p.title}" | автор: {p.author.username} | "
          f"лайков: {p.likes_count} | теги: {tags}")


def main() -> None:
    with SessionLocal() as db:

        section("1. Регистрация и аутентификация")
        newbie = crud.register_user(db, "newbie", "newbie@forum.local", "secret123")
        print(f"Зарегистрирован: {newbie.username}, роль: {newbie.role}")
        try:
            crud.register_user(db, "newbie", "other@forum.local", "secret123")
        except ValueError as err:
            print(f"Повторная регистрация отклонена: {err}")
        print(f"Вход успешен: {crud.login_user(db, 'newbie', 'secret123').username}")
        try:
            crud.login_user(db, "newbie", "wrong")
        except ValueError as err:
            print(f"Неверный пароль отклонён: {err}")

        section("2. Лента и фильтр по тегу")
        feed = crud.list_posts(db, limit=5)
        print("Лента (свежие сверху):");  [show_post(p) for p in feed]
        print("Фильтр tag=cs2:");         [show_post(p) for p in crud.list_posts(db, tag_name="cs2")]

        section("3. Карточка поста + комментарии")
        post = crud.get_post_details(db, feed[0].id)
        show_post(post)
        for c in crud.list_comments(db, post.id):
            print(f"  комментарий {c.id} от {c.author.username}: {c.body[:50]}")

        section("4. Создание поста с тегами одной транзакцией")
        my_post = crud.create_post(db, newbie.id, "Мой первый пост",
                                   "Пишу о финале мейджора...", ["cs2", "majors"])
        show_post(my_post)

        section("5. Редактирование своего поста - PATCH")
        crud.update_post(db, my_post.id, title="Мой первый пост (обновлён)")
        p = crud.get_post(db, my_post.id)
        print(f"Заголовок: {p.title}, updated_at: {p.updated_at}")

        section("6. Комментарий и атомарные лайки")
        crud.create_comment(db, my_post.id, crud.get_user_by_username(db, "alice").id,
                            "Отличный разбор, спасибо!")
        for _ in range(3):
            crud.like_post(db, my_post.id)
        print("Лайков после 3 нажатий:", crud.get_post(db, my_post.id).likes_count)
        crud.unlike_post(db, my_post.id)
        print("Лайков после снятия:",   crud.get_post(db, my_post.id).likes_count)

        section("7. Администрирование")
        troll = crud.get_user_by_username(db, "troll")
        crud.ban_user(db, troll.id)
        try:
            crud.login_user(db, "troll", "qwerty123")
        except ValueError as err:
            print(f"Заблокированный не входит: {err}")
        crud.delete_post(db, my_post.id)          # админ удаляет чужой пост
        print(f"Админ удалил пост {my_post.id} (комментарий ушёл каскадом)")

        section("8. Каскадное удаление")
        crud.delete_user(db, troll.id)
        left = [p for p in crud.list_posts(db, limit=100) if p.author_id == troll.id]
        print(f"Пользователь troll удалён; его постов осталось в БД: {len(left)}")

        section("9. Статистика")
        print("Топ постов по лайкам:")
        for pid, title, likes in crud.top_posts_by_likes(db, limit=5):
            print(f"  {likes:>3} ♥  [{pid}] {title}")
        print("Посты по тегам:")
        for name, cnt in crud.tag_stats(db):
            print(f"  {name}: {cnt}")
        print("Рейтинг авторов:")
        for username, posts_n, comm_n, act in crud.author_stats(db):
            print(f"  {username}: постов {posts_n}, комментариев {comm_n}, активность {act}")

        print("\nВсе сценарии выполнены успешно.")


if __name__ == "__main__":
    main()