"""Pydantic request/response schemas and internal domain models."""

from dataclasses import dataclass
from typing import List, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field


PackageId = Union[int, str]


class PackageInput(BaseModel):
    """A single package submitted to the packing endpoint."""

    id: PackageId = Field(..., description="Unique identifier for the package.")
    width: float = Field(..., gt=0, description="Package width (must be > 0).")
    height: float = Field(..., gt=0, description="Package height (must be > 0).")
    length: float = Field(..., gt=0, description="Package length (must be > 0).")
    weight: float = Field(..., gt=0, description="Package weight (must be > 0).")

    def to_domain(self) -> "Package":
        return Package(
            id=self.id,
            width=float(self.width),
            height=float(self.height),
            length=float(self.length),
            weight=float(self.weight),
        )


class BoxSpec(BaseModel):
    """Specification of a shipping box type from the catalogue."""

    name: str = Field(..., min_length=1, description="Box type identifier (e.g. A, B, C).")
    width: float = Field(..., gt=0, description="Internal box width.")
    height: float = Field(..., gt=0, description="Internal box height.")
    length: float = Field(..., gt=0, description="Internal box length.")
    max_weight: float = Field(..., gt=0, alias="maxWeight", description="Maximum weight capacity.")

    model_config = ConfigDict(populate_by_name=True)

    def to_domain(self) -> "BoxType":
        return BoxType(
            name=self.name,
            width=float(self.width),
            height=float(self.height),
            length=float(self.length),
            max_weight=float(self.max_weight),
        )


class PackedBoxResponse(BaseModel):
    """Summary of a single shipping box in the packing result."""

    box_type: str = Field(..., description="Catalogue name of the selected box type.")
    package_ids: List[PackageId] = Field(..., description="IDs of packages placed in this box.")
    total_weight: float = Field(..., description="Combined weight of packages in this box.")
    max_weight: float = Field(..., description="Maximum weight capacity of this box.")


class PackResponse(BaseModel):
    """Response returned by the packing endpoint."""

    box_count: int = Field(..., ge=0, description="Total number of shipping boxes required.")
    boxes: List[PackedBoxResponse] = Field(
        default_factory=list,
        description="Per-box breakdown of assigned packages.",
    )


class ErrorResponse(BaseModel):
    """Consistent error response schema."""

    error: str
    detail: str


class UnpackableItemResponse(BaseModel):
    """Details of a single package that fits in no available box."""

    id: PackageId
    reason: str


class UnpackableErrorResponse(ErrorResponse):
    """Error response returned when one or more packages cannot be packed."""

    unpackable_packages: List[UnpackableItemResponse]


@dataclass(frozen=True)
class Package:
    """Internal immutable representation of a package."""

    id: PackageId
    width: float
    height: float
    length: float
    weight: float

    @property
    def volume(self) -> float:
        return self.width * self.height * self.length

    @property
    def sorted_dimensions(self) -> Tuple[float, float, float]:
        dims = sorted((self.width, self.height, self.length))
        return (dims[0], dims[1], dims[2])

    @property
    def max_dimension(self) -> float:
        return max(self.width, self.height, self.length)


@dataclass(frozen=True)
class BoxType:
    """Internal immutable representation of a shipping box type."""

    name: str
    width: float
    height: float
    length: float
    max_weight: float

    @property
    def volume(self) -> float:
        return self.width * self.height * self.length

    @property
    def sorted_dimensions(self) -> Tuple[float, float, float]:
        dims = sorted((self.width, self.height, self.length))
        return (dims[0], dims[1], dims[2])
