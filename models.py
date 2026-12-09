"""Поля записи отгрузки и справочники, загружаемые из dicts.json.

Справочники — обычные словари-множества в памяти (DICTS), но живут в данных,
а не в коде: пополнение через add_reference() пишет на диск и сразу меняет
проверку в make_shipment, перезапуск не нужен.
"""
import json
import os

FIELDS = ("id", "date", "product", "volume", "destination", "transport", "status")

DICT_PATH = "dicts.json"

_DEFAULTS = {
    "products": ["АИ-92", "АИ-95", "АИ-100", "ДТ", "мазут М-100",
                 "бензин-растворитель", "СУГ"],
    "statuses": ["план", "погрузка", "в пути", "доставлено", "отменено"],
    "transports": ["жд", "авто", "труба", "вода"],
}


def _load_dicts():
    if not os.path.exists(DICT_PATH):
        return {k: set(v) for k, v in _DEFAULTS.items()}
    with open(DICT_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)
    # на случай, если в файле появились новые справочники — берём все ключи
    return {k: set(v) for k, v in raw.items()}


DICTS = _load_dicts()          # {"products": set(...), ...} — пополняемые словари
PRODUCTS = DICTS["products"]   # ссылки, НЕ копии (см. листинг 1)
STATUSES = DICTS["statuses"]
TRANSPORT = DICTS["transports"]

DATE_FMT = "%Y-%m-%d"


def _save_dicts():
    with open(DICT_PATH, "w", encoding="utf-8") as fh:
        json.dump({k: sorted(v) for k, v in DICTS.items()},
                  fh, ensure_ascii=False, indent=2)


def add_reference(name, value):
    """Пополнение справочника: значение в множество + сохранение на диск.

    Возвращает True, если значение действительно новое.
    """
    if name not in DICTS:
        raise KeyError(f"нет такого справочника: {name!r}")
    value = value.strip()
    if value in DICTS[name]:
        return False
    DICTS[name].add(value)
    _save_dicts()
    return True


def remove_reference(name, value):
    """Удаление значения из справочника (задание 5.2 № 1).

    Возвращает True, если значение было удалено.
    Проверка ссылок выполняется на уровне меню (там есть Registry),
    т.к. models не должен знать про индексы — это разные слои.
    """
    if name not in DICTS:
        raise KeyError(f"нет такого справочника: {name!r}")
    if value not in DICTS[name]:
        return False
    DICTS[name].discard(value)
    _save_dicts()
    return True


def make_shipment(shipment_id, date, product, volume, destination, transport, status):
    """Создаёт запись-дист и проверяет значения по пополняемым справочникам."""
    if product not in PRODUCTS:
        raise ValueError(f"нефтепродукт не из справочника: {product!r}")
    if status not in STATUSES:
        raise ValueError(f"статус не из справочника: {status!r}")
    if transport not in TRANSPORT:
        raise ValueError(f"транспорт не из справочника: {transport!r}")
    if not (0 < volume <= 100_000):
        raise ValueError(f"объём вне диапазона (0; 100000): {volume}")
    return {
        "id": int(shipment_id),
        "date": date,                    # ISO-строка YYYY-MM-DD
        "product": product,
        "volume": float(volume),
        "destination": destination.strip(),
        "transport": transport,
        "status": status,
    }

def _save_dicts():
    with open(DICT_PATH, "w", encoding="utf-8") as fh:
        json.dump({k: sorted(v) for k, v in DICTS.items()},
            fh, ensure_ascii=False, indent=2)

def add_reference(name, value):
    if name not in DICTS:
        raise KeyError(f"нет такого справочника: {name!r}")
    if value in DICTS[name]:
        return False
    DICTS[name].add(value)
    _save_dicts()
    return True

def remove_reference(name, value):
# Слой справочника: убирает значение из DICTS и пишет dicts.json.
# Ссылки записей НЕ трогает — это слой индексов (Registry.remove_reference).
    if name not in DICTS:
        raise KeyError(f"нет такого справочника: {name!r}")
    if value not in DICTS[name]:
        return False
    DICTS[name].discard(value)
    _save_dicts()
    return True