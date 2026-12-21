import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from tinydb import TinyDB
from tinydb.storages import MemoryStorage

from services.api.models import SupplierCreate, SupplierRateUpdate, SupplierStatusUpdate
from services.api.routes import suppliers


@pytest.fixture
def supplier_table(monkeypatch):
    database = TinyDB(storage=MemoryStorage)
    table = database.table("suppliers")
    monkeypatch.setattr(suppliers, "suppliers_table", table)
    yield table
    database.close()


def test_create_supplier_persists_valid_supplier(supplier_table):
    data = SupplierCreate(name="Proveedor", country="ES", categories=["pharma"], rate=25)

    result = suppliers.create_supplier(data, current_user={})

    assert result.name == "Proveedor"
    assert result.status == "active"
    assert supplier_table.get(doc_id=result.id)["rate"] == 25


def test_create_supplier_accepts_minimum_nonempty_values(supplier_table):
    data = SupplierCreate(name="A", country="E", categories=["pharma"], rate=0.01)

    result = suppliers.create_supplier(data, current_user={})

    assert result.rate == 0.01
    assert result.name == "A"


@pytest.mark.parametrize("overrides", [
    {"name": "   "},
    {"categories": []},
    {"categories": ["unknown"]},
    {"rate": 0},
])
def test_create_supplier_rejects_invalid_data(supplier_table, overrides):
    data = {"name": "Proveedor", "country": "ES", "categories": ["pharma"], "rate": 25}

    with pytest.raises(ValidationError):
        SupplierCreate(**(data | overrides))

    assert len(supplier_table) == 0


@pytest.fixture
def supplier(supplier_table):
    data = SupplierCreate(name="Proveedor", country="ES", categories=["pharma", "diagnostics"], rate=25)
    return suppliers.create_supplier(data, current_user={})


def test_list_suppliers_filters_country_and_category_case_insensitively(supplier):
    results = suppliers.list_suppliers(country="es", category="PHARMA", current_user={})
    assert [item.id for item in results] == [supplier.id]


def test_list_suppliers_returns_empty_for_unmatched_filter(supplier):
    assert suppliers.list_suppliers(country="US", category=None, current_user={}) == []
    assert suppliers.list_suppliers(country=None, category="missing", current_user={}) == []


def test_list_suppliers_propagates_storage_failure(supplier_table, monkeypatch):
    def fail_iteration():
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(supplier_table.__class__, "__iter__", lambda self: fail_iteration())
    with pytest.raises(RuntimeError, match="storage unavailable"):
        suppliers.list_suppliers(country=None, category=None, current_user={})


def test_get_supplier_returns_existing_record(supplier):
    assert suppliers.get_supplier(supplier.id, current_user={}) == supplier


@pytest.mark.parametrize("supplier_id", [0, 999])
def test_get_supplier_rejects_missing_ids(supplier, supplier_id):
    with pytest.raises(HTTPException) as error:
        suppliers.get_supplier(supplier_id, current_user={})
    assert error.value.status_code == 404


@pytest.mark.parametrize("rate", [30, 0.01])
def test_update_supplier_rate_persists_positive_value(supplier, rate):
    result = suppliers.update_supplier_rate(supplier.id, SupplierRateUpdate(rate=rate), current_user={})
    assert result.rate == rate


def test_update_supplier_rate_rejects_invalid_rate_and_missing_supplier(supplier):
    with pytest.raises(ValidationError):
        SupplierRateUpdate(rate=0)
    with pytest.raises(HTTPException) as error:
        suppliers.update_supplier_rate(999, SupplierRateUpdate(rate=1), current_user={})
    assert error.value.status_code == 404


@pytest.mark.parametrize("status", ["suspended", "active"])
def test_update_supplier_status_accepts_supported_values(supplier, status):
    result = suppliers.update_supplier_status(supplier.id, SupplierStatusUpdate(status=status), current_user={})
    assert result.status == status


def test_update_supplier_status_rejects_invalid_status_and_missing_supplier(supplier):
    with pytest.raises(ValidationError):
        SupplierStatusUpdate(status="unknown")
    with pytest.raises(HTTPException) as error:
        suppliers.update_supplier_status(999, SupplierStatusUpdate(status="active"), current_user={})
    assert error.value.status_code == 404


def test_delete_supplier_removes_record_and_rejects_repeat_deletion(supplier, supplier_table):
    response = suppliers.delete_supplier(supplier.id, current_user={})
    assert response.status_code == 204
    assert supplier_table.get(doc_id=supplier.id) is None
    with pytest.raises(HTTPException) as error:
        suppliers.delete_supplier(supplier.id, current_user={})
    assert error.value.status_code == 404


def test_delete_supplier_rejects_invalid_boundary_id(supplier_table):
    with pytest.raises(HTTPException) as error:
        suppliers.delete_supplier(0, current_user={})
    assert error.value.status_code == 404