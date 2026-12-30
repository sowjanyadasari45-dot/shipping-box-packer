"""Unit tests for the packing logic."""

import pytest

from app.config import load_boxes
from app.exceptions import DuplicatePackageIdError, UnpackablePackageError
from app.models import Box, Package
from app.packer import fits_box, fits_dimensions, pack_packages

BOXES = [
    Box(name="A", width=150, height=150, length=150, maxWeight=1000),
    Box(name="B", width=100, height=200, length=100, maxWeight=1000),
    Box(name="C", width=300, height=400, length=300, maxWeight=3000),
]


def test_load_boxes_from_default_json():
    boxes = load_boxes()
    assert [b.name for b in boxes] == ["A", "B", "C"]
    assert boxes[2].max_weight == 3000


def test_fits_dimensions_allows_rotation():
    pkg = Package(id=1, width=200, height=100, length=100, weight=50)
    assert fits_dimensions(pkg, BOXES[1]) is True  # Box B is 100x200x100


def test_fits_box_checks_weight():
    heavy_pkg = Package(id=1, width=10, height=10, length=10, weight=1001)
    assert fits_dimensions(heavy_pkg, BOXES[0]) is True
    assert fits_box(heavy_pkg, BOXES[0]) is False


def test_empty_package_list_returns_zero_boxes():
    assert pack_packages([], BOXES) == []


def test_example_payload_packs_into_one_box_b():
    packages = [
        Package(id=123, width=10, height=10, length=10, weight=5),
        Package(id=125, width=5, height=5, length=10, weight=10),
    ]
    result = pack_packages(packages, BOXES)
    assert len(result) == 1
    assert result[0].box.name == "B"  # B has smaller volume than A
    assert sorted(p.id for p in result[0].packages) == [123, 125]
    assert result[0].total_weight == 15


def test_selects_box_a_when_package_too_wide_for_box_b():
    packages = [Package(id=1, width=120, height=120, length=120, weight=100)]
    result = pack_packages(packages, BOXES)
    assert len(result) == 1
    assert result[0].box.name == "A"


def test_rotated_package_selects_box_b():
    packages = [Package(id="long", width=200, height=100, length=100, weight=200)]
    result = pack_packages(packages, BOXES)
    assert len(result) == 1
    assert result[0].box.name == "B"


def test_splits_boxes_when_weight_limit_exceeded():
    packages = [
        Package(id=1, width=10, height=10, length=10, weight=1500),
        Package(id=2, width=10, height=10, length=10, weight=1500),
        Package(id=3, width=10, height=10, length=10, weight=1500),
    ]
    result = pack_packages(packages, BOXES)
    assert len(result) == 2
    assert all(b.total_weight <= b.box.max_weight for b in result)


def test_splits_boxes_when_volume_limit_exceeded():
    packages = [
        Package(id=1, width=300, height=300, length=250, weight=100),
        Package(id=2, width=300, height=300, length=250, weight=100),
    ]
    result = pack_packages(packages, BOXES)
    assert len(result) == 2
    assert all(b.box.name == "C" for b in result)


def test_exact_box_boundary_fits():
    packages = [Package(id=1, width=300, height=400, length=300, weight=3000)]
    result = pack_packages(packages, BOXES)
    assert len(result) == 1
    assert result[0].box.name == "C"


def test_oversized_package_raises_unpackable_error():
    packages = [Package(id=99, width=500, height=100, length=100, weight=10)]
    with pytest.raises(UnpackablePackageError) as exc_info:
        pack_packages(packages, BOXES)
    assert exc_info.value.unpackable_items[0]["id"] == 99


def test_overweight_package_raises_unpackable_error():
    packages = [Package(id=88, width=10, height=10, length=10, weight=4000)]
    with pytest.raises(UnpackablePackageError) as exc_info:
        pack_packages(packages, BOXES)
    assert exc_info.value.unpackable_items[0]["id"] == 88


def test_multiple_unpackable_packages_are_all_reported():
    packages = [
        Package(id=1, width=10, height=10, length=10, weight=5),
        Package(id=2, width=500, height=10, length=10, weight=5),
        Package(id=3, width=10, height=10, length=10, weight=5000),
    ]
    with pytest.raises(UnpackablePackageError) as exc_info:
        pack_packages(packages, BOXES)
    ids = [item["id"] for item in exc_info.value.unpackable_items]
    assert ids == [2, 3]


def test_duplicate_ids_raise_error():
    packages = [
        Package(id=1, width=10, height=10, length=10, weight=5),
        Package(id=1, width=5, height=5, length=5, weight=2),
    ]
    with pytest.raises(DuplicatePackageIdError):
        pack_packages(packages, BOXES)


def test_every_package_is_packed_exactly_once():
    packages = [
        Package(id=i, width=60, height=60, length=60, weight=200)
        for i in range(1, 11)
    ]
    result = pack_packages(packages, BOXES)
    packed_ids = [pkg.id for box in result for pkg in box.packages]
    assert sorted(packed_ids) == list(range(1, 11))
