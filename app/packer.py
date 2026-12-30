"""Simple First-Fit Decreasing packing logic for shipping boxes."""

from typing import List

from app.exceptions import DuplicatePackageIdError, UnpackablePackageError
from app.models import Box, Package


def fits_dimensions(package: Package, box: Box) -> bool:
    """Check if a package fits inside a box when rotated along any axis."""
    pw, ph, pl = package.sorted_dimensions
    bw, bh, bl = box.sorted_dimensions
    return pw <= bw and ph <= bh and pl <= bl


def fits_box(package: Package, box: Box) -> bool:
    """Check if a single package fits in a box by both size and weight."""
    return fits_dimensions(package, box) and package.weight <= box.max_weight


def _explain_unpackable(package: Package, boxes: List[Box]) -> str:
    """Return a short reason why a package cannot fit in any box."""
    size_ok = any(fits_dimensions(package, box) for box in boxes)
    weight_ok = any(package.weight <= box.max_weight for box in boxes)

    if not size_ok and not weight_ok:
        return "Exceeds both dimensions and weight capacity of all boxes."
    if not size_ok:
        return "Dimensions exceed all available boxes."
    if not weight_ok:
        return "Weight exceeds maximum capacity of all boxes."
    return "No single box fits both its dimensions and weight."


class OpenBox:
    """Tracks packages placed into a single shipping box."""

    def __init__(self, box: Box) -> None:
        self.box = box
        self.packages: List[Package] = []
        self.used_volume: float = 0.0
        self.total_weight: float = 0.0

    def can_add(self, package: Package) -> bool:
        """Check whether a package can share this box.

        Rule:
        - package itself fits the box dimensions (rotation allowed),
        - remaining volume is enough for the package volume,
        - remaining weight capacity is enough for the package weight.
        """
        if not fits_dimensions(package, self.box):
            return False
        if self.used_volume + package.volume > self.box.volume:
            return False
        if self.total_weight + package.weight > self.box.max_weight:
            return False
        return True

    def add(self, package: Package) -> None:
        self.packages.append(package)
        self.used_volume += package.volume
        self.total_weight += package.weight


def _choose_smallest_box(open_box: OpenBox, boxes_smallest_first: List[Box]) -> Box:
    """Pick the smallest box type that still holds all packages in open_box."""
    for box in boxes_smallest_first:
        if box.volume < open_box.used_volume:
            continue
        if box.max_weight < open_box.total_weight:
            continue
        if all(fits_dimensions(pkg, box) for pkg in open_box.packages):
            return box
    return open_box.box


def pack_packages(packages: List[Package], boxes: List[Box]) -> List[OpenBox]:
    """Pack packages into shipping boxes using First-Fit Decreasing.

    Steps:
    1. Reject duplicate IDs and any package that fits in no box.
    2. Sort packages from largest volume to smallest.
    3. Place each package into the first open box that has space and weight left.
       If none fits, open the largest available box so other items can share it.
    4. Downsize each used box to the smallest catalogue box that fits its items.
    """
    if not packages:
        return []

    seen_ids = set()
    duplicate_ids = []
    for pkg in packages:
        if pkg.id in seen_ids and pkg.id not in duplicate_ids:
            duplicate_ids.append(pkg.id)
        seen_ids.add(pkg.id)
    if duplicate_ids:
        raise DuplicatePackageIdError(duplicate_ids)

    unpackable = []
    for pkg in packages:
        if not any(fits_box(pkg, box) for box in boxes):
            unpackable.append(
                {"id": pkg.id, "reason": _explain_unpackable(pkg, boxes)}
            )
    if unpackable:
        raise UnpackablePackageError(unpackable)

    sorted_packages = sorted(packages, key=lambda p: (-p.volume, -p.weight))
    boxes_largest_first = sorted(boxes, key=lambda b: (-b.volume, -b.max_weight))
    boxes_smallest_first = sorted(boxes, key=lambda b: (b.volume, b.max_weight))

    open_boxes: List[OpenBox] = []

    for pkg in sorted_packages:
        placed = False
        for open_box in open_boxes:
            if open_box.can_add(pkg):
                open_box.add(pkg)
                placed = True
                break

        if not placed:
            largest_fitting = next(box for box in boxes_largest_first if fits_box(pkg, box))
            new_box = OpenBox(largest_fitting)
            new_box.add(pkg)
            open_boxes.append(new_box)

    for open_box in open_boxes:
        open_box.box = _choose_smallest_box(open_box, boxes_smallest_first)

    return open_boxes
