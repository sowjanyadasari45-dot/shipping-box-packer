"""Domain exceptions for the packing service."""

from typing import List, Union


PackageId = Union[int, str]


class UnpackablePackageDetail:
    """Details explaining why a single package cannot fit in any box."""

    def __init__(self, package_id: PackageId, reason: str) -> None:
        self.package_id = package_id
        self.reason = reason

    def to_dict(self) -> dict:
        return {"id": self.package_id, "reason": self.reason}


class UnpackablePackagesError(Exception):
    """Raised when one or more packages cannot fit in any available box."""

    def __init__(self, unpackable: List[UnpackablePackageDetail]) -> None:
        self.unpackable = unpackable
        ids = ", ".join(str(item.package_id) for item in unpackable)
        super().__init__(
            "One or more packages cannot fit in any available shipping box: {0}".format(ids)
        )


class DuplicatePackageIdError(Exception):
    """Raised when the request contains duplicate package identifiers."""

    def __init__(self, duplicate_ids: List[PackageId]) -> None:
        self.duplicate_ids = duplicate_ids
        ids = ", ".join(str(pid) for pid in duplicate_ids)
        super().__init__("Duplicate package IDs are not allowed: {0}".format(ids))


class CatalogueConfigurationError(Exception):
    """Raised when the shipping box catalogue cannot be loaded or is invalid."""
