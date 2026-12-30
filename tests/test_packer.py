"""Unit tests for the core packing algorithm and box catalogue loader."""

import json
from pathlib import Path

import pytest

from app.config import load_box_catalogue
from app.exceptions import (
    CatalogueConfigurationError,
    DuplicatePackageIdError,
    UnpackablePackagesError,
)
from app.models import BoxType, Package
from app.packer import (
    can_fit_individually,
    fits_dimensions,
    fits_weight,
    pack_packages,
    unique_orientations,
)


CATALOGUE = [
    BoxType(name="A", width=150, height=150, length=150, max_weight=1000),
    BoxType(name="B", width=100, height=200, length=100, max_weight=1000),
    BoxType(name="C", width=300, height=400, length=300, max_weight=3000),
]


class TestOrientationsAndFit:
    def test_unique_orientations_cube(self):
        assert unique_orientations(10, 10, 10) == [(10, 10, 10)]

    def test_unique_orientations_two_equal_sides(self):
        assert len(unique_orientations(100, 200, 100)) == 3

    def test_unique_orientations_distinct_sides(self):
        assert len(unique_orientations(10, 20, 30)) == 6

    def test_fits_dimensions_with_rotation(self):
        pkg = Package(id=1, width=200, height=100, length=100, weight=10)
        box_b = CATALOGUE[1]
        assert fits_dimensions(pkg, box_b) is True

    def test_fits_dimensions_exact_boundary(self):
        pkg = Package(id=1, width=150, height=150, length=150, weight=1000)
        box_a = CATALOGUE[0]
        assert can_fit_individually(pkg, box_a) is True

    def test_fails_when_weight_exceeds_box_limit(self):
        pkg = Package(id=1, width=10, height=10, length=10, weight=1001)
        box_a = CATALOGUE[0]
        assert fits_dimensions(pkg, box_a) is True
        assert fits_weight(pkg, box_a) is False
        assert can_fit_individually(pkg, box_a) is False


class TestPackPackages:
    def test_empty_input_returns_no_boxes(self):
        assert pack_packages([], CATALOGUE) == []

    def test_empty_catalogue_raises_value_error(self):
        pkg = Package(id=1, width=10, height=10, length=10, weight=5)
        with pytest.raises(ValueError):
            pack_packages([pkg], [])

    def test_assignment_example_packs_into_single_box_b(self):
        packages = [
            Package(id=123, width=10, height=10, length=10, weight=5),
            Package(id=125, width=5, height=5, length=10, weight=10),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        # Box B (2,000,000) has smaller volume than Box A (3,375,000).
        assert result[0].box_type.name == "B"
        assert sorted(p.id for p in result[0].packages) == [123, 125]
        assert result[0].total_weight == pytest.approx(15.0)

    def test_two_100_cubes_stack_into_single_box_b(self):
        packages = [
            Package(id=1, width=100, height=100, length=100, weight=500),
            Package(id=2, width=100, height=100, length=100, weight=500),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "B"
        assert result[0].total_weight == pytest.approx(1000.0)

    def test_two_100_cubes_exceeding_box_b_weight_use_box_c(self):
        packages = [
            Package(id=1, width=100, height=100, length=100, weight=600),
            Package(id=2, width=100, height=100, length=100, weight=600),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "C"
        assert result[0].total_weight == pytest.approx(1200.0)

    def test_three_small_heavy_items_split_by_weight_limit(self):
        # Each fits easily in Box C by size, combined weight is 4500 > 3000.
        packages = [
            Package(id=1, width=10, height=10, length=10, weight=1500),
            Package(id=2, width=10, height=10, length=10, weight=1500),
            Package(id=3, width=10, height=10, length=10, weight=1500),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 2
        assert all(box.total_weight <= box.box_type.max_weight for box in result)

    def test_rotated_long_item_fits_in_box_b(self):
        packages = [Package(id="long-1", width=200, height=100, length=100, weight=200)]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "B"

    def test_cube_too_wide_for_box_b_selects_box_a(self):
        packages = [Package(id="cube-120", width=120, height=120, length=120, weight=100)]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "A"

    def test_two_large_cubes_that_cannot_share_box_c_require_two_boxes(self):
        # Volume of two 200x200x200 cubes is 16M < Box C volume 36M,
        # but they physically cannot fit together inside 300x400x300
        # without overlapping along width (200+200 > 300), length (200+200 > 300)
        # — WAIT: stacked along height (200+200 = 400 <= 400), they DO fit!
        # So test 200x201x200 cubes where 201+201 = 402 > 400.
        packages = [
            Package(id=1, width=200, height=201, length=200, weight=100),
            Package(id=2, width=200, height=201, length=200, weight=100),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 2
        assert all(box.box_type.name == "C" for box in result)

    def test_oversized_dimensions_raise_unpackable_error(self):
        packages = [Package(id=99, width=301, height=401, length=301, weight=10)]
        with pytest.raises(UnpackablePackagesError) as exc_info:
            pack_packages(packages, CATALOGUE)
        assert len(exc_info.value.unpackable) == 1
        assert exc_info.value.unpackable[0].package_id == 99
        assert "Dimensions" in exc_info.value.unpackable[0].reason

    def test_overweight_package_raises_unpackable_error(self):
        packages = [Package(id=88, width=10, height=10, length=10, weight=3001)]
        with pytest.raises(UnpackablePackagesError) as exc_info:
            pack_packages(packages, CATALOGUE)
        assert exc_info.value.unpackable[0].package_id == 88
        assert "Weight" in exc_info.value.unpackable[0].reason

    def test_multiple_unpackable_packages_are_all_reported(self):
        packages = [
            Package(id=1, width=10, height=10, length=10, weight=5),
            Package(id=2, width=500, height=10, length=10, weight=5),
            Package(id=3, width=10, height=10, length=10, weight=5000),
        ]
        with pytest.raises(UnpackablePackagesError) as exc_info:
            pack_packages(packages, CATALOGUE)
        reported_ids = [item.package_id for item in exc_info.value.unpackable]
        assert reported_ids == [2, 3]

    def test_duplicate_package_ids_raise_error(self):
        packages = [
            Package(id=1, width=10, height=10, length=10, weight=5),
            Package(id=1, width=5, height=5, length=5, weight=2),
        ]
        with pytest.raises(DuplicatePackageIdError) as exc_info:
            pack_packages(packages, CATALOGUE)
        assert exc_info.value.duplicate_ids == [1]

    def test_single_box_c_exact_fit(self):
        packages = [Package(id=1, width=300, height=400, length=300, weight=3000)]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "C"

    def test_floating_point_dimensions_and_weights(self):
        packages = [
            Package(id="f1", width=0.1, height=0.1, length=0.1, weight=0.1),
            Package(id="f2", width=0.2, height=0.2, length=0.2, weight=0.2),
        ]
        result = pack_packages(packages, CATALOGUE)
        assert len(result) == 1
        assert result[0].box_type.name == "B"
        assert result[0].total_weight == pytest.approx(0.3)

    def test_every_package_assigned_exactly_once(self):
        packages = [
            Package(id=i, width=50 + (i % 4) * 20, height=60, length=50, weight=100)
            for i in range(1, 16)
        ]
        result = pack_packages(packages, CATALOGUE)
        assigned_ids = [pkg.id for box in result for pkg in box.packages]
        assert sorted(assigned_ids) == list(range(1, 16))
        assert all(box.total_weight <= box.box_type.max_weight for box in result)


class TestCatalogueLoader:
    def test_loads_default_catalogue(self):
        catalogue = load_box_catalogue()
        assert [box.name for box in catalogue] == ["A", "B", "C"]
        assert catalogue[0].volume == pytest.approx(150 * 150 * 150)
        assert catalogue[2].max_weight == pytest.approx(3000)

    def test_missing_file_raises_error(self, tmp_path: Path):
        with pytest.raises(CatalogueConfigurationError):
            load_box_catalogue(tmp_path / "does_not_exist.json")

    def test_invalid_json_raises_error(self, tmp_path: Path):
        bad_file = tmp_path / "boxes.json"
        bad_file.write_text("{not valid json", encoding="utf-8")
        with pytest.raises(CatalogueConfigurationError):
            load_box_catalogue(bad_file)

    def test_duplicate_box_names_raise_error(self, tmp_path: Path):
        dup_file = tmp_path / "boxes.json"
        dup_file.write_text(
            json.dumps(
                [
                    {"name": "A", "width": 10, "height": 10, "length": 10, "maxWeight": 10},
                    {"name": "A", "width": 20, "height": 20, "length": 20, "maxWeight": 20},
                ]
            ),
            encoding="utf-8",
        )
        with pytest.raises(CatalogueConfigurationError):
            load_box_catalogue(dup_file)
