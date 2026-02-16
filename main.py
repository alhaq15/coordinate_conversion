from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator
from typing import Union
from pyproj import CRS, Transformer
import re

app = FastAPI()


# =========================
# Utility Function: DMS → Decimal
# =========================
def parse_dms(value: Union[str, float]) -> float:
    """
    Convert DMS string to decimal degree.
    If already float/int, return as float.
    """

    # Jika sudah float
    if isinstance(value, (int, float)):
        return float(value)

    value = value.strip()

    # Regex format: 6°10'12"S atau 106°49'48"E
    pattern = r"""^
        (\d+)[°\s]
        (\d+)?['\s]?
        (\d+(?:\.\d+)?)?["\s]?
        ([NSEW])?
        $
    """

    match = re.match(pattern, value, re.VERBOSE | re.IGNORECASE)

    if not match:
        raise ValueError("Invalid DMS format")

    degrees = float(match.group(1))
    minutes = float(match.group(2)) if match.group(2) else 0
    seconds = float(match.group(3)) if match.group(3) else 0
    direction = match.group(4)

    decimal = degrees + minutes / 60 + seconds / 3600

    if direction and direction.upper() in ["S", "W"]:
        decimal = -decimal

    return decimal


# =========================
# Request Model
# =========================
class CoordinateRequest(BaseModel):
    latitude: Union[str, float]
    longitude: Union[str, float]
    source_crs: str
    target_crs: str

    # Parse DMS otomatis
    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v):
        decimal = parse_dms(v)

        if not -90 <= decimal <= 90:
            raise ValueError("Latitude must be between -90 and 90")

        return decimal

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v):
        decimal = parse_dms(v)

        if not -180 <= decimal <= 180:
            raise ValueError("Longitude must be between -180 and 180")

        return decimal

    @field_validator("source_crs", "target_crs")
    @classmethod
    def validate_crs(cls, v):
        try:
            CRS.from_user_input(v)
        except Exception:
            raise ValueError(f"Invalid CRS code: {v}")
        return v


# =========================
# Response Model
# =========================
class CoordinateResponse(BaseModel):
    input_latitude: float
    input_longitude: float
    source_crs: str
    target_crs: str
    result_x: float
    result_y: float


# =========================
# Endpoint
# =========================
@app.post("/convert", response_model=CoordinateResponse)
def convert_coordinates(request: CoordinateRequest):

    try:
        transformer = Transformer.from_crs(
            request.source_crs,
            request.target_crs,
            always_xy=True
        )

        # selalu (lon, lat)
        x, y = transformer.transform(
            request.longitude,
            request.latitude
        )

        return CoordinateResponse(
            input_latitude=request.latitude,
            input_longitude=request.longitude,
            source_crs=request.source_crs,
            target_crs=request.target_crs,
            result_x=x,
            result_y=y
        )

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
