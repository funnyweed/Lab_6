"""Реестр отгрузок: словарь записей + словари-индексы."""
import json
import os

from models import DICTS
from models import remove_reference as _models_remove_reference


class Registry:
    def __init__(self, path="shipments.json"):
        self.path = path
        self.records = {}          # id -> запись (dict)
        self.by_product = {}       # значение -> set[int]
        self.by_destination = {}
        self.by_status = {}
        self.load()

    # --- индексы ---
    def _index_add(self, rec):
        for index, field in ((self.by_product, "product"),
                             (self.by_destination, "destination"),
                             (self.by_status, "status")):
            index.setdefault(rec[field], set()).add(rec["id"])

    def edit(self, shipment_id, **fields):
    # Меню 9. Смена индексированного поля:
    # _index_remove по старым значениям -> обновить поля -> _index_add по новым -> save.
        rec = self.records.get(shipment_id)
        if rec is None or not fields:
            return rec is not None
        if "id" in fields:
            raise ValueError("id менять нельзя")
        self._index_remove(rec) # старые значения
        for k, v in fields.items():
            rec[k] = v
        self._index_add(rec) # новые значения
        self.save()
        return True

    def _index_remove(self, rec):
        for index, field in ((self.by_product, "product"),
                             (self.by_destination, "destination"),
                             (self.by_status, "status")):
            ids = index.get(rec[field])
            if ids is not None:
                ids.discard(rec["id"])
                if not ids:
                    del index[rec[field]]

    def _rebuild_indexes(self):
        self.by_product.clear()
        self.by_destination.clear()
        self.by_status.clear()
        for rec in self.records.values():
            self._index_add(rec)

    def remove_reference(self, name, value):
        # Меню 8. Отказ с текстом причины при наличии ссылок.
        if name not in DICTS:
            raise KeyError(f"нет такого справочника: {name!r}")
        used = []
        if name == "products":
            ids = self.by_product.get(value, set())
            if ids:
                used.append(f"by_product: {len(ids)} записей")
        elif name == "statuses":
            ids = self.by_status.get(value, set())
            if ids:
                used.append(f"by_status: {len(ids)} записей")
        elif name == "transports":
            count = sum(1 for r in self.records.values() if r["transport"] == value)
            if count:
                used.append(f"records: {count} записей (индекса нет)")
        if used:
            return False, "значение используется — " + "; ".join(used)
        ok = _models_remove_reference(name, value) # models: диск, не индексы
        return ok, "" if ok else "значения нет в справочнике"

    # --- персистентность ---
    def load(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self.records = {int(k): v for k, v in raw.items()}
        self._rebuild_indexes()

    def save(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.records, fh, ensure_ascii=False, indent=2)

    # --- операции ---
    def next_id(self):
        return max(self.records, default=0) + 1

    def add(self, rec):
        self.records[rec["id"]] = rec
        self._index_add(rec)
        self.save()

    def delete(self, shipment_id):
        rec = self.records.pop(shipment_id, None)
        if rec is not None:
            self._index_remove(rec)
            self.save()
        return rec is not None

    def get(self, shipment_id):
        return self.records.get(shipment_id)

    def all_ids(self):
        return set(self.records)