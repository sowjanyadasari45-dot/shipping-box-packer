"""Request, response, and domain models."""

from typing import List, Union

from pydantic import BaseModel, ConfigDict, Field

PackageId = Union[int, str]


class Package(BaseModel):
    """A package to be shipped."""

    id: PackageId
    width: float = Field(..., gt=0)
    height: float = Field(..., gt=0)
    length: float = Field(..., gt=0)
    weight: float = Field(..., gt=0)

    @property
    def volume(self) -> float:
        return self.width * self.height * self.length

    @property
    def sorted_dimensions(self) -> List[float]:
        return sorted([self.width, self.height, self.length])


class Box(BaseModel):
    """A shipping box type from the catalogue."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    width: float = Field(..., gt=0)
    height: float = Field(..., gt=0)
    length: float = Field(..., gt=0)
    max_weight: float = Field(..., gt=0, alias="maxWeight")

    @property
    def volume(self) -> float:
        return self.width * self.height * self.length

    @property
    def sorted_dimensions(self) -> List[float]:
        return sorted([self.width, self.height, self.length])


class PackedBox(BaseModel):
    """Result summary for a single used shipping box."""

    box_type: str
    package_ids: List[PackageId]
    total_weight: float
    max_weight: float


class PackResponse(BaseModel):
    """Response returned by POST /pack."""

    box_count: int
    boxes: List[PackedBox]
