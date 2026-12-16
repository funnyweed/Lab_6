"""Pytest-версия проверок диспетчерской."""

import json
import os

import pytest

from models import (make_shipment, add_reference, remove_reference,
                    DICTS, PRODUCTS, STATUSES, TRANSPORT,
                    _save_dicts, _DEFAULTS)
from storage import Registry
from search import (multi, by_product, by_status, by_destination,
                    by_destination_exact)
from sorting import sort_by_keys, binary_search
from report import summary, export_summary


DEMO = [
    ("2026-10-05", "АИ-92",       2400, "НПЗ Омск",         "жд",   "доставлено"),
    ("2026-11-02", "ДТ",          5100, "Станция Войновка", "жд",   "в пути"),
    ("2026-11-18", "АИ-95",       1800, "НПЗ Омск",         "авто", "погрузка"),
    ("2026-11-20", "мазут М-100", 7300, "Порт Приморск",    "вода", "план"),
    ("2026-11-25", "СУГ",          900, "ГНС Челябинск",    "авто", "план"),
]


@pytest.fixture
def clean_dicts():
    """Сбрасывает DICTS к _DEFAULTS перед тестом и восстанавливает после."""
    saved_in_memory = {k: set(v) for k, v in DICTS.items()}
    saved_on_disk = None
    if os.path.exists("dicts.json"):
        with open("dicts.json", encoding="utf-8") as fh:
            saved_on_disk = fh.read()

    for k, defaults in _DEFAULTS.items():
        if k in DICTS:
            DICTS[k].clear()
            DICTS[k].update(defaults)
        else:
            DICTS[k] = set(defaults)
    _save_dicts()

    try:
        yield
    finally:
        for k, v in saved_in_memory.items():
            if k in DICTS:
                DICTS[k].clear()
                DICTS[k].update(v)
            else:
                DICTS[k] = set(v)
        for k in list(DICTS):
            if k not in saved_in_memory:
                del DICTS[k]
        if saved_on_disk is not None:
            with open("dicts.json", "w", encoding="utf-8") as fh:
                fh.write(saved_on_disk)
        elif os.path.exists("dicts.json"):
            os.remove("dicts.json")


@pytest.fixture
def reg(tmp_path, clean_dicts):
    path = tmp_path / "shipments.json"
    r = Registry(str(path))
    for date, product, volume, dest, transport, status in DEMO:
        r.add(make_shipment(r.next_id(), date, product, volume,
                            dest, transport, status))
    return r


@pytest.fixture
def reg_with_kero(reg, clean_dicts):
    assert add_reference("products", "Керосин ТС-1") is True
    rec = make_shipment(reg.next_id(), "2026-11-30", "Керосин ТС-1",
                        1200, "Порт Приморск", "жд", "план")
    reg.add(rec)
    return reg



@pytest.mark.unit
class TestSearch:
    def test_t01_multi_empty(self, reg):
        ids = multi(reg)
        assert ids == set()
        assert isinstance(ids, set)

    def test_t02_multi_one_criterion(self, reg):
        ids = multi(reg, status="в пути")
        assert ids == by_status(reg, "в пути") == {2}
        assert multi(reg, status="в пути", date_from=None, date_to=None) == ids

    def test_t03_copy_not_link(self, reg):
        ids = by_product(reg, "АИ-92")
        ids.add(999)
        assert 999 not in reg.by_product["АИ-92"]
        assert reg.by_product["АИ-92"] == {1}

    def test_t06_destination_substring(self, reg):
        assert by_destination(reg, "Омск") == {1, 3}
        assert by_destination(reg, "Войновка") == {2}
        assert by_destination(reg, "zzz") == set()

    def test_t06b_destination_exact(self, reg):
        assert by_destination_exact(reg, "НПЗ Омск") == {1, 3}
        assert by_destination_exact(reg, "Омск") == set()

    def test_t06c_destination_substring_with_new_record(self, reg_with_kero):
        assert by_destination(reg_with_kero, "Омск") == {1, 3}
        assert by_destination(reg_with_kero, "Приморск") == {4, 6}

    def test_t06d_multi_substring_destination(self, reg):
        assert multi(reg, destination="Омск") == {1, 3}
        assert multi(reg, destination="НПЗ Омск") == {1, 3}
        assert multi(reg, destination="Омск", status="доставлено") == {1}



@pytest.mark.unit
class TestModels:
    def test_t04_add_reference_twice(self, clean_dicts):
        assert add_reference("products", "Керосин ТС-1") is True
        assert "Керосин ТС-1" in PRODUCTS
        assert add_reference("products", "Керосин ТС-1") is False
        with pytest.raises(KeyError):
            add_reference("no_such", "x")

    def test_t04b_add_reference_strips(self, clean_dicts):
        assert add_reference("products", "  Тест-маркер  ") is True
        assert "Тест-маркер" in PRODUCTS
        assert "  Тест-маркер  " not in PRODUCTS

    def test_t04c_remove_reference(self, clean_dicts):
        assert add_reference("products", "Тест-маркер") is True
        assert remove_reference("products", "Тест-маркер") is True
        assert "Тест-маркер" not in PRODUCTS
        assert remove_reference("products", "Тест-маркер") is False
        with pytest.raises(KeyError):
            remove_reference("no_such", "x")

    def test_t05_shipment_after_refill(self, reg, clean_dicts):
        assert add_reference("products", "Керосин ТС-1") is True
        rec = make_shipment(reg.next_id(), "2026-11-30", "Керосин ТС-1",
                            1200, "Порт Приморск", "жд", "план")
        assert rec["product"] == "Керосин ТС-1"
        with pytest.raises(ValueError):
            make_shipment(99, "2026-11-30", "Керосин ТС-2", 100,
                          "НПЗ Омск", "жд", "план")
        reg.add(rec)
        assert reg.by_product["Керосин ТС-1"] == {6}

    def test_t08_volume_bounds(self):
        with pytest.raises(ValueError):
            make_shipment(99, "2026-11-30", "АИ-92", 0,
                          "НПЗ Омск", "жд", "план")
        with pytest.raises(ValueError):
            make_shipment(99, "2026-11-30", "АИ-92", 100001,
                          "НПЗ Омск", "жд", "план")

    def test_t08b_make_shipment_strips_destination(self):
        rec = make_shipment(1, "2026-11-30", "АИ-92", 100,
                            "  НПЗ Омск  ", "жд", "план")
        assert rec["destination"] == "НПЗ Омск"

    def test_t08c_make_shipment_rejects_unknown_status(self):
        with pytest.raises(ValueError):
            make_shipment(1, "2026-11-30", "АИ-92", 100,
                          "НПЗ Омск", "жд", "неизвестный-статус")



@pytest.mark.unit
class TestSorting:
    def test_t11b_binary_search(self, reg_with_kero):
        ids_sorted = sort_by_keys(reg_with_kero, reg_with_kero.all_ids(), "date")
        assert binary_search(reg_with_kero, ids_sorted, "date", "2026-11-20") == 4
        assert binary_search(reg_with_kero, ids_sorted, "date", "2026-12-31") is None

    def test_t11c_sort_by_keys_tiebreak(self, reg):
        ids = sort_by_keys(reg, reg.all_ids(), "status")
        plan_ids = [sid for sid in ids if reg.records[sid]["status"] == "план"]
        assert plan_ids == [4, 5]
        assert sort_by_keys(reg, reg.all_ids(), "status") == ids

    def test_t11c2_sort_by_keys_rejects_unknown(self, reg):
        with pytest.raises(ValueError):
            sort_by_keys(reg, reg.all_ids(), "product ")
        with pytest.raises(ValueError):
            sort_by_keys(reg, reg.all_ids(), "no_such_key")

    def test_t11c3_sort_by_keys_reverse(self, reg):
        asc = sort_by_keys(reg, reg.all_ids(), "date")
        desc = sort_by_keys(reg, reg.all_ids(), "date", reverse=True)
        assert asc == list(reversed(desc))



@pytest.mark.unit
class TestStorage:
    def test_t11d_edit_rejects_id_change(self, reg):
        with pytest.raises(ValueError):
            reg.edit(1, id=99)

    def test_t11d2_edit_updates_indexes(self, reg):
        assert reg.edit(5, status="погрузка") is True
        assert 5 not in reg.by_status.get("план", set())
        assert 5 in reg.by_status["погрузка"]
        assert reg.records[5]["status"] == "погрузка"
        assert reg.edit(5, status="план") is True
        assert 5 in reg.by_status["план"]
        assert 5 not in reg.by_status.get("погрузка", set())

    def test_t11d3_edit_unknown_id(self, reg):
        assert reg.edit(999, status="погрузка") is False

    def test_t11e_remove_reference_transport_no_index(self, reg):
        ok, reason = reg.remove_reference("transports", "жд")
        assert ok is False and "records" in reason
        assert "2 записей" in reason

    def test_t11e2_remove_reference_product_uses_index(self, reg):
        ok, reason = reg.remove_reference("products", "АИ-92")
        assert ok is False and "by_product" in reason
        assert "1 записей" in reason

    def test_t11e3_remove_reference_status_uses_index(self, reg):
        ok, reason = reg.remove_reference("statuses", "в пути")
        assert ok is False and "by_status" in reason
        assert "1 записей" in reason

    def test_t11e4_remove_reference_unused_value(self, clean_dicts):
        assert add_reference("products", "Тест-маркер") is True
        r = Registry("shipments_test_empty.json")
        ok, reason = r.remove_reference("products", "Тест-маркер")
        assert ok is True and reason == ""
        assert "Тест-маркер" not in PRODUCTS

    def test_t11e5_remove_reference_transport_updates_transport_set(self, reg, clean_dicts):
        ok, reason = reg.remove_reference("transports", "труба")
        assert ok is True and reason == ""
        assert "труба" not in TRANSPORT
        assert "труба" not in DICTS["transports"]

    def test_t11e6_add_reference_transport_updates_transport_set(self, clean_dicts):
        assert add_reference("transports", "воздух") is True
        assert "воздух" in TRANSPORT
        assert "воздух" in DICTS["transports"]



@pytest.mark.integration
class TestIntegration:
    def test_t09_summary_full(self, reg_with_kero, tmp_path):
        ids = reg_with_kero.all_ids()
        s = summary(reg_with_kero, ids)
        assert sum(s["volume_by_product"].values()) == 18700
        assert sum(s["volume_by_status"].values()) == 18700
        assert s["unique_destinations"] == 4
        assert s["shipments"] == 6

        out = tmp_path / "summary.json"
        assert export_summary(reg_with_kero, ids, str(out)) is True
        assert json.loads(out.read_text(encoding="utf-8")) == s

        empty = Registry(str(tmp_path / "empty.json"))
        empty_out = tmp_path / "summary_empty.json"
        assert export_summary(empty, set(), str(empty_out)) is False
        assert not empty_out.exists()

    def test_t09b_export_default_path(self, reg_with_kero):
        ids = reg_with_kero.all_ids()
        assert export_summary(reg_with_kero, ids) is True
        default_path = os.path.join(os.path.dirname(reg_with_kero.path) or ".",
                                    "summary.json")
        assert os.path.exists(default_path)
        os.remove(default_path)

    def test_t10_persistence(self, reg_with_kero, tmp_path):
        r2 = Registry(str(tmp_path / "shipments.json"))
        assert r2.records == reg_with_kero.records
        assert r2.by_product["Керосин ТС-1"] == {6}
        assert r2.by_product["АИ-92"] == {1}

    def test_t07_delete_last_id(self, reg_with_kero):
        assert reg_with_kero.delete(6) is True
        assert "Керосин ТС-1" not in reg_with_kero.by_product
        assert by_product(reg_with_kero, "Керосин ТС-1") == set()
        assert reg_with_kero.by_product["АИ-92"] == {1}

    def test_t11_edit_and_remove_ref(self, reg_with_kero, clean_dicts):
        assert reg_with_kero.edit(5, status="погрузка") is True
        assert 5 not in reg_with_kero.by_status.get("план", set())
        assert 5 in reg_with_kero.by_status["погрузка"]
        assert reg_with_kero.records[5]["status"] == "погрузка"

        s = summary(reg_with_kero, reg_with_kero.all_ids())
        assert s["volume_by_status"]["погрузка"] == 2700

        ok, reason = reg_with_kero.remove_reference("statuses", "доставлено")
        assert ok is False and "by_status" in reason

        assert add_reference("products", "Тест-маркер") is True
        ok, reason = reg_with_kero.remove_reference("products", "Тест-маркер")
        assert ok is True and "Тест-маркер" not in PRODUCTS

    def test_t11f_full_cycle(self, reg_with_kero, tmp_path, clean_dicts):
        assert reg_with_kero.edit(6, status="погрузка") is True
        assert reg_with_kero.records[6]["status"] == "погрузка"

        r2 = Registry(str(tmp_path / "shipments.json"))
        assert r2.records[6]["status"] == "погрузка"

        assert reg_with_kero.delete(6) is True
        assert "Керосин ТС-1" not in reg_with_kero.by_product

        r3 = Registry(str(tmp_path / "shipments.json"))
        assert 6 not in r3.records
        assert "Керосин ТС-1" not in r3.by_product

    def test_t11g_remove_reference_then_add_shipment_fails(self, reg, clean_dicts):
        ok, reason = reg.remove_reference("statuses", "отменено")
        assert ok is True and reason == ""
        assert "отменено" not in STATUSES

        with pytest.raises(ValueError):
            make_shipment(99, "2026-11-30", "АИ-92", 100,
                          "НПЗ Омск", "жд", "отменено")

    def test_t11h_remove_reference_keeps_old_records(self, reg, clean_dicts):
        ok, reason = reg.remove_reference("statuses", "в пути")
        assert ok is False
        assert reg.records[2]["status"] == "в пути"
        assert reg.by_status["в пути"] == {2}