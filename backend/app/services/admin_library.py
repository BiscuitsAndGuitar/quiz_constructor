from sqlalchemy import select, func, or_
from app.models import LibraryBlock, Block, User, Question, QuestionType, Tag, LibraryBlockTag
from app.services.library import tags_by_block, sample_block, delete_library_block
from app.services.admin_actions import record_action
from app.services.admin_users import AdminUserError, lock_admin_changes


def list_library(db, *, query=None, is_test=None, is_public=None, owner_id=None, limit=50, offset=0, id=None):
    count = (select(func.count(Question.id)).join(QuestionType)
             .where(Question.block_id == Block.id, QuestionType.type != 'info').correlate(Block).scalar_subquery())
    statement = (select(LibraryBlock, Block.title, User, count).join(Block, Block.library_block_id == LibraryBlock.id)
                 .join(User, User.id == LibraryBlock.owner_id))
    for column, value in [(LibraryBlock.id, id), (LibraryBlock.is_test, is_test),
                          (LibraryBlock.is_public, is_public), (LibraryBlock.owner_id, owner_id)]:
        if value is not None:
            statement = statement.where(column == value)
    if query:
        tagged = select(LibraryBlockTag.library_block_id).join(Tag).where(Tag.name.icontains(query, autoescape=True))
        statement = statement.where(or_(Block.title.icontains(query, autoescape=True),
            LibraryBlock.description.icontains(query, autoescape=True), LibraryBlock.id.in_(tagged)))
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = db.execute(statement.order_by(LibraryBlock.created_at.desc(), LibraryBlock.id.desc()).limit(limit).offset(offset)).all()
    tags = tags_by_block(db, [row[0].id for row in rows])
    return {'total': total, 'items': [
        {'id': item.id, 'title': title, 'description': item.description, 'is_test': item.is_test,
         'is_public': item.is_public, 'tags': tags[item.id], 'questions_count': count,
         'owner': {'id': owner.id, 'name': owner.name, 'is_deleted': owner.is_deleted}, 'created_at': item.created_at}
        for item, title, owner, count in rows]}


def change_library(db, admin_id, id, action):
    try:
        lock_admin_changes(db, admin_id)
        item = db.scalar(select(LibraryBlock).where(LibraryBlock.id == id).with_for_update()
                         .execution_options(populate_existing=True)) if 1 <= id <= 2147483647 else None
        if item is None:
            raise AdminUserError(404, 'Блок библиотеки не найден')
        title = sample_block(db, item).title
        email = db.get(User, item.owner_id).email
        changed = action == 'delete_library_block' or item.is_public
        if changed:
            record_action(db, admin_id, action, details=f'Блок «{title}», владелец: {email}')
        if action == 'make_library_block_private':
            item.is_public = False
            db.flush()
            result = list_library(db, id=item.id)['items'][0]
        elif action == 'delete_library_block':
            delete_library_block(db, item, commit=False)
            result = None
        else:
            raise ValueError('Неизвестное действие с библиотекой')
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
