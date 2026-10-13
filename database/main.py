"""Демо всех сценариев."""
from database import crud
from database.db import SessionLocal


def section(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def show_post(p) -> None:
    tags = ", ".join(t.name for t in p.tags) or "-"
    print(f"  [{p.id}] "{p.title}" | автор: {p.author.username} | "
          f"лайков: {p.likes_count} | теги: {tags}")


def show_comment(c) -> None:
    prefix = f"    [ответ на №{c.parent_id}] " if c.parent_id else "  "
    print(f"{prefix}комментарий {c.id} от {c.author.username}: {c.body[:60]}")


def main() -> None:
    with SessionLocal() as db:
        admin = crud.get_user_by_username(db, "admin")
        alice = crud.get_user_by_username(db, "alice")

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
        post = next((p for p in feed if "CS2" in p.title), feed[0])
        post = crud.get_post_details(db, feed[0].id)
        show_post(post)
        for c in crud.list_comments(db, post.id):
            show_comment(c)

        section("4. Создание поста с тегами одной транзакцией")
        my_post = crud.create_post(db, newbie.id, "Мой первый пост",
                                   "Пишу о финале мейджора...", ["cs2", "majors"])
        show_post(my_post)

        section("5. Редактировать свои посты можно, чужие - нельзя")
        crud.update_post(db, my_post.id, title="Мой первый пост (обновлён)")
        p = crud.get_post(db, my_post.id)
        try:
            crud.update_own_post(db, newbie, post.id, title="взломан")
        except crud.AccessDeniedError as err:
            print(f"Чужой пост изменить нельзя: {err}")

        section("6. Ответ на комментарий, правка и атомарные лайки")
        comment = crud.create_comment(db, my_post.id, alice.id, "Отличный разбор, спасибо!")
        reply = crud.create_comment(db, my_post.id, newbie.id,
                                    "Спасибо! Планирую вторую часть.", parent_id=comment.id)
        crud.update_own_comment(db, newbie, reply.id, "Спасибо! Вторая часть уже пишется.")
        for _ in range(3):
            crud.like_post(db, my_post.id)
        print("Лайков после 3 нажатий:", crud.get_post(db, my_post.id).likes_count)
        crud.unlike_post(db, my_post.id)
        print("Лайков после снятия:",   crud.get_post(db, my_post.id).likes_count)

        section("7. Администрирование: только роль ADMIN")
        troll = crud.get_user_by_username(db, "troll")
        try:
            crud.admin_ban_user(db, newbie, troll.id)   # USER пытается забанить
        except crud.AccessDeniedError as err:
            print(f"USER не может блокировать: {err}")
        crud.admin_ban_user(db, admin, troll.id)        # настоящий ADMIN банит
        try:
            crud.login_user(db, "troll", "qwerty123")
        except ValueError as err:
            print(f"Заблокированный не входит: {err}")
        crud.delete_own_post(db, admin, my_post.id)     # ADMIN удаляет чужой пост
        print(f"Админ удалил пост {my_post.id} (комментарий ушёл каскадом)")

        section("8. Каскадное удаление пользователя")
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