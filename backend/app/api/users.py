from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import User
from app.schemas.auth import UserOut, UserPage, UserUpdate
from app.services.serializers import serialize_user

router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get("", response_model=UserPage)
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserPage:
    conditions = []
    keyword = (keyword or "").strip()
    if keyword:
        pattern = f"%{keyword}%"
        conditions.append(
            or_(
                User.username.ilike(pattern),
                User.display_name.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(User.id)).where(*conditions)) or 0)
    users = db.scalars(
        select(User)
        .where(*conditions)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return UserPage(
        items=[serialize_user(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> UserOut:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")

    if target.id == current_user.id and (
        payload.is_active is False
        or (payload.role is not None and payload.role != "admin")
    ):
        raise HTTPException(
            status_code=400,
            detail="不能禁用或降级当前登录的管理员账号",
        )

    if "display_name" in payload.model_fields_set and payload.display_name is not None:
        target.display_name = payload.display_name
    if "role" in payload.model_fields_set and payload.role is not None:
        target.role = payload.role
    if "is_active" in payload.model_fields_set and payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    db.refresh(target)
    return serialize_user(target)

