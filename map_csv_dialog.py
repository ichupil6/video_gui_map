# -*- coding: utf-8 -*-
from PySide6 import QtWidgets
from pathlib import Path
import csv

class MapCsvDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, map_dir:Path=Path(".")):
        super().__init__(parent)
        self.setWindowTitle("Створити map.csv вручну")
        self.map_dir = map_dir
        self.resize(520, 360)

        form = QtWidgets.QFormLayout(self)
        self.ed_img = QtWidgets.QLineEdit("")
        btn_img = QtWidgets.QPushButton("Обрати зображення")
        btn_img.clicked.connect(self.pick_img)
        h = QtWidgets.QHBoxLayout()
        h.addWidget(self.ed_img); h.addWidget(btn_img)
        form.addRow("Файл карти:", h)

        self.ed_ul_lon = QtWidgets.QDoubleSpinBox(); self.ed_ul_lon.setRange(-180,180); self.ed_ul_lon.setDecimals(8)
        self.ed_ul_lat = QtWidgets.QDoubleSpinBox(); self.ed_ul_lat.setRange(-90,90);  self.ed_ul_lat.setDecimals(8)
        self.ed_ur_lon = QtWidgets.QDoubleSpinBox(); self.ed_ur_lon.setRange(-180,180); self.ed_ur_lon.setDecimals(8)
        self.ed_ur_lat = QtWidgets.QDoubleSpinBox(); self.ed_ur_lat.setRange(-90,90);  self.ed_ur_lat.setDecimals(8)
        self.ed_lr_lon = QtWidgets.QDoubleSpinBox(); self.ed_lr_lon.setRange(-180,180); self.ed_lr_lon.setDecimals(8)
        self.ed_lr_lat = QtWidgets.QDoubleSpinBox(); self.ed_lr_lat.setRange(-90,90);  self.ed_lr_lat.setDecimals(8)
        self.ed_ll_lon = QtWidgets.QDoubleSpinBox(); self.ed_ll_lon.setRange(-180,180); self.ed_ll_lon.setDecimals(8)
        self.ed_ll_lat = QtWidgets.QDoubleSpinBox(); self.ed_ll_lat.setRange(-90,90);  self.ed_ll_lat.setDecimals(8)

        def row(lbl,a,b):
            box = QtWidgets.QHBoxLayout()
            box.addWidget(a); box.addWidget(b)
            form.addRow(lbl, box)

        row("UL (lon, lat):", self.ed_ul_lon, self.ed_ul_lat)
        row("UR (lon, lat):", self.ed_ur_lon, self.ed_ur_lat)
        row("LR (lon, lat):", self.ed_lr_lon, self.ed_lr_lat)
        row("LL (lon, lat):", self.ed_ll_lon, self.ed_ll_lat)

        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save|QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.save_csv)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def pick_img(self):
        f,_ = QtWidgets.QFileDialog.getOpenFileName(self, "Обрати зображення карти", str(self.map_dir), "Images (*.png *.jpg *.jpeg *.tif *.tiff)")
        if f:
            # store relative path if possible
            p = Path(f)
            try:
                rel = p.relative_to(self.map_dir)
                self.ed_img.setText(str(rel).replace("\\","/"))
            except Exception:
                self.ed_img.setText(str(p))

    def save_csv(self):
        img = self.ed_img.text().strip()
        if not img:
            QtWidgets.QMessageBox.warning(self, "Помилка", "Оберіть файл карти.")
            return
        out = Path(self.map_dir) / "map.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tile_path","ul_lon","ul_lat","ur_lon","ur_lat","lr_lon","lr_lat","ll_lon","ll_lat"])
            w.writerow([img,
                        f"{self.ed_ul_lon.value():.8f}", f"{self.ed_ul_lat.value():.8f}",
                        f"{self.ed_ur_lon.value():.8f}", f"{self.ed_ur_lat.value():.8f}",
                        f"{self.ed_lr_lon.value():.8f}", f"{self.ed_lr_lat.value():.8f}",
                        f"{self.ed_ll_lon.value():.8f}", f"{self.ed_ll_lat.value():.8f}"])
        QtWidgets.QMessageBox.information(self, "Готово", f"Створено {out}")
        self.accept()
