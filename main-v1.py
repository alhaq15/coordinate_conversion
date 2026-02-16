from typing import Union
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Query
from pyproj import Proj, Transformer, Geod, CRS
from pyproj.exceptions import CRSError
import re

class CoordinateRequest(BaseModel):
    latitude: str
    longitude: str
    source_crs: str
    target_crs: str

app = FastAPI()

class SoniProj:
    @staticmethod
    def validate_crs(crs_code: str) -> bool:
        try:
            CRS.from_user_input("EPSG:" + str)
            return True
        except CRSError:
            return False
    
    @staticmethod
    def validate_latlon(lat: float, lon: float) -> bool:
        if not (-90.0 <= lat <= 90.0):
            return False
        if not (-180.0 <= lon <= 180.0):
            return False
        return True

    @staticmethod
    def hemisphere_from_latitude(lat: float) -> str:
        if lat > 0:
            return "N"
        elif lat < 0:
            return "S"
        else:
            return "E" #equator atau 0

    @staticmethod    
    def hemisphere_from_longitude(lon: float) -> str:
        if lon > 0:
            return "E"
        elif lon < 0:
            return "W"
        else:
            return "G" #greenwich atau 0
    
    @staticmethod
    def dms_to_decimal(dms: str) -> float:
        """
        Convert DMS string to decimal degrees.
        Example: 6°54'52.9"S
        """
        pattern = r"""(?P<deg>\d+)[°:\s]
                    (?P<min>\d+)[\'′:\s]
                    (?P<sec>\d+(\.\d+)?)[\"″]?
                    (?P<hem>[NSEW])"""
        match = re.match(pattern, dms.strip(), re.VERBOSE | re.IGNORECASE)

        if not match:
            raise ValueError("Invalid DMS format")

        deg = float(match.group("deg"))
        minute = float(match.group("min"))
        sec = float(match.group("sec"))
        hem = match.group("hem").upper()

        decimal = deg + minute / 60 + sec / 3600
        if hem in ("S", "W"):
            decimal *= -1

        return decimal

    @staticmethod
    def utm_to_latlon(x: float, y: float, zone: int, hemisphere: str):
        # Tentukan EPSG berdasarkan zona dan hemisphere
        epsg_code = 32700 + zone if hemisphere.upper() == 'S' else 32600 + zone
        
        # Buat transformer
        transformer = Transformer.from_crs(f"epsg:{epsg_code}", "epsg:4326", always_xy=True)
        
        # Transformasi
        lon, lat = transformer.transform(x, y)
        return lat, lon

    @staticmethod
    def geodesic_distance(lat1, lon1, lat2, lon2):
        g = Geod(ellps="WGS84")
        az12, az21, distance = g.inv(lon1, lat1, lon2, lat2)
        return distance, az12, az21

    @staticmethod
    def transform_coordinates_with_zone(
        lat: float,
        lon: float,
        source: int,
        dest: int,
        always_xy: bool = True
    ):
        """
        Transform coordinates between CRS and return UTM zone & hemisphere if applicable.

        Returns
        -------
        dict
            {
                "lat": float,
                "lon": float,
                "zone": int | None,
                "hemisphere": str | None,
                "source": str,
                "dest": str
            }
        """
        try:
            src = CRS.from_epsg(source or 4326)
            dst = CRS.from_epsg(dest or 32748)
            

            transformer = Transformer.from_crs(src, dst, always_xy=always_xy)
            x2, y2 = transformer.transform(lon, lat)
        
            zone = None
            hemisphere = None

            # Detect UTM CRS
            if dst.is_projected and dst.coordinate_operation:
                name = dst.coordinate_operation.name.lower()

                if "utm zone" in name:
                    # Example name: "UTM zone 49S"
                    parts = name.split("utm zone")[-1].strip()
                    zone = int(parts[:-1])
                    hemisphere = parts[-1].upper()

            return {
                "x": x2,
                "y": y2,
                "zone": zone,
                "hemisphere": hemisphere,
                "src_crs": src.to_string(),
                "dst_crs": dst.to_string(),
            }
        except Exception as e:
            # Menangkap error tak terduga → Internal Server Error
            raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

@app.get("/")
def read_root():
    return {"System Description": "Coordinate Conversion System"}

@app.get("/geodesic")
def get_geodesic(lat1: float = Query(...), lon1: float = Query(...),
                 lat2: float = Query(...), lon2: float = Query(...)):
    distance, az12, az21 = SoniProj.geodesic_distance(lat1, lon1, lat2, lon2)
    """
    Calculate geodesic distance and azimuth between two points on the Earth's surface.
    
    Parameters:
    - **lat1, lon1**: Latitude and longitude of the starting point (in degrees)
    - **lat2, lon2**: Latitude and longitude of the ending point (in degrees)
    
    Returns:
    - JSON containing starting point, ending point, distance (meters), 
      and azimuth from each point.
    """
    return {
        "point1": {"lat": lat1, "lon": lon1},
        "point2": {"lat": lat2, "lon": lon2},
        "distance_m": distance,
        "azimuth_point1_to_point2": az12,
        "azimuth_point2_to_point1": az21
    }

@app.get(
    "/transform",
    summary="Transform coordinates between CRS",
    description="Transforms coordinates from source CRS to destination CRS. "
                "If CRS is not provided, WGS84 (EPSG:4326) is used by default."
)

def transform_api(
    lat: float = Query(...),
    lon: float = Query(...),
    source: int = Query(...),
    dest: int = Query(...)
):
    # Validate range
    SoniProj.validate_latlon(lat, lon)

    return SoniProj.transform_coordinates_with_zone(lat, lon, source, dest)

@app.post("/convertdms")
def convert_coordinate(payload: CoordinateRequest):
    try:
        # Parse DMS → Decimal
        lat = SoniProj.dms_to_decimal(payload.latitude)
        lon = SoniProj.dms_to_decimal(payload.longitude)

        # Validate range
        SoniProj.validate_latlon(lat, lon)

        # Validate CRS
        source_crs = CRS.from_user_input(payload.source_crs)
        target_crs = CRS.from_user_input(payload.target_crs)

        # Transformer (always_xy=True → lon, lat)
        transformer = Transformer.from_crs(
            source_crs,
            target_crs,
            always_xy=True
        )

        x, y = transformer.transform(lon, lat)

        return {
            "input": {
                "latitude_dms": payload.latitude,
                "longitude_dms": payload.longitude,
                "latitude_dd": lat,
                "longitude_dd": lon
            },
            "source_crs": source_crs.to_string(),
            "target_crs": target_crs.to_string(),
            "result": {
                "x": x,
                "y": y
            }
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except CRSError as e:
        raise HTTPException(status_code=400, detail=f"Invalid CRS: {e}")