"""Shipping box packing algorithm.

Approach:
1. Validate unique package IDs and verify every package can fit alone in at
   least one box from the catalogue (fail fast with all unpackable items).
2. Sort packages largest-first by volume (tie-breakers: weight, max dimension,
   and ID) — classic First-Fit Decreasing (FFD).
3. Pack packages into open boxes using a 3D guillotine free-space heuristic
   that allows orthogonal 90-degree rotation and enforces both geometry and
   weight capacity. Each placed item splits the occupied free cuboid into up
   to three strictly disjoint leftover cuboids, so overlaps are impossible.
4. When a new box must be opened, open the largest box from the catalogue that
   fits the package to minimize the total number of boxes required.
5. After all packages are placed, right-size each box down to the smallest
   catalogue box type that can still hold all of that box's assigned packages.
"""

from collections import Counter
from itertools import permutations
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.exceptions import (
    DuplicatePackageIdError,
    UnpackablePackageDetail,
    UnpackablePackagesError,
)
from app.models import BoxType, Package

EPSILON = 1e-9
Cuboid = Tuple[float, float, float]


def unique_orientations(width: float, height: float, length: float) -> List[Cuboid]:
    """Return unique axis-aligned (90-degree rotated) orientations of a cuboid."""
    seen: Set[Cuboid] = set()
    orientations: List[Cuboid] = []
    for perm in permutations((width, height, length)):
        if perm not in seen:
            seen.add(perm)
            orientations.append((perm[0], perm[1], perm[2]))
    return orientations


def fits_dimensions(package: Package, box: BoxType) -> bool:
    """Return True if the package fits geometrically inside the box in any rotation."""
    pw, ph, pl = package.sorted_dimensions
    bw, bh, bl = box.sorted_dimensions
    return pw <= bw + EPSILON and ph <= bh + EPSILON and pl <= bl + EPSILON


def fits_weight(package: Package, box: BoxType) -> bool:
    """Return True if the package weight does not exceed the box weight capacity."""
    return package.weight <= box.max_weight + EPSILON


def can_fit_individually(package: Package, box: BoxType) -> bool:
    """Return True if a single package fits inside the given box."""
    return fits_dimensions(package, box) and fits_weight(package, box)


def _diagnose_unpackable(package: Package, catalogue: Sequence[BoxType]) -> str:
    """Produce a clear explanation for why a package fits in no available box."""
    dim_ok = any(fits_dimensions(package, box) for box in catalogue)
    weight_ok = any(fits_weight(package, box) for box in catalogue)

    if not dim_ok and not weight_ok:
        max_weight = max(box.max_weight for box in catalogue)
        return (
            "Dimensions ({0}x{1}x{2}) and weight ({3}) exceed every available box "
            "(max weight capacity is {4})."
        ).format(package.width, package.height, package.length, package.weight, max_weight)
    if not dim_ok:
        return "Dimensions ({0}x{1}x{2}) exceed every available box in all orientations.".format(
            package.width, package.height, package.length
        )
    if not weight_ok:
        max_weight = max(box.max_weight for box in catalogue)
        return "Weight ({0}) exceeds the maximum box capacity ({1}).".format(
            package.weight, max_weight
        )
    return (
        "No single box satisfies both dimensions ({0}x{1}x{2}) and weight ({3})."
    ).format(package.width, package.height, package.length, package.weight)


def _split_free_cuboid(free: Cuboid, placed: Cuboid) -> List[Cuboid]:
    """Split a free cuboid into up to three disjoint leftover cuboids.

    Gives the full cross-section to the axis with the largest remaining slack
    to keep leftover spaces as large and usable as possible.
    """
    fw, fh, fl = free
    ow, oh, ol = placed
    dx = fw - ow
    dy = fh - oh
    dz = fl - ol

    if dx >= dy and dx >= dz:
        candidates = (
            (dx, fh, fl),
            (ow, dy, fl),
            (ow, oh, dz),
        )
    elif dy >= dx and dy >= dz:
        candidates = (
            (fw, dy, fl),
            (dx, oh, fl),
            (ow, oh, dz),
        )
    else:
        candidates = (
            (fw, fh, dz),
            (dx, fh, ol),
            (ow, dy, ol),
        )

    return [c for c in candidates if c[0] > EPSILON and c[1] > EPSILON and c[2] > EPSILON]


class OpenBox:
    """Mutable state of a shipping box being filled with packages."""

    def __init__(self, box_type: BoxType) -> None:
        self.box_type = box_type
        self.packages: List[Package] = []
        self.total_weight: float = 0.0
        self.free_spaces: List[Cuboid] = [
            (box_type.width, box_type.height, box_type.length)
        ]

    @property
    def remaining_weight(self) -> float:
        return self.box_type.max_weight - self.total_weight

    def try_place(self, package: Package) -> bool:
        """Attempt to place ``package`` into this box using best-fit free space.

        Returns True and updates box state if placed; otherwise returns False.
        """
        if self.total_weight + package.weight > self.box_type.max_weight + EPSILON:
            return False

        best_index: Optional[int] = None
        best_orientation: Optional[Cuboid] = None
        best_volume: float = float("inf")

        orientations = unique_orientations(package.width, package.height, package.length)

        for idx, (fw, fh, fl) in enumerate(self.free_spaces):
            space_volume = fw * fh * fl
            if space_volume >= best_volume:
                continue
            for ow, oh, ol in orientations:
                if ow <= fw + EPSILON and oh <= fh + EPSILON and ol <= fl + EPSILON:
                    best_index = idx
                    best_orientation = (ow, oh, ol)
                    best_volume = space_volume
                    break

        if best_index is None or best_orientation is None:
            return False

        chosen_space = self.free_spaces.pop(best_index)
        self.free_spaces.extend(_split_free_cuboid(chosen_space, best_orientation))
        self.packages.append(package)
        self.total_weight += package.weight
        return True


def _validate_unique_ids(packages: Sequence[Package]) -> None:
    counts = Counter(pkg.id for pkg in packages)
    duplicates = [pkg_id for pkg_id, count in counts.items() if count > 1]
    if duplicates:
        raise DuplicatePackageIdError(duplicates)


def _validate_all_packable(
    packages: Sequence[Package], catalogue: Sequence[BoxType]
) -> None:
    unpackable: List[UnpackablePackageDetail] = []
    for pkg in packages:
        if not any(can_fit_individually(pkg, box) for box in catalogue):
            unpackable.append(
                UnpackablePackageDetail(
                    package_id=pkg.id,
                    reason=_diagnose_unpackable(pkg, catalogue),
                )
            )
    if unpackable:
        raise UnpackablePackagesError(unpackable)


def _try_pack_into_single_box(
    packages: Sequence[Package], box_type: BoxType
) -> Optional[OpenBox]:
    """Return a packed ``OpenBox`` if all packages fit in ``box_type``, else None."""
    candidate = OpenBox(box_type)
    for pkg in packages:
        if not candidate.try_place(pkg):
            return None
    return candidate


def _right_size_box(
    open_box: OpenBox, catalogue_ascending: Sequence[BoxType]
) -> OpenBox:
    """Downsize an open box to the smallest catalogue box that fits its contents."""
    for box_type in catalogue_ascending:
        if box_type.volume > open_box.box_type.volume + EPSILON:
            continue
        if box_type.name == open_box.box_type.name:
            continue
        if box_type.max_weight + EPSILON < open_box.total_weight:
            continue
        repacked = _try_pack_into_single_box(open_box.packages, box_type)
        if repacked is not None:
            return repacked
    return open_box


def pack_packages(
    packages: Sequence[Package], catalogue: Sequence[BoxType]
) -> List[OpenBox]:
    """Pack packages into the fewest feasible shipping boxes from ``catalogue``.

    Raises:
        ValueError: If ``catalogue`` is empty.
        DuplicatePackageIdError: If duplicate package IDs are provided.
        UnpackablePackagesError: If any package cannot fit in any box alone.
    """
    if not catalogue:
        raise ValueError("Box catalogue must contain at least one box type.")

    if not packages:
        return []

    _validate_unique_ids(packages)
    _validate_all_packable(packages, catalogue)

    sorted_packages = sorted(
        packages,
        key=lambda p: (-p.volume, -p.weight, -p.max_dimension, str(p.id)),
    )
    catalogue_descending = sorted(
        catalogue,
        key=lambda b: (-b.volume, -b.max_weight, b.name),
    )
    catalogue_ascending = sorted(
        catalogue,
        key=lambda b: (b.volume, b.max_weight, b.name),
    )

    open_boxes: List[OpenBox] = []

    for pkg in sorted_packages:
        placed = False
        for open_box in open_boxes:
            if open_box.try_place(pkg):
                placed = True
                break

        if not placed:
            for box_type in catalogue_descending:
                new_box = OpenBox(box_type)
                if new_box.try_place(pkg):
                    open_boxes.append(new_box)
                    placed = True
                    break

    return [_right_size_box(box, catalogue_ascending) for box in open_boxes]
