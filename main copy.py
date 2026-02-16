from typing import Union
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Query
from pyproj import Proj, Transformer, Geod, CRS

app = FastAPI()

class SoniProj:
    @staticmethod
    def get_utm_zone(lat, lon):
        # Hitung nomor zona (1-60)
        zone_number = int((lon + 180) / 6) + 1
        
        # Tentukan hemisphere
        hemisphere = 'S' if lat < 0 else 'N'
        
        # Tentukan EPSG code
        # Northern Hemisphere: EPSG = 326 + zone
        # Southern Hemisphere: EPSG = 327 + zone
        epsg_code = 32700 + zone_number if hemisphere == 'S' else 32600 + zone_number
        
        return zone_number, hemisphere, epsg_code
    
    @staticmethod
    def geo_to_utm(lat, lon):
        try:
            zone, hemi, epsg = SoniProj.get_utm_zone(lat, lon)
            transformer = Transformer.from_crs("epsg:4326", f"epsg:{epsg}", always_xy=True)
            x, y = transformer.transform(lon, lat,)
            return x, y, zone, hemi
        except Exception as e:
            # Menangkap error tak terduga → Internal Server Error
            raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid number: Lat->'{lat}' Long->'{lon}'")
    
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
    
    from pyproj import CRS, Transformer

def transform_coordinates_with_zone(
    x: float,
    y: float,
    src_crs=None,
    dst_crs=None,
    always_xy: bool = True
):
    """
    Transform coordinates between CRS and return UTM zone & hemisphere if applicable.

    Returns
    -------
    dict
        {
            "x": float,
            "y": float,
            "zone": int | None,
            "hemisphere": str | None,
            "src_crs": str,
            "dst_crs": str
        }
    """
    src = CRS.from_user_input(src_crs or 4326)
    dst = CRS.from_user_input(dst_crs or 4326)

    transformer = Transformer.from_crs(src, dst, always_xy=always_xy)
    x2, y2 = transformer.transform(x, y)

    zone = None
    hemisphere = None

    # Detect UTM CRS
    if dst.is_projected and dst.coordinate_operation:
        name = dst.coordinate_operation.name.lower()

        if "utm zone" in name:
            # Example name: "UTM zone 49S"
            parts = name.split("utm zone")[-1].strip()
            zone = int(parts[:-1])
            hemisphere = "north" if parts[-1].upper() == "N" else "south"

    return {
        "x": x2,
        "y": y2,
        "zone": zone,
        "hemisphere": hemisphere,
        "src_crs": src.to_string(),
        "dst_crs": dst.to_string()
    }


@app.get("/")
def read_root():
    return {"System Description": "Coordinate Conversion System"}

@app.get("/geotoutm")
def convert_geo_to_utm(lat: Union[float, None] = None, lon: Union[float, None] = None):
    """
            Convert geographic coordinates (latitude, longitude) to UTM.
            Returns:
            - X/Y (Easting/Northing)
            - UTM zone
            - Hemisphere
        """
    x, y, zone, hemi = SoniProj.geo_to_utm(lat, lon)
    return {"X":x, "Y": y, "ZONE": zone, "HEMI": hemi}

@app.get("/utmtogeo")
def convert_utm_to_latlon(x: float, y: float, zone: int, hemisphere: str, src_crs: str | None = Query(None, description="Source CRS (default: EPSG:4326)"),
    dst_crs: str | None = Query(None, description="Target CRS (default: EPSG:4326)")):
    """
            Convert geographic coordinates (latitude, longitude) to UTM.
            Returns:
            - lat and lon
        """
    lat, lon = SoniProj.utm_to_latlon(x, y, zone, hemisphere)
    return {"lat": lat, "lon": lon}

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