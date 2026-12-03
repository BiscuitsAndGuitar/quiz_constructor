import argparse
from getpass import getpass
from pydantic import ValidationError
from app.database import SessionLocal
from app.schemas.admin_users import AdminUserCreate
from app.services.admin_users import create_user, AdminUserError
from app.models.role import ADMIN


def create_admin(db, email, name, password):
    data = AdminUserCreate(email=email, name=name, password=password, role=ADMIN)
    return create_user(db, data)


def main():
    parser = argparse.ArgumentParser(description='Служебные команды конструктора')
    parser.add_argument('command', choices=['create_admin'])
    parser.parse_args()
    try:
        email = input('Email: ')
        name = input('Имя: ')
        password = getpass('Пароль: ')
        if password != getpass('Повторите пароль: '):
            print('Пароли не совпадают')
            return 1
        with SessionLocal() as db:
            user = create_admin(db, email, name, password)
        print(f"Администратор создан, id: {user['id']}")
        return 0
    except ValidationError as error:
        # Не печатаем сам ValidationError: он содержит введённый пароль.
        first = error.errors()[0]
        message = first['msg'] if first['type'] == 'auth' else {
            'email': 'Укажите корректный email',
            'name': 'Имя должно содержать от 1 до 100 символов',
            'password': 'Укажите пароль',
        }.get(first['loc'][-1], 'Проверьте введённые данные')
        print('Неверные данные: ' + message)
        return 1
    except AdminUserError as error:
        print(error.detail)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Создание отменено')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
