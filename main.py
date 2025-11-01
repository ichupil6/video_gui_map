# -*- coding: utf-8 -*-
import sys, csv, traceback, time, json, configparser
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from PySide6 import QtWidgets, QtGui, QtCore
from PySide6.QtWidgets import QFileDialog

import numpy as np
import cv2

from map_loader import load_map_tiles
from matcher import process_frame_against_tiles
from geo_utils import GeoTransformer
from map_csv_dialog_pro import MapCsvDialogPro

# Імпортуємо адаптивну конфігурацію
try:
    from adaptive_config import AdaptiveConfig
    
    HAS_ADAPTIVE_CONFIG = True
except ImportError:
    AdaptiveConfig = None
    HAS_ADAPTIVE_CONFIG = False

# Імпортуємо нові модулі
try:
    from map_visualizer import visualize_results_on_map
except ImportError:
    visualize_results_on_map = None

try:
    from map_editor_tools import MapEditToolsDialog
except ImportError:
    MapEditToolsDialog = None


@dataclass
class AppConfig:
    map_dir: Path
    query_dir: Path
    output_dir: Path
    config_path: Path
    target_crs: int = 4326
    adaptive_config: Optional['AdaptiveConfig'] = None


class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Налаштування програми")
        self.resize(600, 500)
        
        layout = QtWidgets.QVBoxLayout(self)
        
        tabs = QtWidgets.QTabWidget()
        
        # Вкладка "Загальні"
        general_tab = QtWidgets.QWidget()
        general_layout = QtWidgets.QFormLayout(general_tab)
        
        self.default_map_dir = QtWidgets.QLineEdit()
        btn_map_dir = QtWidgets.QPushButton("Обрати...")
        map_dir_layout = QtWidgets.QHBoxLayout()
        map_dir_layout.addWidget(self.default_map_dir)
        map_dir_layout.addWidget(btn_map_dir)
        btn_map_dir.clicked.connect(lambda: self._pick_dir(self.default_map_dir))
        
        self.default_query_dir = QtWidgets.QLineEdit()
        btn_query_dir = QtWidgets.QPushButton("Обрати...")
        query_dir_layout = QtWidgets.QHBoxLayout()
        query_dir_layout.addWidget(self.default_query_dir)
        query_dir_layout.addWidget(btn_query_dir)
        btn_query_dir.clicked.connect(lambda: self._pick_dir(self.default_query_dir))
        
        self.default_output_dir = QtWidgets.QLineEdit()
        btn_output_dir = QtWidgets.QPushButton("Обрати...")
        output_dir_layout = QtWidgets.QHBoxLayout()
        output_dir_layout.addWidget(self.default_output_dir)
        output_dir_layout.addWidget(btn_output_dir)
        btn_output_dir.clicked.connect(lambda: self._pick_dir(self.default_output_dir))
        
        self.use_dark_theme = QtWidgets.QCheckBox("Використовувати темну тему за замовчуванням")
        self.auto_save_logs = QtWidgets.QCheckBox("Автоматично зберігати логи сесії")
        
        general_layout.addRow("Каталог карт за замовчуванням:", map_dir_layout)
        general_layout.addRow("Каталог кадрів за замовчуванням:", query_dir_layout)
        general_layout.addRow("Каталог результатів за замовчуванням:", output_dir_layout)
        general_layout.addRow("", self.use_dark_theme)
        general_layout.addRow("", self.auto_save_logs)
        
        # Вкладка "Відео"
        video_tab = QtWidgets.QWidget()
        video_layout = QtWidgets.QFormLayout(video_tab)
        
        self.default_frame_scale = QtWidgets.QDoubleSpinBox()
        self.default_frame_scale.setRange(0.1, 2.0)
        self.default_frame_scale.setSingleStep(0.1)
        self.default_frame_scale.setValue(1.0)
        
        self.default_frame_interval = QtWidgets.QDoubleSpinBox()
        self.default_frame_interval.setRange(0.1, 10.0)
        self.default_frame_interval.setSingleStep(0.1)
        self.default_frame_interval.setValue(0.5)
        self.default_frame_interval.setSuffix(" с")
        
        video_layout.addRow("Масштаб кадрів за замовчуванням:", self.default_frame_scale)
        video_layout.addRow("Інтервал між кадрами за замовчуванням:", self.default_frame_interval)
        
        # Вкладка "Обробка"
        processing_tab = QtWidgets.QWidget()
        processing_layout = QtWidgets.QFormLayout(processing_tab)
        
        self.max_keypoints = QtWidgets.QSpinBox()
        self.max_keypoints.setRange(1000, 10000)
        self.max_keypoints.setSingleStep(500)
        self.max_keypoints.setValue(4000)
        
        self.ratio_test = QtWidgets.QDoubleSpinBox()
        self.ratio_test.setRange(0.5, 0.99)
        self.ratio_test.setSingleStep(0.05)
        self.ratio_test.setValue(0.75)
        
        self.ransac_threshold = QtWidgets.QDoubleSpinBox()
        self.ransac_threshold.setRange(1.0, 10.0)
        self.ransac_threshold.setSingleStep(0.5)
        self.ransac_threshold.setValue(3.0)
        
        self.min_inliers = QtWidgets.QSpinBox()
        self.min_inliers.setRange(5, 100)
        self.min_inliers.setSingleStep(5)
        self.min_inliers.setValue(25)
        
        processing_layout.addRow("Максимальна кількість ключових точок:", self.max_keypoints)
        processing_layout.addRow("Поріг тесту відношення (ratio test):", self.ratio_test)
        processing_layout.addRow("Поріг RANSAC:", self.ransac_threshold)
        processing_layout.addRow("Мінімальна кількість інлаєрів:", self.min_inliers)
        
        # Вкладка "Адаптивна конфігурація"
        adaptive_tab = QtWidgets.QWidget()
        adaptive_layout = QtWidgets.QFormLayout(adaptive_tab)
        
        self.use_adaptive_config = QtWidgets.QCheckBox("Використовувати адаптивну конфігурацію")
        self.use_adaptive_config.setChecked(True)
        
        self.adaptive_config_file = QtWidgets.QLineEdit("config_adaptive.ini")
        btn_adaptive_config = QtWidgets.QPushButton("Обрати...")
        btn_adaptive_config.clicked.connect(lambda: self._pick_adaptive_config())
        
        adaptive_config_layout = QtWidgets.QHBoxLayout()
        adaptive_config_layout.addWidget(self.adaptive_config_file)
        adaptive_config_layout.addWidget(btn_adaptive_config)
        
        self.auto_optimize = QtWidgets.QCheckBox("Автоматична оптимізація параметрів")
        self.auto_optimize.setChecked(True)
        
        self.quality_control = QtWidgets.QCheckBox("Контроль якості кадрів")
        self.quality_control.setChecked(True)
        
        self.adaptive_frame_skip = QtWidgets.QCheckBox("Адаптивний пропуск кадрів")
        self.adaptive_frame_skip.setChecked(True)
        
        self.preprocessing = QtWidgets.QCheckBox("Попередня обробка зображень (CLAHE, фільтри)")
        self.preprocessing.setChecked(False)
        
        adaptive_layout.addRow("", self.use_adaptive_config)
        adaptive_layout.addRow("Файл конфігурації:", adaptive_config_layout)
        adaptive_layout.addRow("", self.auto_optimize)
        adaptive_layout.addRow("", self.quality_control)
        adaptive_layout.addRow("", self.adaptive_frame_skip)
        adaptive_layout.addRow("", self.preprocessing)
        
        info_label = QtWidgets.QLabel(
            "<b>Режими роботи:</b><br>"
            "• <b>auto</b> - автоматичний вибір<br>"
            "• <b>performance</b> - максимальна швидкість<br>"
            "• <b>quality</b> - максимальна якість<br>"
            "• <b>balanced</b> - баланс швидкості та якості"
        )
        info_label.setWordWrap(True)
        adaptive_layout.addRow("", info_label)
        
        # Додаємо вкладки
        tabs.addTab(general_tab, "Загальні")
        tabs.addTab(video_tab, "Відео")
        tabs.addTab(processing_tab, "Обробка")
        tabs.addTab(adaptive_tab, "Адаптивна конфігурація")
        
        layout.addWidget(tabs)
        
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.load_settings()
    
    def _pick_dir(self, line_edit):
        dir_path = QFileDialog.getExistingDirectory(self, "Оберіть директорію", ".")
        if dir_path:
            line_edit.setText(dir_path)
    
    def _pick_adaptive_config(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Оберіть файл конфігурації", ".",
            "INI файли (*.ini);;Всі файли (*.*)"
        )
        if file_path:
            self.adaptive_config_file.setText(file_path)
    
    def load_settings(self):
        try:
            with open("settings.json", "r", encoding="utf-8") as file:
                settings = json.load(file)
                
                self.default_map_dir.setText(settings.get("default_map_dir", "map"))
                self.default_query_dir.setText(settings.get("default_query_dir", "query"))
                self.default_output_dir.setText(settings.get("default_output_dir", "output"))
                self.use_dark_theme.setChecked(settings.get("use_dark_theme", False))
                self.auto_save_logs.setChecked(settings.get("auto_save_logs", False))
                
                self.default_frame_scale.setValue(settings.get("default_frame_scale", 1.0))
                self.default_frame_interval.setValue(settings.get("default_frame_interval", 0.5))
                
                self.max_keypoints.setValue(settings.get("max_keypoints", 4000))
                self.ratio_test.setValue(settings.get("ratio_test", 0.75))
                self.ransac_threshold.setValue(settings.get("ransac_threshold", 3.0))
                self.min_inliers.setValue(settings.get("min_inliers", 25))
                
                self.use_adaptive_config.setChecked(settings.get("use_adaptive_config", True))
                self.adaptive_config_file.setText(settings.get("adaptive_config_file", "config_adaptive.ini"))
                self.auto_optimize.setChecked(settings.get("auto_optimize", True))
                self.quality_control.setChecked(settings.get("quality_control", True))
                self.adaptive_frame_skip.setChecked(settings.get("adaptive_frame_skip", True))
                self.preprocessing.setChecked(settings.get("preprocessing", False))
        
        except (FileNotFoundError, json.JSONDecodeError):
            pass
    
    def get_settings(self):
        return {
            "default_map_dir": self.default_map_dir.text(),
            "default_query_dir": self.default_query_dir.text(),
            "default_output_dir": self.default_output_dir.text(),
            "use_dark_theme": self.use_dark_theme.isChecked(),
            "auto_save_logs": self.auto_save_logs.isChecked(),
            
            "default_frame_scale": self.default_frame_scale.value(),
            "default_frame_interval": self.default_frame_interval.value(),
            
            "max_keypoints": self.max_keypoints.value(),
            "ratio_test": self.ratio_test.value(),
            "ransac_threshold": self.ransac_threshold.value(),
            "min_inliers": self.min_inliers.value(),
            
            "use_adaptive_config": self.use_adaptive_config.isChecked(),
            "adaptive_config_file": self.adaptive_config_file.text(),
            "auto_optimize": self.auto_optimize.isChecked(),
            "quality_control": self.quality_control.isChecked(),
            "adaptive_frame_skip": self.adaptive_frame_skip.isChecked(),
            "preprocessing": self.preprocessing.isChecked()
        }


class VideoWorker(QtCore.QObject):
    frame_signal = QtCore.Signal(object)
    log = QtCore.Signal(str)
    position_signal = QtCore.Signal(int, int)
    finished = QtCore.Signal()
    
    def __init__(self, source):
        super().__init__()
        self.source = source
        self._stop = False
        self._pause = False
        self._seek_pos = None
        self._cap = None
        self._total_frames = 0
        self._fps = 0
    
    def seek(self, delta_seconds):
        if not self._cap or not self._cap.isOpened():
            return
        
        current_pos = self._cap.get(cv2.CAP_PROP_POS_MSEC)
        new_pos = max(0, current_pos + delta_seconds * 1000)
        self._seek_pos = new_pos
    
    def toggle_pause(self):
        self._pause = not self._pause
        return self._pause
    
    @QtCore.Slot()
    def run(self):
        try:
            self._cap = cv2.VideoCapture(self.source)
            if not self._cap.isOpened():
                self.log.emit(f"❌ Не вдалося відкрити джерело: {self.source}")
                self.finished.emit()
                return
            
            self._total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self._fps = self._cap.get(cv2.CAP_PROP_FPS)
            if self._fps <= 0:
                self._fps = 30
            
            duration = self._total_frames / self._fps if self._fps > 0 else 0
            
            self.log.emit(f"🎥 Відкрито джерело: {self.source}")
            self.log.emit(f"ℹ️ FPS: {self._fps:.2f}, тривалість: {duration:.2f} сек, кадрів: {self._total_frames}")
            
            last_time = time.time()
            frame_time = 1.0 / self._fps if self._fps > 0 else 1.0 / 30.0
            
            while not self._stop:
                if self._seek_pos is not None:
                    self._cap.set(cv2.CAP_PROP_POS_MSEC, self._seek_pos)
                    self._seek_pos = None
                    last_time = time.time()
                
                if self._pause:
                    time.sleep(0.05)
                    continue
                
                ok, frame = self._cap.read()
                if not ok:
                    if isinstance(self.source, str) and self.source.find("rtsp") < 0:
                        self.log.emit("🎬 Досягнуто кінця відео")
                        break
                    time.sleep(0.05)
                    continue
                
                current_pos = self._cap.get(cv2.CAP_PROP_POS_MSEC)
                total_duration = (self._total_frames / self._fps * 1000) if self._fps > 0 else 0
                self.position_signal.emit(int(current_pos), int(total_duration))
                
                self.frame_signal.emit(frame)
                
                current_time = time.time()
                elapsed = current_time - last_time
                sleep_time = max(0, frame_time - elapsed)
                time.sleep(sleep_time)
                last_time = time.time()
        
        except Exception as e:
            self.log.emit(f"❌ Помилка відео: {str(e)}")
            traceback.print_exc()
        finally:
            if self._cap:
                self._cap.release()
            self.finished.emit()
    
    def stop(self):
        self._stop = True


class WorkerBatch(QtCore.QObject):
    progress = QtCore.Signal(str)
    overlay = QtCore.Signal(object)
    result = QtCore.Signal(dict)
    finished = QtCore.Signal()
    
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self._stop = False
    
    @QtCore.Slot()
    def run(self):
        try:
            tiles = load_map_tiles(self.cfg.map_dir / "map.csv")
            if not tiles:
                self.progress.emit("⚠️ Не знайдено тайлів у map.csv")
                self.finished.emit()
                return
            
            gt = GeoTransformer(epsg=self.cfg.target_crs)
            
            adaptive_config = self.cfg.adaptive_config
            if adaptive_config:
                self.progress.emit(f"🔧 Адаптивний режим: {adaptive_config.get_processing_mode()}")
            
            qdir = self.cfg.query_dir
            frames = sorted([p for p in qdir.glob("*.jpg")] + [p for p in qdir.glob("*.png")])
            if not frames:
                self.progress.emit("⚠️ Не знайдено кадрів у query/")
                self.finished.emit()
                return
            
            out_csv = self.cfg.output_dir / "results.csv"
            self.cfg.output_dir.mkdir(parents=True, exist_ok=True)
            (self.cfg.output_dir / "overlays").mkdir(parents=True, exist_ok=True)
            
            match_qualities = []
            processing_times = []
            
            with open(out_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["frame", "tile", "inliers", "lat", "lon", "X", "Y"])
                
                for idx, frame_path in enumerate(frames, 1):
                    if self._stop: break
                    
                    start_time = time.time()
                    self.progress.emit(f"[{idx}/{len(frames)}] {frame_path.name}")
                    
                    img = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
                    if img is None:
                        self.progress.emit(f"❌ read fail: {frame_path}")
                        continue
                    
                    if adaptive_config and adaptive_config.get('Quality Control', 'quality_check', True):
                        quality = adaptive_config.check_frame_quality(img)
                        if not quality['is_good']:
                            self.progress.emit(f"⚠️ Пропущено: {', '.join(quality['reasons'])}")
                            continue
                    
                    if adaptive_config:
                        img = adaptive_config.preprocess_frame(img)
                    
                    res = process_frame_against_tiles(img, tiles)
                    
                    processing_time = time.time() - start_time
                    processing_times.append(processing_time)
                    
                    if res is None:
                        self.progress.emit("— збіг не знайдено")
                        match_qualities.append(0.0)
                        continue
                    
                    tile, inliers, poly_on_tile, overlay_im = res
                    lon, lat = tile.pixel_polygon_to_lonlat(poly_on_tile)
                    
                    X, Y = "", ""
                    if gt.available:
                        X, Y = gt.lonlat_to_xy(lon, lat)
                    
                    match_quality = min(inliers / 200.0, 1.0)
                    match_qualities.append(match_quality)
                    
                    w.writerow([frame_path.name, tile.rel_path, inliers,
                                f"{lat:.8f}", f"{lon:.8f}", X, Y])
                    
                    cv2.imwrite(str(self.cfg.output_dir / "overlays" /
                                    f"{frame_path.stem}__{tile.name}.jpg"), overlay_im)
                    
                    self.overlay.emit(overlay_im)
                    self.result.emit({
                        "frame": frame_path.name,
                        "tile": tile.name,
                        "inliers": inliers,
                        "lat": lat,
                        "lon": lon,
                        "X": X,
                        "Y": Y
                    })
                    
                    if adaptive_config:
                        adaptive_config.update_runtime_stats({
                            'processed_frames': idx,
                            'avg_match_quality': np.mean(match_qualities),
                            'avg_processing_time': np.mean(processing_times),
                            'current_fps': 1.0 / processing_time if processing_time > 0 else 0
                        })
                        
                        if idx % 20 == 0:
                            suggestions = adaptive_config.get_optimization_suggestions()
                            if suggestions:
                                self.progress.emit("💡 Рекомендації:")
                                for suggestion in suggestions:
                                    self.progress.emit(f"   • {suggestion}")
            
            self.progress.emit(f"✅ CSV: {out_csv}")
            
            if adaptive_config:
                stats_file = self.cfg.output_dir / "processing_stats.json"
                with open(stats_file, 'w', encoding='utf-8') as f:
                    json.dump({
                        'processed_frames': len(match_qualities),
                        'avg_match_quality': float(np.mean(match_qualities)) if match_qualities else 0,
                        'avg_processing_time': float(np.mean(processing_times)) if processing_times else 0,
                        'total_time': float(sum(processing_times)),
                        'mode': adaptive_config.get_processing_mode()
                    }, f, indent=4)
                self.progress.emit(f"📊 Статистика збережена: {stats_file}")
        
        finally:
            self.finished.emit()
    
    def stop(self):
        self._stop = True


class MainWindow(QtWidgets.QMainWindow):
    LOGS_DIR = "logs"
    LOG_FILE_EXTENSION = ".log"
    LOG_EMPTY_ERROR_TITLE = "Помилка"
    LOG_EMPTY_ERROR_MESSAGE = "Лог порожній!"
    SAVE_LOG_DIALOG_TITLE = "Зберегти лог"
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UAV Optical Navigation — 1080p SIFT")
        self.resize(1200, 800)
        
        self.settings = self.load_settings()
        
        w = QtWidgets.QWidget()
        self.setCentralWidget(w)
        layout = QtWidgets.QVBoxLayout(w)
        
        self.setup_menu()
        
        form = QtWidgets.QFormLayout()
        self.ed_map = QtWidgets.QLineEdit(self.settings.get("default_map_dir", "map"))
        self.ed_query = QtWidgets.QLineEdit(self.settings.get("default_query_dir", "query"))
        self.ed_out = QtWidgets.QLineEdit(self.settings.get("default_output_dir", "output"))
        self.ed_cfg = QtWidgets.QLineEdit("config_1080p.ini")
        
        btn_map = QtWidgets.QPushButton("Обрати map/")
        btn_map.clicked.connect(lambda: self._pick_dir(self.ed_map))
        btn_query = QtWidgets.QPushButton("Обрати query/")
        btn_query.clicked.connect(lambda: self._pick_dir(self.ed_query))
        btn_out = QtWidgets.QPushButton("Обрати output/")
        btn_out.clicked.connect(lambda: self._pick_dir(self.ed_out))
        btn_cfg = QtWidgets.QPushButton("Обрати config")
        btn_cfg.clicked.connect(lambda: self._pick_file(self.ed_cfg))
        
        h1 = QtWidgets.QHBoxLayout()
        h1.addWidget(self.ed_map)
        h1.addWidget(btn_map)
        h2 = QtWidgets.QHBoxLayout()
        h2.addWidget(self.ed_query)
        h2.addWidget(btn_query)
        h3 = QtWidgets.QHBoxLayout()
        h3.addWidget(self.ed_out)
        h3.addWidget(btn_out)
        h4 = QtWidgets.QHBoxLayout()
        h4.addWidget(self.ed_cfg)
        h4.addWidget(btn_cfg)
        
        self.btn_make_map = QtWidgets.QPushButton("🗺️ Створити map.csv вручну")
        self.btn_make_map.clicked.connect(self.on_make_map_csv)
        
        self.cmb_target_crs = QtWidgets.QComboBox()
        
        try:
            from geo_utils import GeoTransformer
            available_crs = GeoTransformer.get_available_crs()
            for epsg, name in available_crs.items():
                self.cmb_target_crs.addItem(name, epsg)
        except Exception:
            self.cmb_target_crs.addItem("WGS84 (EPSG:4326)", 4326)
            self.cmb_target_crs.addItem("Web Mercator (EPSG:3857)", 3857)
            self.cmb_target_crs.addItem("UTM 36N (EPSG:32636)", 32636)
        
        form.addRow("Каталог карти:", h1)
        form.addRow("", self.btn_make_map)
        form.addRow("Кадри:", h2)
        form.addRow("Вихід:", h3)
        form.addRow("Конфіг:", h4)
        form.addRow("Система координат:", self.cmb_target_crs)
        
        tools_layout = QtWidgets.QHBoxLayout()
        
        self.btn_toggle_theme = QtWidgets.QPushButton("🌙 Темна тема")
        self.btn_toggle_theme.clicked.connect(self.toggle_theme)
        tools_layout.addWidget(self.btn_toggle_theme)
        
        self.btn_show_map = QtWidgets.QPushButton("🗺️ Показати на карті")
        self.btn_show_map.clicked.connect(self.show_results_on_map)
        tools_layout.addWidget(self.btn_show_map)
        
        self.btn_map_tools = QtWidgets.QPushButton("🔧 Інструменти карти")
        self.btn_map_tools.clicked.connect(self.open_map_editor_tools)
        tools_layout.addWidget(self.btn_map_tools)
        
        form.addRow("", tools_layout)
        
        layout.addLayout(form)
        
        gsrc = QtWidgets.QGroupBox("Джерело відео")
        srcL = QtWidgets.QVBoxLayout(gsrc)
        self.source_mode = QtWidgets.QComboBox()
        self.source_mode.addItems(["Папка кадрів (query/)", "Відеофайл", "Камера / RTSP"])
        srcL.addWidget(self.source_mode)
        
        vrow = QtWidgets.QHBoxLayout()
        self.ed_video = QtWidgets.QLineEdit("")
        self.btn_open_video = QtWidgets.QPushButton("Відкрити відео")
        self.btn_open_video.clicked.connect(self.on_open_video_file)
        vrow.addWidget(self.ed_video)
        vrow.addWidget(self.btn_open_video)
        srcL.addLayout(vrow)
        
        camrow = QtWidgets.QHBoxLayout()
        self.ed_cam = QtWidgets.QLineEdit("0")
        self.btn_start_preview = QtWidgets.QPushButton("Старт прев'ю")
        self.btn_stop_preview = QtWidgets.QPushButton("Стоп прев'ю")
        self.btn_start_preview.clicked.connect(self.on_start_preview)
        self.btn_stop_preview.clicked.connect(self.on_stop_preview)
        camrow.addWidget(self.ed_cam)
        camrow.addWidget(self.btn_start_preview)
        camrow.addWidget(self.btn_stop_preview)
        srcL.addLayout(camrow)
        
        fps_layout = QtWidgets.QHBoxLayout()
        fps_layout.addWidget(QtWidgets.QLabel("Обмеження FPS:"))
        self.fps_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.fps_slider.setRange(10, 60)
        self.fps_slider.setValue(30)
        self.fps_slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.fps_slider.setTickInterval(10)
        self.fps_value_label = QtWidgets.QLabel("30")
        self.fps_slider.valueChanged.connect(lambda v: self.fps_value_label.setText(str(v)))
        self.fps_slider.valueChanged.connect(self.update_fps)
        fps_layout.addWidget(self.fps_slider)
        fps_layout.addWidget(self.fps_value_label)
        srcL.addLayout(fps_layout)
        
        disp = QtWidgets.QHBoxLayout()
        self.lbl_live = QtWidgets.QLabel("LIVE")
        self.lbl_live.setMinimumSize(560, 360)
        self.lbl_live.setAlignment(QtCore.Qt.AlignCenter)
        self.lbl_overlay = QtWidgets.QLabel("OVERLAY")
        self.lbl_overlay.setMinimumSize(560, 360)
        self.lbl_overlay.setAlignment(QtCore.Qt.AlignCenter)
        disp.addWidget(self.lbl_live)
        disp.addWidget(self.lbl_overlay)
        srcL.addLayout(disp)
        
        crow = QtWidgets.QHBoxLayout()
        self.btn_capture = QtWidgets.QPushButton("📸 Зберегти кадр")
        self.btn_process_live = QtWidgets.QPushButton("🧭 Обробити кадр")
        self.btn_capture.clicked.connect(self.on_capture_frame)
        self.btn_process_live.clicked.connect(self.on_process_live_frame)
        crow.addWidget(self.btn_capture)
        crow.addWidget(self.btn_process_live)
        srcL.addLayout(crow)
        
        layout.addWidget(gsrc)
        
        hb = QtWidgets.QHBoxLayout()
        self.btn_start = QtWidgets.QPushButton("Старт пакет")
        self.btn_stop = QtWidgets.QPushButton("Зупинити")
        self.btn_stop.setEnabled(False)
        hb.addWidget(self.btn_start)
        hb.addWidget(self.btn_stop)
        layout.addLayout(hb)
        
        self.txt_log = QtWidgets.QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        layout.addWidget(self.txt_log)
        
        self.btn_start.clicked.connect(self.on_start_batch)
        self.btn_stop.clicked.connect(self.on_stop_batch)
        
        self.batch_worker = None
        self.batch_thread = None
        self.video_worker = None
        self.video_thread = None
        self.last_live_frame = None
        
        # Завантажуємо адаптивну конфігурацію
        self.adaptive_config = None
        if HAS_ADAPTIVE_CONFIG and self.settings.get("use_adaptive_config", True):
            config_file = self.settings.get("adaptive_config_file", "config_adaptive.ini")
            try:
                self.adaptive_config = AdaptiveConfig(config_file)
                self.log(f"✅ Адаптивна конфігурація завантажена: {config_file}")
                self.log(f"   Режим: {self.adaptive_config.get_processing_mode()}")
            except Exception as e:
                self.log(f"⚠️ Помилка завантаження адаптивної конфігурації: {e}")
        
        self.check_modules()
        
        if self.settings.get("use_dark_theme", False):
            self.setup_dark_theme()
    
    def setup_menu(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("Файл")
        
        open_config_action = QtGui.QAction("Відкрити конфігурацію...", self)
        open_config_action.triggered.connect(lambda: self._pick_file(self.ed_cfg))
        file_menu.addAction(open_config_action)
        
        save_log_action = QtGui.QAction("Зберегти лог...", self)
        save_log_action.triggered.connect(self.save_log)
        file_menu.addAction(save_log_action)
        
        file_menu.addSeparator()
        
        exit_action = QtGui.QAction("Вихід", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        maps_menu = menubar.addMenu("Карти")
        
        create_map_action = QtGui.QAction("Створити map.csv...", self)
        create_map_action.triggered.connect(self.on_make_map_csv)
        maps_menu.addAction(create_map_action)
        
        edit_tools_action = QtGui.QAction("Інструменти редагування карт...", self)
        edit_tools_action.triggered.connect(self.open_map_editor_tools)
        maps_menu.addAction(edit_tools_action)
        
        maps_menu.addSeparator()
        
        show_map_action = QtGui.QAction("Візуалізація результатів на карті...", self)
        show_map_action.triggered.connect(self.show_results_on_map)
        maps_menu.addAction(show_map_action)
        
        tools_menu = menubar.addMenu("Інструменти")
        
        extract_frames_action = QtGui.QAction("Витяг кадрів з відео...", self)
        extract_frames_action.triggered.connect(self.show_extract_frames_dialog)
        tools_menu.addAction(extract_frames_action)
        
        batch_process_action = QtGui.QAction("Пакетна обробка...", self)
        batch_process_action.triggered.connect(self.on_start_batch)
        tools_menu.addAction(batch_process_action)
        
        tools_menu.addSeparator()
        
        settings_action = QtGui.QAction("Налаштування...", self)
        settings_action.triggered.connect(self.show_settings_dialog)
        tools_menu.addAction(settings_action)
        
        view_menu = menubar.addMenu("Вигляд")
        
        toggle_theme_action = QtGui.QAction("Перемкнути тему", self)
        toggle_theme_action.triggered.connect(self.toggle_theme)
        view_menu.addAction(toggle_theme_action)
        
        help_menu = menubar.addMenu("Допомога")
        
        about_action = QtGui.QAction("Про програму...", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)
    
    def load_settings(self):
        try:
            with open("settings.json", "r", encoding="utf-8") as file:
                return json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
    
    def save_settings(self, settings):
        with open("settings.json", "w", encoding="utf-8") as file:
            json.dump(settings, file, ensure_ascii=False, indent=4)
    
    def check_modules(self):
        missing_modules = []
        
        if not HAS_ADAPTIVE_CONFIG:
            self.log("⚠️ Адаптивна конфігурація недоступна. Створіть файл adaptive_config.py")
        
        if visualize_results_on_map is None:
            missing_modules.append("map_visualizer.py")
            self.btn_show_map.setEnabled(False)
        if MapEditToolsDialog is None:
            missing_modules.append("map_editor_tools.py")
            self.btn_map_tools.setEnabled(False)
        
        if missing_modules:
            self.log(f"⚠️ Відсутні модулі: {', '.join(missing_modules)}")
            self.log("⚠️ Деякі функції можуть бути недоступними")
    
    def _pick_dir(self, line):
        d = QFileDialog.getExistingDirectory(self, "Оберіть каталог", ".")
        if d:
            line.setText(d)
    
    def _pick_file(self, line):
        f, _ = QFileDialog.getOpenFileName(self, "Оберіть файл", ".", "INI (*.ini);;All (*.*)")
        if f: line.setText(f)
    
    def log(self, msg: str):
        self.txt_log.appendPlainText(msg)
        
        if self.settings.get("auto_save_logs", False):
            logs_dir = Path("logs")
            logs_dir.mkdir(exist_ok=True)
            log_file = logs_dir / f"log_{time.strftime('%Y%m%d')}.txt"
            
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    
    def save_log(self):
        if not self._validate_log_not_empty():
            return
        
        logs_dir = self._ensure_logs_directory()
        file_path = self._get_save_file_path(logs_dir)
        
        if file_path:
            self._write_log_to_file(file_path)
    
    def _validate_log_not_empty(self) -> bool:
        if not self.txt_log.toPlainText().strip():
            QtWidgets.QMessageBox.warning(
                self,
                self.LOG_EMPTY_ERROR_TITLE,
                self.LOG_EMPTY_ERROR_MESSAGE
            )
            return False
        return True
    
    def _ensure_logs_directory(self) -> Path:
        logs_dir = Path(self.LOGS_DIR)
        logs_dir.mkdir(exist_ok=True)
        return logs_dir
    
    def _get_save_file_path(self, logs_dir: Path) -> str:
        default_filename = f"log_{datetime.now().strftime('%Y%m%d_%H%M%S')}{self.LOG_FILE_EXTENSION}"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.SAVE_LOG_DIALOG_TITLE,
            str(logs_dir / default_filename),
            "Log Files (*.log);;All Files (*)"
        )
        return file_path
    
    def _write_log_to_file(self, file_path: str) -> None:
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.txt_log.toPlainText())
            self.log(f"Лог успішно збережено: {file_path}")
        except IOError as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Помилка запису",
                f"Не вдалося зберегти лог: {str(e)}"
            )
    
    def imshow_to(self, label: QtWidgets.QLabel, bgr):
        if bgr is None: return
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        qimg = QtGui.QImage(rgb.data, w, h, 3 * w, QtGui.QImage.Format_RGB888)
        pix = QtGui.QPixmap.fromImage(qimg).scaled(label.width(), label.height(), QtCore.Qt.KeepAspectRatio,
                                                   QtCore.Qt.SmoothTransformation)
        label.setPixmap(pix)
    
    def on_make_map_csv(self):
        d = MapCsvDialogPro(self, Path(self.ed_map.text()))
        d.exec()
    
    def on_open_video_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Обрати відеофайл", ".", "Video (*.mp4 *.mov *.avi *.mkv);;All (*.*)")
        if f: self.ed_video.setText(f)
    
    def on_start_preview(self):
        mode = self.source_mode.currentIndex()
        src = None
        if mode == 1:
            src = self.ed_video.text().strip()
        elif mode == 2:
            s = self.ed_cam.text().strip()
            if s.isdigit():
                src = int(s)
            else:
                src = s
        else:
            self.log("ℹ️ Для пакетного режиму прев'ю не потрібне.")
            return
        if src is None or src == "":
            self.log("⚠️ Вкажіть джерело відео.")
            return
        
        self.video_worker = VideoWorker(src)
        self.video_thread = QtCore.QThread(self)
        self.video_worker.moveToThread(self.video_thread)
        self.video_worker.frame_signal.connect(self.on_live_frame)
        self.video_worker.log.connect(self.log)
        self.video_worker.finished.connect(self.on_preview_finished)
        self.video_thread.started.connect(self.video_worker.run)
        self.video_thread.start()
        self.log("▶️ Прев'ю запущено.")
    
    def on_stop_preview(self):
        if self.video_worker:
            self.video_worker.stop()
        self.log("⏹️ Прев'ю зупинено.")
    
    def on_preview_finished(self):
        if self.video_thread:
            self.video_thread.quit()
            self.video_thread.wait()
    
    @QtCore.Slot(object)
    def on_live_frame(self, frame):
        self.last_live_frame = frame.copy()
        self.imshow_to(self.lbl_live, frame)
    
    def on_capture_frame(self):
        if self.last_live_frame is None:
            self.log("⚠️ Немає кадра для збереження.")
            return
        qdir = Path(self.ed_query.text())
        qdir.mkdir(parents=True, exist_ok=True)
        name = time.strftime("frame_%Y%m%d_%H%M%S.jpg")
        out = qdir / name
        cv2.imwrite(str(out), self.last_live_frame)
        self.log(f"📸 Збережено {out}")
    
    def on_process_live_frame(self):
        if self.last_live_frame is None:
            self.log("⚠️ Немає кадра для обробки.")
            return
        map_dir = Path(self.ed_map.text())
        csv_path = map_dir / "map.csv"
        if not csv_path.exists():
            self.log("⚠️ Немає map.csv. Створіть через кнопку 🗺️")
            return
        tiles = load_map_tiles(csv_path)
        if not tiles:
            self.log("⚠️ Не знайдено жодного тайла.")
            return
        
        # Попередня обробка кадру, якщо ввімкнена адаптивна конфігурація
        frame_to_process = self.last_live_frame.copy()
        if self.adaptive_config:
            quality = self.adaptive_config.check_frame_quality(frame_to_process)
            if not quality['is_good']:
                self.log(f"⚠️ Низька якість кадру: {', '.join(quality['reasons'])}")
            frame_to_process = self.adaptive_config.preprocess_frame(frame_to_process)
        
        res = process_frame_against_tiles(frame_to_process, tiles)
        if res is None:
            self.log("— збіг не знайдено")
            return
        tile, inliers, poly_on_tile, overlay_im = res
        self.imshow_to(self.lbl_overlay, overlay_im)
        lon, lat = tile.pixel_polygon_to_lonlat(poly_on_tile)
        
        target_crs = self.cmb_target_crs.currentData()
        gt = GeoTransformer(epsg=target_crs)
        
        X, Y = ("", "")
        mgrs_str = ""
        
        if gt.available:
            if target_crs == -1 and gt.mgrs_available:
                mgrs_str = gt.lonlat_to_mgrs(lon, lat)
                X, Y = mgrs_str, ""
            else:
                X, Y = gt.lonlat_to_xy(lon, lat)
        
        if target_crs == 4326:
            self.log(f"🧭 {inliers} inliers → lat={lat:.8f}, lon={lon:.8f}")
        elif target_crs == -1 and gt.mgrs_available:
            self.log(f"🧭 {inliers} inliers → MGRS={mgrs_str}")
        else:
            self.log(f"🧭 {inliers} inliers → X={X}, Y={Y}")
    
    def on_start_batch(self):
        target_crs = self.cmb_target_crs.currentData()
        
        cfg = AppConfig(
            map_dir=Path(self.ed_map.text()),
            query_dir=Path(self.ed_query.text()),
            output_dir=Path(self.ed_out.text()),
            config_path=Path(self.ed_cfg.text()),
            target_crs=target_crs,
            adaptive_config=self.adaptive_config
        )
        
        self.batch_worker = WorkerBatch(cfg)
        self.batch_thread = QtCore.QThread(self)
        self.batch_worker.moveToThread(self.batch_thread)
        self.batch_worker.progress.connect(self.log)
        self.batch_worker.overlay.connect(lambda im: self.imshow_to(self.lbl_overlay, im))
        self.batch_worker.finished.connect(self.on_finished_batch)
        self.batch_worker.result.connect(lambda r: self.log(f"→ {r}"))
        self.batch_thread.started.connect(self.batch_worker.run)
        self.batch_thread.start()
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
    
    def on_stop_batch(self):
        if self.batch_worker:
            self.batch_worker.stop()
    
    def on_finished_batch(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        if self.batch_thread:
            self.batch_thread.quit()
            self.batch_thread.wait()
    
    def update_fps(self):
        self.log(f"🎬 FPS встановлено на {self.fps_slider.value()}")
    
    def setup_dark_theme(self):
        app = QtWidgets.QApplication.instance()
        
        dark_palette = QtGui.QPalette()
        dark_palette.setColor(QtGui.QPalette.Window, QtGui.QColor(53, 53, 53))
        dark_palette.setColor(QtGui.QPalette.WindowText, QtCore.Qt.white)
        dark_palette.setColor(QtGui.QPalette.Base, QtGui.QColor(35, 35, 35))
        dark_palette.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(53, 53, 53))
        dark_palette.setColor(QtGui.QPalette.ToolTipBase, QtCore.Qt.white)
        dark_palette.setColor(QtGui.QPalette.ToolTipText, QtCore.Qt.white)
        dark_palette.setColor(QtGui.QPalette.Text, QtCore.Qt.white)
        dark_palette.setColor(QtGui.QPalette.Button, QtGui.QColor(53, 53, 53))
        dark_palette.setColor(QtGui.QPalette.ButtonText, QtCore.Qt.white)
        dark_palette.setColor(QtGui.QPalette.BrightText, QtCore.Qt.red)
        dark_palette.setColor(QtGui.QPalette.Link, QtGui.QColor(42, 130, 218))
        dark_palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor(42, 130, 218))
        dark_palette.setColor(QtGui.QPalette.HighlightedText, QtCore.Qt.black)
        
        app.setPalette(dark_palette)
        
        app.setStyleSheet("""
            QToolTip { color: #ffffff; background-color: #2a82da; border: 1px solid white; }
            QMenuBar { background-color: #353535; }
            QMenuBar::item { background-color: #353535; }
            QMenuBar::item:selected { background-color: #2a82da; }
            QMenu { background-color: #353535; border: 1px solid #000; }
            QMenu::item:selected { background-color: #2a82da; }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background-color: #232323;
                color: #ffffff;
                border: 1px solid #5c5c5c;
            }
            QPushButton {
                background-color: #424242;
                color: white;
                border: 1px solid #5c5c5c;
                padding: 5px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #4f4f4f;
            }
            QPushButton:pressed {
                background-color: #2a82da;
            }
            QTabWidget::pane {
                border: 1px solid #5c5c5c;
                background-color: #353535;
            }
            QTabBar::tab {
                background-color: #353535;
                color: white;
                padding: 6px 12px;
                border: 1px solid #5c5c5c;
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #424242;
            }
        """)
        
        self._dark_mode_enabled = True
        self.btn_toggle_theme.setText("🌞 Світла тема")
        self.log("🎨 Застосовано темну тему")
    
    def setup_light_theme(self):
        app = QtWidgets.QApplication.instance()
        app.setStyle("Fusion")
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet("")
        
        self._dark_mode_enabled = False
        self.btn_toggle_theme.setText("🌙 Темна тема")
        self.log("🎨 Застосовано світлу тему")
    
    def toggle_theme(self):
        if hasattr(self, '_dark_mode_enabled') and self._dark_mode_enabled:
            self.setup_light_theme()
        else:
            self.setup_dark_theme()
    
    def show_extract_frames_dialog(self):
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Витяг кадрів з відео")
        dialog.resize(400, 300)
        
        layout = QtWidgets.QFormLayout(dialog)
        
        video_path = QtWidgets.QLineEdit()
        btn_browse = QtWidgets.QPushButton("Обрати...")
        btn_browse.clicked.connect(lambda: self._select_video_file(video_path))
        
        video_layout = QtWidgets.QHBoxLayout()
        video_layout.addWidget(video_path)
        video_layout.addWidget(btn_browse)
        
        output_dir = QtWidgets.QLineEdit(self.ed_query.text())
        
        interval = QtWidgets.QDoubleSpinBox()
        interval.setRange(0.1, 10.0)
        interval.setValue(self.settings.get("default_frame_interval", 0.5))
        interval.setSuffix(" с")
        
        scale = QtWidgets.QDoubleSpinBox()
        scale.setRange(0.1, 2.0)
        scale.setValue(self.settings.get("default_frame_scale", 1.0))
        
        limit = QtWidgets.QSpinBox()
        limit.setRange(0, 1000)
        limit.setValue(0)
        limit.setSpecialValueText("Без обмежень")
        
        layout.addRow("Відеофайл:", video_layout)
        layout.addRow("Зберігати у:", output_dir)
        layout.addRow("Інтервал між кадрами:", interval)
        layout.addRow("Масштаб кадрів:", scale)
        layout.addRow("Обмеження кількості:", limit)
        
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec():
            try:
                if not video_path.text():
                    QtWidgets.QMessageBox.warning(self, "Помилка", "Не вибрано відеофайл")
                    return
                
                out_dir = Path(output_dir.text())
                out_dir.mkdir(parents=True, exist_ok=True)
                
                import subprocess
                
                cmd = [
                    sys.executable,
                    "extract_frames.py",
                    "--video", video_path.text(),
                    "--outdir", output_dir.text(),
                    "--every", str(interval.value()),
                    "--scale", str(scale.value())
                ]
                
                if limit.value() > 0:
                    cmd.extend(["--limit", str(limit.value())])
                
                subprocess.Popen(cmd)
                
                self.log(f"▶️ Запущено витяг кадрів з відео: {video_path.text()}")
                self.log(f"▶️ Результати будуть збережені в: {output_dir.text()}")
            
            except Exception as e:
                self.log(f"❌ Помилка запуску витягу кадрів: {e}")
    
    def _select_video_file(self, line_edit):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Вибрати відеофайл", ".",
            "Відео файли (*.mp4 *.avi *.mov *.mkv);;Всі файли (*.*)"
        )
        if file_path:
            line_edit.setText(file_path)
    
    def show_settings_dialog(self):
        dialog = SettingsDialog(self)
        
        if dialog.exec():
            new_settings = dialog.get_settings()
            self.save_settings(new_settings)
            self.settings = new_settings
            
            self.ed_map.setText(new_settings.get("default_map_dir", "map"))
            self.ed_query.setText(new_settings.get("default_query_dir", "query"))
            self.ed_out.setText(new_settings.get("default_output_dir", "output"))
            
            if new_settings.get("use_dark_theme", False) and not hasattr(self, '_dark_mode_enabled'):
                self.setup_dark_theme()
            elif not new_settings.get("use_dark_theme", False) and hasattr(self, '_dark_mode_enabled'):
                self.setup_light_theme()
            
            self.update_processing_config(new_settings)
            
            # Перезавантажуємо адаптивну конфігурацію
            if HAS_ADAPTIVE_CONFIG and new_settings.get("use_adaptive_config", True):
                config_file = new_settings.get("adaptive_config_file", "config_adaptive.ini")
                try:
                    self.adaptive_config = AdaptiveConfig(config_file)
                    self.log(f"✅ Адаптивна конфігурація оновлена: {config_file}")
                except Exception as e:
                    self.log(f"⚠️ Помилка оновлення адаптивної конфігурації: {e}")
            
            self.log("✅ Налаштування оновлено")
    
    def update_processing_config(self, settings):
        try:
            config = configparser.ConfigParser()
            config_path = Path(self.ed_cfg.text())
            
            if config_path.exists():
                config.read(config_path)
            
            if not config.has_section("features"):
                config.add_section("features")
            if not config.has_section("matching"):
                config.add_section("matching")
            
            config["features"]["max_keypoints"] = str(settings.get("max_keypoints", 4000))
            config["matching"]["ratio_test"] = str(settings.get("ratio_test", 0.75))
            config["matching"]["ransac_reproj_thresh"] = str(settings.get("ransac_threshold", 3.0))
            config["matching"]["min_inliers"] = str(settings.get("min_inliers", 25))
            
            with open(config_path, 'w') as f:
                config.write(f)
        
        except Exception as e:
            self.log(f"⚠️ Помилка оновлення конфігурації: {e}")
    
    def show_about_dialog(self):
        QtWidgets.QMessageBox.about(
            self,
            "Про програму",
            """<h3>UAV Optical Navigation</h3>
            <p>Версія: 1.3.0</p>
            <p>Система оптичної навігації для БПЛА на основі комп'ютерного зору</p>
            <p>Технології: Python, OpenCV, SIFT, PySide6</p>
            <p><b>Нові можливості:</b></p>
            <ul>
            <li>Адаптивна конфігурація з автоматичним підлаштуванням</li>
            <li>Контроль якості кадрів</li>
            <li>Попередня обробка зображень (CLAHE, фільтри)</li>
            <li>Статистика та рекомендації з оптимізації</li>
            </ul>
            <p>© 2025 КПІ ім. Ігоря Сікорського</p>"""
        )
    
    def show_results_on_map(self):
        if visualize_results_on_map is None:
            self.log("❌ Функція візуалізації на карті недоступна. Перевірте наявність модуля map_visualizer.py")
            return
        
        results_csv = Path(self.ed_out.text()) / "results.csv"
        if not results_csv.exists():
            self.log("⚠️ Файл результатів не знайдено")
            return
        
        self.log("🗺️ Створення інтерактивної карти...")
        
        try:
            map_html = visualize_results_on_map(results_csv)
            if map_html:
                import webbrowser
                webbrowser.open(map_html)
                self.log(f"✅ Карту відкрито у браузері: {map_html}")
            else:
                self.log("❌ Не вдалося створити карту")
        except Exception as e:
            self.log(f"❌ Помилка створення карти: {e}")
    
    def open_map_editor_tools(self):
        if MapEditToolsDialog is None:
            self.log("❌ Інструменти редагування карт недоступні. Перевірте наявність модуля map_editor_tools.py")
            return
        
        dialog = MapEditToolsDialog(self, Path(self.ed_map.text()))
        dialog.exec()


def main():
    app_instance = QtWidgets.QApplication.instance()
    if app_instance is None:
        app_instance = QtWidgets.QApplication(sys.argv)
    
    window = MainWindow()
    window.show()
    sys.exit(app_instance.exec())


if __name__ == "__main__":
    main()