"""Сортировка множества id по полю записи и направлению."""

KEYS = {"id", "date", "product", "volume", "destination", "transport", "status"}

def sort_ids(reg, ids, key="date", reverse=False):
    if key not in KEYS:
        raise ValueError(f"неизвестный ключ сортировки: {key!r}")
    return sorted(ids, key=lambda sid: reg.records[sid][key], reverse=reverse)

def sort_by_keys(reg, ids, *keys, reverse=False):
    """Сортировка по нескольким полям: ключ — кортеж значений."""
    for k in keys:
        if k not in KEYS:
            raise ValueError(f"неизвестный ключ сортировки: {k!r}")
    return sorted(ids, key=lambda sid: tuple(reg.records[sid][k] for k in keys), reverse=reverse)