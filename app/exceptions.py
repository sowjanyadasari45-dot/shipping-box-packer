"""Simple domain exceptions for the packing service."""


class UnpackablePackageError(Exception):
    """Raised when one or more packages cannot fit in any available box."""

    def __init__(self, unpackable_items):
        self.unpackable_items = unpackable_items
        ids = ", ".join(str(item["id"]) for item in unpackable_items)
        super().__init__(f"Cannot pack package(s): {ids}")


class DuplicatePackageIdError(Exception):
    """Raised when duplicate package IDs are sent in the same request."""

    def __init__(self, duplicate_ids):
        self.duplicate_ids = duplicate_ids
        ids = ", ".join(str(pkg_id) for pkg_id in duplicate_ids)
        super().__init__(f"Duplicate package ID(s): {ids}")
