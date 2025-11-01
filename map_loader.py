# -*- coding: utf-8 -*-
from dataclasses import dataclass
from pathlib import Path
from typing import List
import csv
import cv2
import numpy as np
try:
    from osgeo import gdal
    _HAS_GDAL = True
except Exception:
    _HAS_GDAL = False

@dataclass
class Tile:
    rel_path: str
    path: Path
    img: np.ndarray
    w: int
    h: int
    UL: tuple
    UR: tuple
    LR: tuple
    LL: tuple
    name: str

    def pixel_to_lonlat_h(self):
        src = np.float32([[0,0],[self.w,0],[self.w,self.h],[0,self.h]])
        dst = np.float32([self.UL, self.UR, self.LR, self.LL])
        H, _ = cv2.findHomography(src, dst, 0)
        return H

    def pixel_polygon_to_lonlat(self, poly_xy):
        H = self.pixel_to_lonlat_h()
        pts = cv2.perspectiveTransform(poly_xy.reshape(-1,1,2).astype(np.float32), H).reshape(-1,2)
        lon = float(pts[:,0].mean()); lat = float(pts[:,1].mean())
        return lon, lat

def _read_image_any(p:Path):
    img = None
    try:
        img = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            raise ValueError("empty")
        h, w = img.shape[:2]
        if h*w > 10000*10000:
            raise MemoryError("too big for cv2")
        return img
    except Exception:
        if not _HAS_GDAL:
            return img
        ds = gdal.Open(str(p))
        if ds is None:
            return None
        arr = ds.ReadAsArray()
        if arr is None:
            return None
        if arr.ndim == 3:
            if arr.shape[0] in (3,4):
                arr = np.transpose(arr[:3, :, :], (1,2,0))
            else:
                arr = np.transpose(arr, (1,2,0))
        else:
            arr = np.repeat(arr[:, :, None], 3, axis=2)
        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        return img

def load_map_tiles(csv_path: Path) -> List[Tile]:
    tiles: List[Tile] = []
    base = csv_path.parent
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f); header = next(reader, None)
        for row in reader:
            if not row or row[0].startswith("#"): continue
            (rel_path, ul_lon, ul_lat, ur_lon, ur_lat, lr_lon, lr_lat, ll_lon, ll_lat) = row[:9]
            p = (base / rel_path).resolve()
            img = _read_image_any(p)
            if img is None: continue
            h, w = img.shape[:2]
            tiles.append(Tile(
                rel_path=rel_path, path=p, img=img, w=w, h=h,
                UL=(float(ul_lon), float(ul_lat)),
                UR=(float(ur_lon), float(ur_lat)),
                LR=(float(lr_lon), float(lr_lat)),
                LL=(float(ll_lon), float(ll_lat)),
                name=Path(rel_path).stem
            ))
    return tiles
