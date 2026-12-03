"""Who may see and generate which recap (SPEC §2).

Every WebSocket command and the action go through these checks. The
frontend hiding a button is never the protection.
"""

from __future__ import annotations

from homeassistant.auth.models import User

from .const import SCOPE_HOME
from .models import RecapKey, Settings


class PermissionDeniedError(Exception):
    """The user may not do this. `reason` is a translation key."""

    def __init__(self, reason: str) -> None:
        """Store the reason."""
        super().__init__(reason)
        self.reason = reason


def eligible_user(user: User) -> bool:
    """Return True if this user can have a My Wrapped at all."""
    return user.is_active and not user.system_generated


def can_view_home(user: User, settings: Settings) -> bool:
    """Return True if `user` may view Home Wrapped."""
    return user.is_admin or settings.home_visible_to_everyone


def check_view(user: User, settings: Settings, key: RecapKey) -> None:
    """Raise PermissionDeniedError unless `user` may read the recap at `key`."""
    if key.scope == SCOPE_HOME:
        if not can_view_home(user, settings):
            raise PermissionDeniedError("home_admin_only")
        return
    if key.user_id in settings.excluded_users:
        raise PermissionDeniedError("user_excluded")
    if key.user_id == user.id:
        return
    if user.is_admin and settings.admins_can_view_user_wrapped:
        return
    raise PermissionDeniedError("other_user")


def check_generate(user: User | None, settings: Settings, key: RecapKey) -> None:
    """Raise PermissionDeniedError unless `user` may generate the recap at `key`.

    `user` is None for calls with no user behind them (automations), which
    may generate anything that is not excluded.
    """
    if key.scope != SCOPE_HOME and key.user_id in settings.excluded_users:
        raise PermissionDeniedError("user_excluded")
    if user is None:
        return
    if key.scope == SCOPE_HOME:
        if not user.is_admin:
            raise PermissionDeniedError("home_admin_only")
        return
    if key.user_id != user.id and not user.is_admin:
        raise PermissionDeniedError("other_user")
