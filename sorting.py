"""Сортировка множества id по полю записи и направлению."""

KEYS = {"id", "date", "product", "volume", "destination", "transport", "status"}


def sort_ids(reg, ids, key="date", reverse=False):
    if key not in KEYS:
        raise ValueError(f"неизвестный ключ сортировки: {key!r}")
    return sorted(ids, key=lambda sid: reg.records[sid][key], reverse=reverse)


def sort_by_keys(reg, ids, *keys, reverse=False):
    for k in keys:
        if k not in KEYS:
            raise ValueError(f"неизвестный ключ сортировки: {k!r}")
    keys = list(keys)
    if "id" not in keys:
        keys.append("id")
    return sorted(ids, key=lambda sid: tuple(reg.records[sid][k] for k in keys), reverse=reverse)

def binary_search(reg, sorted_ids, key, target):
    lo, hi = 0, len(sorted_ids) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        mid_val = reg.records[sorted_ids[mid]][key]
        if mid_val == target:
            return sorted_ids[mid]
        if mid_val < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return None