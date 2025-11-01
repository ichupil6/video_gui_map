# -*- coding: utf-8 -*-
from PySide6 import QtWidgets, QtGui, QtCore
from pathlib import Path
import csv

try:
    from osgeo import gdal, osr
    _HAS_GDAL = True
except Exception:
    _HAS_GDAL = False

try:
    from pyproj import CRS, Transformer
    _HAS_PYPROJ = True
except Exception:
    _HAS_PYPROJ = False

try:
    import mgrs
    _HAS_MGRS = True
except Exception:
    _HAS_MGRS = False

import cv2
import numpy as np
from geo_utils import GeoTransformer

def read_geotiff_corners_to_wgs84(path: Path):
    if not _HAS_GDAL:
        return None
    ds = gdal.Open(str(path))
    if ds is None:
        return None
    gt = ds.GetGeoTransform(can_return_null=True)
    w = ds.RasterXSize
    h = ds.RasterYSize
    def pix2geo(px, py):
        x = gt[0] + px*gt[1] + py*gt[2]
        y = gt[3] + px*gt[4] + py*gt[5]
        return x, y
    UL = pix2geo(0,0)
    UR = pix2geo(w,0)
    LR = pix2geo(w,h)
    LL = pix2geo(0,h)
    sr = osr.SpatialReference()
    if ds.GetProjection():
        sr.ImportFromWkt(ds.GetProjection())
    else:
        return None
    tgt = osr.SpatialReference(); tgt.ImportFromEPSG(4326)
    ct = osr.CoordinateTransformation(sr, tgt)
    def tr(pt):
        x,y,_ = ct.TransformPoint(pt[0], pt[1]); return (x,y)
    UL = tr(UL); UR = tr(UR); LR = tr(LR); LL = tr(LL)
    return (UL[0],UL[1], UR[0],UR[1], LR[0],LR[1], LL[0],LL[1])

def transform_coordinates(coords, from_crs, to_crs):
    """Перетворює координати між різними системами координат"""
    if not _HAS_PYPROJ:
        return coords
    try:
        transformer = Transformer.from_crs(from_crs, to_crs, always_xy=True)
        result = []
        for i in range(0, len(coords), 2):
            lon, lat = coords[i], coords[i+1]
            if from_crs.is_geographic:
                x, y = transformer.transform(lon, lat)
            else:
                x, y = transformer.transform(lon, lat)
            result.extend([x, y])
        return result
    except Exception as e:
        print(f"Помилка перетворення координат: {e}")
        return coords

class TileEditor(QtWidgets.QGroupBox):
    changed = QtCore.Signal()
    def __init__(self, map_dir:Path, title="Тайл"):
        super().__init__(title)
        self.map_dir = map_dir
        self.setCheckable(True); self.setChecked(True)
        lay = QtWidgets.QVBoxLayout(self)
        top = QtWidgets.QHBoxLayout()
        self.ed_img = QtWidgets.QLineEdit("")
        btn_img = QtWidgets.QPushButton("Обрати зображення")
        btn_img.clicked.connect(self.pick_img)
        
        # Розширений список систем координат
        self.cmb_crs = QtWidgets.QComboBox()
        
        # Отримуємо доступні системи координат
        self.available_crs = {}
        if _HAS_PYPROJ:
            self.available_crs = GeoTransformer.get_available_crs()
            
            # Додаємо MGRS, якщо доступно
            if _HAS_MGRS:
                self.available_crs[-1] = "MGRS (Military Grid Reference System)"
        
        # Заповнюємо комбобокс
        if self.available_crs:
            for epsg, name in self.available_crs.items():
                self.cmb_crs.addItem(name, epsg)
        else:
            self.cmb_crs.addItem("WGS84 (EPSG:4326)", 4326)
        
        self.cmb_crs.currentIndexChanged.connect(self.on_crs_changed)
        
        top.addWidget(QtWidgets.QLabel("Файл:"))
        top.addWidget(self.ed_img, 1)
        top.addWidget(btn_img)
        top.addWidget(QtWidgets.QLabel("CRS:"))
        top.addWidget(self.cmb_crs)
        lay.addLayout(top)
        
        self.view = QtWidgets.QGraphicsView()
        self.scene = QtWidgets.QGraphicsScene(self.view)
        self.view.setScene(self.scene)
        self.view.setMinimumHeight(260)
        lay.addWidget(self.view)
        
        grid = QtWidgets.QGridLayout()
        def mk(): s = QtWidgets.QDoubleSpinBox(); s.setDecimals(8); s.setRange(-1000000,1000000); s.setSingleStep(0.000001); return s
        self.ul_lon, self.ul_lat = mk(), mk()
        self.ur_lon, self.ur_lat = mk(), mk()
        self.lr_lon, self.lr_lat = mk(), mk()
        self.ll_lon, self.ll_lat = mk(), mk()
        
        # Додаємо поля для MGRS
        self.mgrs_fields = []
        if _HAS_MGRS:
            self.mgrs_ul = QtWidgets.QLineEdit()
            self.mgrs_ur = QtWidgets.QLineEdit()
            self.mgrs_lr = QtWidgets.QLineEdit()
            self.mgrs_ll = QtWidgets.QLineEdit()
            self.mgrs_fields = [self.mgrs_ul, self.mgrs_ur, self.mgrs_lr, self.mgrs_ll]
            
            # Приховуємо поля MGRS за замовчуванням
            for field in self.mgrs_fields:
                field.setVisible(False)
        
        # Лейбли для координат, які будуть змінюватись залежно від CRS
        self.lbl_x = QtWidgets.QLabel("Lon")
        self.lbl_y = QtWidgets.QLabel("Lat")
        
        grid.addWidget(QtWidgets.QLabel("UL"), 0,0)
        grid.addWidget(self.lbl_x, 0,1)
        grid.addWidget(self.ul_lon, 0,2)
        grid.addWidget(self.lbl_y, 0,3)
        grid.addWidget(self.ul_lat, 0,4)
        if _HAS_MGRS:
            grid.addWidget(self.mgrs_ul, 0,5)
        
        grid.addWidget(QtWidgets.QLabel("UR"), 1,0)
        grid.addWidget(self.ur_lon, 1,2)
        grid.addWidget(self.ur_lat, 1,4)
        if _HAS_MGRS:
            grid.addWidget(self.mgrs_ur, 1,5)
        
        grid.addWidget(QtWidgets.QLabel("LR"), 2,0)
        grid.addWidget(self.lr_lon, 2,2)
        grid.addWidget(self.lr_lat, 2,4)
        if _HAS_MGRS:
            grid.addWidget(self.mgrs_lr, 2,5)
        
        grid.addWidget(QtWidgets.QLabel("LL"), 3,0)
        grid.addWidget(self.ll_lon, 3,2)
        grid.addWidget(self.ll_lat, 3,4)
        if _HAS_MGRS:
            grid.addWidget(self.mgrs_ll, 3,5)
        
        lay.addLayout(grid)
        
        hb = QtWidgets.QHBoxLayout()
        self.btn_auto = QtWidgets.QPushButton("🛰️ Авто з GeoTIFF")
        self.btn_auto.clicked.connect(self.auto_from_geotiff)
        self.btn_refresh = QtWidgets.QPushButton("🔁 Оновити прев'ю")
        self.btn_refresh.clicked.connect(self.update_preview)
        
        # Кнопка для визначення UTM зони
        self.btn_auto_utm = QtWidgets.QPushButton("🌐 Авто UTM зона")
        self.btn_auto_utm.clicked.connect(self.auto_detect_utm)
        
        hb.addWidget(self.btn_auto)
        hb.addWidget(self.btn_auto_utm)
        hb.addWidget(self.btn_refresh)
        lay.addLayout(hb)
        
        for w in (self.ul_lon,self.ul_lat,self.ur_lon,self.ur_lat,self.lr_lon,self.lr_lat,self.ll_lon,self.ll_lat):
            w.valueChanged.connect(self.update_preview)
        
        # Додаємо обробники подій для полів MGRS
        if _HAS_MGRS:
            for field in self.mgrs_fields:
                field.editingFinished.connect(self.on_mgrs_edited)
        
        self.pixmap_item = None
        self.corner_items = []
        self._image = None
        
        # Зберігаємо оригінальні WGS84 координати
        self._original_coords = None
        self._current_crs = 4326  # WGS84 за замовчуванням
    
    def pick_img(self):
        f,_ = QtWidgets.QFileDialog.getOpenFileName(self, "Обрати зображення", str(self.map_dir), "Images (*.png *.jpg *.jpeg *.tif *.tiff)")
        if f:
            p = Path(f)
            try:
                rel = p.relative_to(self.map_dir)
                self.ed_img.setText(str(rel).replace("\\","/"))
            except Exception:
                self.ed_img.setText(str(p))
            self.load_image_preview()
            self.update_preview()
    
    def load_image_preview(self):
        path = Path(self.map_dir / self.ed_img.text())
        if not path.exists():
            path = Path(self.ed_img.text())
        img = None
        try:
            img = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if img is None or img.size == 0:
                raise ValueError("empty")
            h, w = img.shape[:2]
            if h*w > 10000*10000:
                raise MemoryError("too big for cv2")
        except Exception:
            if _HAS_GDAL:
                ds = gdal.Open(str(path))
                if ds:
                    arr = ds.ReadAsArray()
                    if arr is not None:
                        if arr.ndim == 3:
                            if arr.shape[0] in (3,4):
                                arr = np.transpose(arr[:3, :, :], (1,2,0))
                            else:
                                arr = np.transpose(arr, (1,2,0))
                        else:
                            arr = np.repeat(arr[:, :, None], 3, axis=2)
                        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        if img is None:
            QtWidgets.QMessageBox.warning(self, "Помилка", "Не вдалося завантажити зображення.")
            return
        self._image = img
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        qimg = QtGui.QImage(rgb.data, w, h, 3*w, QtGui.QImage.Format_RGB888)
        pix = QtGui.QPixmap.fromImage(qimg)
        self.scene.clear()
        self.pixmap_item = self.scene.addPixmap(pix)
        self.scene.setSceneRect(0,0,w,h)
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)
    
    def update_preview(self):
        if self._image is None:
            return
        for it in getattr(self, "corner_items", []):
            self.scene.removeItem(it)
        self.corner_items = []
        w = int(self.scene.sceneRect().width())
        h = int(self.scene.sceneRect().height())
        corners = [("UL", 10, 10, self.ul_lon.value(), self.ul_lat.value()),
                   ("UR", w-150, 10, self.ur_lon.value(), self.ur_lat.value()),
                   ("LR", w-150, h-30, self.lr_lon.value(), self.lr_lat.value()),
                   ("LL", 10, h-30, self.ll_lon.value(), self.ll_lat.value())]
        for name, x, y, lon, lat in corners:
            it = self.scene.addText(f"{name}: {lon:.6f}, {lat:.6f}")
            it.setDefaultTextColor(QtGui.QColor(0,255,0))
            it.setPos(x, y)
            self.corner_items.append(it)
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)
        
        # Зберігаємо оригінальні координати при першому оновленні або якщо CRS = WGS84
        if self._original_coords is None or self._current_crs == 4326:
            self._original_coords = [
                self.ul_lon.value(), self.ul_lat.value(),
                self.ur_lon.value(), self.ur_lat.value(),
                self.lr_lon.value(), self.lr_lat.value(),
                self.ll_lon.value(), self.ll_lat.value()
            ]
            
            # Якщо MGRS доступний, оновлюємо поля MGRS
            if _HAS_MGRS and self._current_crs == 4326:
                self.update_mgrs_fields()
    
    def auto_from_geotiff(self):
        if not _HAS_GDAL:
            QtWidgets.QMessageBox.warning(self, "GDAL", "GDAL недоступний.")
            return
        path = Path(self.map_dir / self.ed_img.text())
        if not path.exists():
            path = Path(self.ed_img.text())
        if not path.exists():
            QtWidgets.QMessageBox.warning(self, "Файл", "Файл не знайдено.")
            return
        corners = read_geotiff_corners_to_wgs84(path)
        if corners is None:
            QtWidgets.QMessageBox.warning(self, "GeoTIFF", "Не вдалося прочитати геоприв'язку.")
            return
        (ul_lon,ul_lat, ur_lon,ur_lat, lr_lon,lr_lat, ll_lon,ll_lat) = corners
        
        # Встановлюємо WGS84 координати
        self.set_crs_index(4326)  # WGS84
        self._current_crs = 4326
        
        self.ul_lon.setValue(ul_lon); self.ul_lat.setValue(ul_lat)
        self.ur_lon.setValue(ur_lon); self.ur_lat.setValue(ur_lat)
        self.lr_lon.setValue(lr_lon); self.lr_lat.setValue(lr_lat)
        self.ll_lon.setValue(ll_lon); self.ll_lat.setValue(ll_lat)
        
        # Зберігаємо оригінальні WGS84 координати
        self._original_coords = [ul_lon, ul_lat, ur_lon, ur_lat, lr_lon, lr_lat, ll_lon, ll_lat]
        
        # Оновлюємо MGRS поля, якщо доступно
        if _HAS_MGRS:
            self.update_mgrs_fields()
        
        self.update_preview()
    
    def auto_detect_utm(self):
        """Автоматично визначає UTM зону на основі поточних координат і перемикається на неї"""
        if not _HAS_PYPROJ or self._original_coords is None:
            return
        
        # Обчислюємо центр області
        center_lon = sum([self._original_coords[0], self._original_coords[2],
                          self._original_coords[4], self._original_coords[6]]) / 4
        center_lat = sum([self._original_coords[1], self._original_coords[3],
                          self._original_coords[5], self._original_coords[7]]) / 4
        
        # Визначаємо EPSG код для UTM зони
        utm_epsg = GeoTransformer.get_utm_epsg(center_lon, center_lat)
        
        # Знаходимо відповідний індекс у комбобоксі
        self.set_crs_index(utm_epsg)
    
    def set_crs_index(self, epsg_code):
        """Встановлює індекс комбобокса за кодом EPSG"""
        index = self.cmb_crs.findData(epsg_code)
        if index >= 0:
            self.cmb_crs.setCurrentIndex(index)
    
    def update_mgrs_fields(self):
        """Оновлює поля MGRS на основі поточних WGS84 координат"""
        if not _HAS_MGRS or self._original_coords is None:
            return
        
        try:
            converter = mgrs.MGRS()
            
            # Перетворюємо кожну точку в MGRS
            self.mgrs_ul.setText(converter.toMGRS(self._original_coords[1], self._original_coords[0], 5))
            self.mgrs_ur.setText(converter.toMGRS(self._original_coords[3], self._original_coords[2], 5))
            self.mgrs_lr.setText(converter.toMGRS(self._original_coords[5], self._original_coords[4], 5))
            self.mgrs_ll.setText(converter.toMGRS(self._original_coords[7], self._original_coords[6], 5))
        except Exception as e:
            print(f"Помилка перетворення в MGRS: {e}")
    
    def on_mgrs_edited(self):
        """Обробляє зміну MGRS координат"""
        if not _HAS_MGRS or self._current_crs != -1:  # -1 це код для MGRS
            return
        
        try:
            converter = mgrs.MGRS()
            
            # Отримуємо WGS84 координати з MGRS
            ul_lat, ul_lon = converter.toLatLon(self.mgrs_ul.text())
            ur_lat, ur_lon = converter.toLatLon(self.mgrs_ur.text())
            lr_lat, lr_lon = converter.toLatLon(self.mgrs_lr.text())
            ll_lat, ll_lon = converter.toLatLon(self.mgrs_ll.text())
            
            # Оновлюємо оригінальні WGS84 координати
            self._original_coords = [ul_lon, ul_lat, ur_lon, ur_lat, lr_lon, lr_lat, ll_lon, ll_lat]
            
            # Встановлюємо значення в поля (вони будуть відображатись як MGRS)
            self.ul_lon.setValue(ul_lon); self.ul_lat.setValue(ul_lat)
            self.ur_lon.setValue(ur_lon); self.ur_lat.setValue(ur_lat)
            self.lr_lon.setValue(lr_lon); self.lr_lat.setValue(lr_lat)
            self.ll_lon.setValue(ll_lon); self.ll_lat.setValue(ll_lat)
            
            self.update_preview()
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Помилка MGRS", f"Неправильний формат MGRS: {e}")
    
    def on_crs_changed(self, index):
        if not _HAS_PYPROJ or self._original_coords is None:
            return
        
        # Отримуємо код EPSG вибраної CRS
        target_crs = self.cmb_crs.itemData(index)
        
        # Оновлюємо підписи полів
        if target_crs == 4326:  # WGS84
            self.lbl_x.setText("Lon")
            self.lbl_y.setText("Lat")
        elif target_crs == -1:  # MGRS
            self.lbl_x.setText("MGRS")
            self.lbl_y.setText("")
        else:  # Проекційні системи
            self.lbl_x.setText("X")
            self.lbl_y.setText("Y")
        
        # Показуємо/приховуємо поля MGRS
        if _HAS_MGRS:
            show_mgrs = (target_crs == -1)
            for field in self.mgrs_fields:
                field.setVisible(show_mgrs)
            
            # Якщо переключаємось на MGRS, оновлюємо поля MGRS
            if target_crs == -1:
                self.update_mgrs_fields()
        
        # Якщо повертаємось до WGS84
        if target_crs == 4326:
            self._current_crs = 4326
            # Відновлюємо оригінальні WGS84 координати
            coords = self._original_coords
            self.ul_lon.setValue(coords[0]); self.ul_lat.setValue(coords[1])
            self.ur_lon.setValue(coords[2]); self.ur_lat.setValue(coords[3])
            self.lr_lon.setValue(coords[4]); self.lr_lat.setValue(coords[5])
            self.ll_lon.setValue(coords[6]); self.ll_lat.setValue(coords[7])
            return
        
        # Якщо поточна CRS така ж як і вибрана, нічого не робимо
        if target_crs == self._current_crs:
            return
        
        # Для MGRS обробка відбувається окремо
        if target_crs == -1:
            self._current_crs = -1
            return
        
        # Перетворюємо координати з WGS84 до нової CRS
        try:
            from_crs = CRS.from_epsg(4326)
            to_crs = CRS.from_epsg(target_crs)
            transformer = Transformer.from_crs(from_crs, to_crs, always_xy=True)
            
            # Перетворюємо кожну точку
            ul_x, ul_y = transformer.transform(self._original_coords[0], self._original_coords[1])
            ur_x, ur_y = transformer.transform(self._original_coords[2], self._original_coords[3])
            lr_x, lr_y = transformer.transform(self._original_coords[4], self._original_coords[5])
            ll_x, ll_y = transformer.transform(self._original_coords[6], self._original_coords[7])
            
            # Оновлюємо поля
            self.ul_lon.setValue(ul_x); self.ul_lat.setValue(ul_y)
            self.ur_lon.setValue(ur_x); self.ur_lat.setValue(ur_y)
            self.lr_lon.setValue(lr_x); self.lr_lat.setValue(lr_y)
            self.ll_lon.setValue(ll_x); self.ll_lat.setValue(ll_y)
            
            # Зберігаємо поточну CRS
            self._current_crs = target_crs
        
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Помилка перетворення", f"Не вдалося перетворити координати: {e}")
            # Повертаємось до WGS84
            self.set_crs_index(4326)
    
    def to_csv_row(self):
        # Завжди зберігаємо в CSV координати в WGS84
        if self._original_coords is not None:
            return [
                self.ed_img.text().strip(),
                f"{self._original_coords[0]:.8f}", f"{self._original_coords[1]:.8f}",
                f"{self._original_coords[2]:.8f}", f"{self._original_coords[3]:.8f}",
                f"{self._original_coords[4]:.8f}", f"{self._original_coords[5]:.8f}",
                f"{self._original_coords[6]:.8f}", f"{self._original_coords[7]:.8f}",
            ]
        else:
            # Якщо немає оригінальних координат, використовуємо поточні значення
            # (це може бути не в WGS84, але краще ніж нічого)
            return [
                self.ed_img.text().strip(),
                f"{self.ul_lon.value():.8f}", f"{self.ul_lat.value():.8f}",
                f"{self.ur_lon.value():.8f}", f"{self.ur_lat.value():.8f}",
                f"{self.lr_lon.value():.8f}", f"{self.lr_lat.value():.8f}",
                f"{self.ll_lon.value():.8f}", f"{self.ll_lat.value():.8f}",
            ]

class MapCsvDialogPro(QtWidgets.QDialog):
    def __init__(self, parent=None, map_dir:Path=Path(".")):
        super().__init__(parent)
        self.setWindowTitle("Створити map.csv (PRO)")
        self.map_dir = map_dir
        self.resize(800, 700)
        
        lay = QtWidgets.QVBoxLayout(self)
        self.editors_area = QtWidgets.QVBoxLayout()
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        wrap = QtWidgets.QWidget(); wrap.setLayout(self.editors_area)
        self.scroll.setWidget(wrap)
        lay.addWidget(self.scroll)
        
        btn_add = QtWidgets.QPushButton("➕ Додати тайл")
        btn_add.clicked.connect(self.add_editor)
        lay.addWidget(btn_add)
        
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save|QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.on_save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        
        self.add_editor()
    
    def add_editor(self):
        ed = TileEditor(self.map_dir, title=f"Тайл #{len(self.findChildren(TileEditor))+1}")
        self.editors_area.addWidget(ed)
    
    def on_save(self):
        out = Path(self.map_dir) / "map.csv"
        rows = []
        for ed in self.findChildren(TileEditor):
            if not ed.isChecked(): continue
            row = ed.to_csv_row()
            if not row[0]: continue
            rows.append(row)
        if not rows:
            QtWidgets.QMessageBox.warning(self, "Порожньо", "Немає даних для збереження."); return
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tile_path","ul_lon","ul_lat","ur_lon","ur_lat","lr_lon","lr_lat","ll_lon","ll_lat"])
            for r in rows: w.writerow(r)
        QtWidgets.QMessageBox.information(self, "Готово", f"Збережено {out}")
        self.accept()