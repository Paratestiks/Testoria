from datetime import datetime, timezone


def utc_now_naive() -> datetime:
    """Возвращает UTC-время без tzinfo для колонок DateTime"""
    return datetime.now(timezone.utc).replace(tzinfo=None)