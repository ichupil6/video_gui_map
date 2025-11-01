# -*- coding: utf-8 -*-
try:
    from pyproj import CRS, Transformer
    
    _PYPROJ = True
except Exception:
    _PYPROJ = False

try:
    import mgrs
    
    _HAS_MGRS = True
except Exception:
    _HAS_MGRS = False


class GeoTransformer:
    """Клас для перетворення між різними системами координат."""
    
    # Словник підтримуваних систем координат з їх описами
    SUPPORTED_CRS = {
        4326: "WGS84 (lat/lon)",
        3857: "Web Mercator (метри)",
        32636: "UTM 36N (метри)",  # Приклад UTM зони для України
    }
    
    def __init__(self, epsg: int = 4326):
        """
        Ініціалізація трансформатора координат.

        Args:
            epsg: Код EPSG цільової системи координат (за замовчуванням WGS84)
        """
        self.available = _PYPROJ
        self.mgrs_available = _HAS_MGRS
        
        if _HAS_MGRS:
            self.mgrs_converter = mgrs.MGRS()
        
        if _PYPROJ:
            self.crs_wgs84 = CRS.from_epsg(4326)  # WGS84
            self.target_epsg = epsg
            
            try:
                self.crs_target = CRS.from_epsg(epsg)
                self.t_to_target = Transformer.from_crs(self.crs_wgs84, self.crs_target, always_xy=True)
                self.t_from_target = Transformer.from_crs(self.crs_target, self.crs_wgs84, always_xy=True)
            except Exception:
                self.available = False
        else:
            self.t_to_target = None
            self.t_from_target = None
    
    def lonlat_to_xy(self, lon, lat):
        """
        Перетворює координати з WGS84 (lon/lat) у цільову систему координат.

        Args:
            lon: Довгота в WGS84
            lat: Широта в WGS84

        Returns:
            Кортеж (X, Y) у цільовій системі координат або порожні рядки, якщо перетворення недоступне
        """
        if not self.available:
            return "", ""
        try:
            X, Y = self.t_to_target.transform(lon, lat)
            return f"{X:.3f}", f"{Y:.3f}"
        except Exception:
            return "", ""
    
    def xy_to_lonlat(self, x, y):
        """
        Перетворює координати з цільової системи координат у WGS84 (lon/lat).

        Args:
            x: X-координата в цільовій системі
            y: Y-координата в цільовій системі

        Returns:
            Кортеж (lon, lat) у WGS84 або None, якщо перетворення недоступне
        """
        if not self.available:
            return None
        try:
            lon, lat = self.t_from_target.transform(x, y)
            return lon, lat
        except Exception:
            return None
    
    def lonlat_to_mgrs(self, lon, lat, precision=5):
        """
        Перетворює координати з WGS84 (lon/lat) у MGRS.

        Args:
            lon: Довгота в WGS84
            lat: Широта в WGS84
            precision: Точність MGRS (1-5)

        Returns:
            Рядок MGRS або порожній рядок, якщо перетворення недоступне
        """
        if not self.mgrs_available:
            return ""
        try:
            mgrs_str = self.mgrs_converter.toMGRS(lat, lon, precision)
            return mgrs_str
        except Exception:
            return ""
    
    def mgrs_to_lonlat(self, mgrs_str):
        """
        Перетворює координати з MGRS у WGS84 (lon/lat).

        Args:
            mgrs_str: Рядок MGRS

        Returns:
            Кортеж (lon, lat) у WGS84 або None, якщо перетворення недоступне
        """
        if not self.mgrs_available:
            return None
        try:
            lat, lon = self.mgrs_converter.toLatLon(mgrs_str)
            return lon, lat
        except Exception:
            return None
    
    @staticmethod
    def get_utm_zone_from_lon(lon):
        """
        Визначає номер зони UTM на основі довготи.

        Args:
            lon: Довгота в WGS84

        Returns:
            Номер зони UTM (1-60)
        """
        return int((lon + 180) / 6) + 1
    
    @staticmethod
    def get_utm_epsg(lon, lat):
        """
        Визначає код EPSG для UTM зони на основі координат.

        Args:
            lon: Довгота в WGS84
            lat: Широта в WGS84

        Returns:
            Код EPSG для відповідної UTM зони
        """
        zone = GeoTransformer.get_utm_zone_from_lon(lon)
        if lat >= 0:
            return 32600 + zone  # Північна півкуля
        else:
            return 32700 + zone  # Південна півкуля
    
    @staticmethod
    def get_available_crs():
        """
        Повертає список доступних систем координат.

        Returns:
            Словник {epsg_код: опис} доступних систем координат
        """
        if not _PYPROJ:
            return {}
        
        result = {
            4326: "WGS84 (lat/lon)",
            3857: "Web Mercator (метри)",
        }
        
        # Додаємо UTM зони для України (приблизно 35-37)
        for zone in range(35, 38):
            result[32600 + zone] = f"UTM {zone}N (метри)"
        
        return result