from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Corner = Literal["nw", "ne", "sw", "se"]
ShotCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{3,18}$")]
Offset = Annotated[float, Field(ge=-100, le=100, allow_inf_nan=False)]


class ShotEntry(BaseModel):
    code: ShotCode
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=90)]
    max_adjustment_px: Annotated[float, Field(ge=0.5, le=15, allow_inf_nan=False)]


class Fiducial(BaseModel):
    corner: Corner
    x_error_px: Offset
    y_error_px: Offset


class FourCorners(BaseModel):
    points: Annotated[list[Fiducial], Field(min_length=4, max_length=4)]

    @model_validator(mode="after")
    def one_per_corner(self):
        if len({point.corner for point in self.points}) != 4:
            raise ValueError("Each of the four corners must occur exactly once")
        return self


class InitialCapture(FourCorners):
    frame_no: Annotated[int, Field(ge=1, le=20000)]
    purpose: Literal["reference", "inspection"]
