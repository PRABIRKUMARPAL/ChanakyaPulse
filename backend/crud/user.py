
from typing import Optional
from sqlalchemy.orm import Session

from backend.models.sql.user import User
from backend.schemas.user import UserCreate
from backend.core.auth import get_password_hash, verify_password


class UserCRUD:

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        return db.query(User).filter(User.email == email).first()

    def create(self, db: Session, user_in: UserCreate) -> User:
        hashed_password = get_password_hash(user_in.password)

        db_user = User(
            email=user_in.email,
            hashed_password=hashed_password,
            full_name=user_in.full_name
        )

        try:
            db.add(db_user)
            db.commit()
            db.refresh(db_user)
            return db_user
        except Exception:
            db.rollback()
            raise

    def authenticate(
        self,
        db: Session,
        email: str,
        password: str
    ) -> Optional[User]:

        user = self.get_by_email(db, email=email)

        if not user:
            return None

        if not verify_password(password, user.hashed_password):
            return None

        if not user.is_active:
            return None

        return user


user_crud = UserCRUD()
