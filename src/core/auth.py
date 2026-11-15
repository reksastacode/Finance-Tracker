"""
Authentication and Role-Based Access Control (RBAC) Module.
Manages user sessions, authentication verification, and permission guards.
"""
from typing import Optional, Tuple
from PySide6.QtCore import QObject, Signal

from src.core.constants import UserRole
from src.database.models import UserModel
from src.database.db_manager import get_db
from src.core.logger import get_logger

logger = get_logger("auth")


class SessionManager(QObject):
    """
    Singleton session manager holding the active logged-in user profile
    and enforcing Role-Based Access Control (RBAC) policies across UI layers.
    """
    _instance: Optional["SessionManager"] = None
    auth_changed = Signal(object)  # Emits current UserModel or None

    def __init__(self):
        super().__init__()
        self._current_user: Optional[UserModel] = None

    @classmethod
    def instance(cls) -> "SessionManager":
        if cls._instance is None:
            cls._instance = SessionManager()
        return cls._instance

    @property
    def current_user(self) -> Optional[UserModel]:
        return self._current_user

    @property
    def is_authenticated(self) -> bool:
        return self._current_user is not None

    @property
    def role(self) -> str:
        if not self._current_user:
            return "guest"
        return getattr(self._current_user, "role", UserRole.USER)

    @property
    def is_admin(self) -> bool:
        return self.is_authenticated and self.role == UserRole.ADMIN

    # --- RBAC Permission Gates ---

    def can_manage_categories(self) -> bool:
        """Only Admin can create, edit, or delete category definitions."""
        return self.is_admin

    def can_delete_transactions(self) -> bool:
        """Only Admin can permanently delete financial transaction records."""
        return self.is_admin

    def can_reset_database(self) -> bool:
        """Only Admin can perform destructive database purge or demo reset."""
        return self.is_admin

    def can_export_backup(self) -> bool:
        """Both Admin and standard User can export backups."""
        return self.is_authenticated

    def login(self, username: str, password: str) -> Tuple[bool, str, Optional[UserModel]]:
        """
        Attempts to authenticate candidate credentials.
        Returns (success: bool, message: str, user: Optional[UserModel]).
        """
        u = (username or "").strip()
        p = (password or "").strip()
        if not u or not p:
            return False, "Username dan password tidak boleh kosong.", None

        db = get_db()
        user = db.authenticate_user(u, p)
        if not user:
            logger.warning(f"Failed login attempt for username '{u}'")
            return False, "Username atau password salah.", None

        self._current_user = user
        logger.info(f"User '{user.username}' ({user.role}) successfully authenticated.")
        self.auth_changed.emit(self._current_user)
        return True, "Login berhasil.", user

    def logout(self):
        """Terminates active session."""
        if self._current_user:
            logger.info(f"User '{self._current_user.username}' logged out.")
        self._current_user = None
        self.auth_changed.emit(None)


auth_manager = SessionManager.instance()
