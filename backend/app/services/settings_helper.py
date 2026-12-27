"""Shared system settings helper service."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.agent import SystemSetting


def get_tax_rate_percent(db: Session) -> Decimal:
    """Read configured checkout tax rate from system_settings, falling back to env config."""
    row = db.query(SystemSetting).filter(SystemSetting.key == "tax_rate_percent").first()
    if row is None:
        return Decimal(str(settings.tax_rate_percent))
    try:
        return Decimal(row.value)
    except Exception:
        return Decimal(str(settings.tax_rate_percent))


def get_setting_int(db: Session, key: str, default: int) -> int:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row is None:
        return default
    try:
        return int(float(row.value))
    except Exception:
        return default
