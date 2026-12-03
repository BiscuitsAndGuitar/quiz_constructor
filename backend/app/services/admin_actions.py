from sqlalchemy import select
from app.models import AdminAction, AdminActionType


def record_action(db, admin_id, code, target_user_id=None, details="", target_form_id=None):
    action_type_id = db.scalars(select(AdminActionType.id).where(AdminActionType.code == code)).one()
    db.add(AdminAction(admin_id=admin_id, action_type_id=action_type_id,
                       target_user_id=target_user_id, target_form_id=target_form_id, details=details))
