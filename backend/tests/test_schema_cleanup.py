from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Block, ConditionGroup, EarlyFinishRule, Form, Question, QuestionType
from test_forms import users


SCRIPTS = ScriptDirectory(str(Path(__file__).resolve().parents[1] / 'alembic'))


def migrate(connection, revision, direction):
    with Operations.context(MigrationContext.configure(connection)):
        getattr(SCRIPTS.get_revision(revision).module, direction)()


def schema(connection):
    inspector = inspect(connection)
    return {name: {
        'columns': [(c['name'], str(c['type']), c['nullable'], c['default']) for c in inspector.get_columns(name)],
        'pk': inspector.get_pk_constraint(name),
        'fk': sorted(inspector.get_foreign_keys(name), key=lambda row: row['name']),
        'unique': sorted(inspector.get_unique_constraints(name), key=lambda row: row['name']),
        'checks': sorted(inspector.get_check_constraints(name), key=lambda row: row['name']),
        'indexes': sorted(inspector.get_indexes(name), key=lambda row: row['name']),
    } for name in inspector.get_table_names() if name != 'alembic_version'}


def normalized_schema(connection):
    result = schema(connection)
    # PostgreSQL добавляет восстановленные столбцы в конец; порядок не меняет контракт.
    for table in result.values():
        table['columns'].sort()
    return result


@pytest.mark.parametrize('start', ['0008', '0009'])
def test_migration_paths_and_data(db_session, users, start):
    form = Form(author_id=users[0], title='Сохранить данные', public_code='cleanup-path',
                is_test=False, ai_unchecked=True)
    db_session.add(form)
    db_session.flush()
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        # Проверяем историческую миграцию на её собственной версии схемы.
        migrate(connection, '0011', 'downgrade')
        final_schema = normalized_schema(connection)
        migrate(connection, '0010', 'downgrade')
        previous_schema = normalized_schema(connection)
        previous_codes = set(connection.scalars(text('SELECT code FROM admin_action_types')))
        migrate(connection, '0009', 'downgrade')
        base_schema = normalized_schema(connection)
        base_codes = set(connection.scalars(text('SELECT code FROM admin_action_types')))
        assert len(base_schema) == 25
        if start == '0009':
            migrate(connection, '0009', 'upgrade')
        removed_code, = previous_codes - base_codes
        # Из 0008 сначала применяется 0009; из 0009 — сразу новая миграция.
        revisions = ['0009', '0010'] if start == '0008' else ['0010']
        for revision in revisions:
            if revision == '0010':
                assert normalized_schema(connection) == previous_schema
                # Создаём запись удаляемого вида и обычную: очищается только первая.
                for code in [removed_code, 'block_form']:
                    connection.execute(text('INSERT INTO admin_actions (admin_id, action_type_id, details) '
                        'SELECT :uid, id, :code FROM admin_action_types WHERE code=:code'), {'uid': users[0], 'code': code})
            migrate(connection, revision, 'upgrade')
        assert normalized_schema(connection) == final_schema
        assert len(final_schema) == 25
        assert connection.scalar(text('SELECT count(*) FROM admin_action_types')) == 17
        assert list(connection.scalars(text('SELECT details FROM admin_actions'))) == ['block_form']
        assert connection.execute(text('SELECT title, ai_unchecked FROM forms WHERE id=:id'), {'id': form.id}).one() == ('Сохранить данные', True)
        # Полный откат до 0008 и возвращение к последней версии.
        migrate(connection, '0010', 'downgrade')
        assert normalized_schema(connection) == previous_schema
        migrate(connection, '0009', 'downgrade')
        assert normalized_schema(connection) == base_schema
        migrate(connection, '0009', 'upgrade')
        migrate(connection, '0010', 'upgrade')
        assert normalized_schema(connection) == final_schema
        assert connection.scalar(text('SELECT ai_unchecked FROM forms WHERE id=:id'), {'id': form.id}) is True
    finally:
        savepoint.rollback()


def test_migration_rejects_nested_groups_before_changes(db_session, users):
    form = Form(author_id=users[0], title='Условия', public_code='cleanup-guard', is_test=False)
    db_session.add(form)
    db_session.flush()
    block = Block(form_id=form.id, position=1)
    db_session.add(block)
    db_session.flush()
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        # Проверяем историческую миграцию на её собственной версии схемы.
        migrate(connection, '0011', 'downgrade')
        migrate(connection, '0010', 'downgrade')
        before = normalized_schema(connection)
        # Находим прежнюю ссылку группы на себя по метаданным старой миграции.
        parent_column = next(fk['constrained_columns'][0] for fk in inspect(connection).get_foreign_keys('condition_groups')
                             if fk['referred_table'] == 'condition_groups')
        root = connection.scalar(text('INSERT INTO condition_groups (block_id) VALUES (:block) RETURNING id'), {'block': block.id})
        connection.execute(text(f'INSERT INTO condition_groups ({parent_column}) VALUES (:root)'), {'root': root})
        with pytest.raises(RuntimeError, match='найдены вложенные группы условий'):
            migrate(connection, '0010', 'upgrade')
        assert normalized_schema(connection) == before
        assert connection.scalar(text('SELECT count(*) FROM condition_groups')) == 2
        assert connection.scalar(text('SELECT count(*) FROM admin_action_types')) == 18
    finally:
        savepoint.rollback()


def test_groups_require_exactly_one_owner(db_session, users):
    form = Form(author_id=users[0], title='Условия', public_code='cleanup-check', is_test=False)
    db_session.add(form)
    db_session.flush()
    block = Block(form_id=form.id, position=1)
    db_session.add(block)
    db_session.flush()
    question = Question(block_id=block.id, type_id=db_session.scalar(select(QuestionType.id).where(QuestionType.type == 'text')),
                        text='Вопрос', position=1)
    db_session.add(question)
    db_session.flush()
    rule = EarlyFinishRule(question_id=question.id, position=1)
    db_session.add(rule)
    db_session.flush()
    owners = {'block_id': block.id, 'question_id': question.id, 'early_finish_rule_id': rule.id}
    for mask in range(8):
        values = {key: value for index, (key, value) in enumerate(owners.items()) if mask & (1 << index)}
        if len(values) == 1:
            db_session.add(ConditionGroup(**values))
            db_session.flush()
        else:
            with pytest.raises(IntegrityError) as error:
                with db_session.begin_nested():
                    db_session.add(ConditionGroup(**values))
                    db_session.flush()
            assert error.value.orig.diag.constraint_name == 'ck_condition_groups_owner'
