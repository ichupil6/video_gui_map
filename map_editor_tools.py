# -*- coding: utf-8 -*-
"""
Розширені інструменти для редагування карт
"""
from pathlib import Path
import cv2
import numpy as np
from PySide6 import QtWidgets, QtCore, QtGui


class MapEditToolsDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, map_dir=None):
        super().__init__(parent)
        self.setWindowTitle("Інструменти редагування карт")
        self.map_dir = map_dir or Path(".")
        self.resize(900, 650)
        
        layout = QtWidgets.QVBoxLayout(self)
        
        # Вкладки з різними інструментами
        tabs = QtWidgets.QTabWidget()
        
        # Вкладка об'єднання карт
        merge_tab = QtWidgets.QWidget()
        merge_layout = QtWidgets.QVBoxLayout(merge_tab)
        
        # Список карт для об'єднання
        self.map_list = QtWidgets.QListWidget()
        self.map_list.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
        
        # Кнопки для роботи зі списком
        btn_add_maps = QtWidgets.QPushButton("Додати карти")
        btn_add_maps.clicked.connect(self.add_maps_to_list)
        
        btn_remove_maps = QtWidgets.QPushButton("Видалити вибрані")
        btn_remove_maps.clicked.connect(self.remove_selected_maps)
        
        btn_merge = QtWidgets.QPushButton("Об'єднати карти")
        btn_merge.clicked.connect(self.merge_maps)
        
        # Налаштування об'єднання
        options_group = QtWidgets.QGroupBox("Налаштування об'єднання")
        options_layout = QtWidgets.QVBoxLayout(options_group)
        
        self.merge_horizontal = QtWidgets.QRadioButton("Горизонтально")
        self.merge_vertical = QtWidgets.QRadioButton("Вертикально")
        self.merge_vertical.setChecked(True)
        
        self.overlap_value = QtWidgets.QSpinBox()
        self.overlap_value.setRange(0, 500)
        self.overlap_value.setValue(50)
        self.overlap_value.setSuffix(" пікселів")
        
        options_layout.addWidget(QtWidgets.QLabel("Напрямок об'єднання:"))
        options_layout.addWidget(self.merge_horizontal)
        options_layout.addWidget(self.merge_vertical)
        options_layout.addWidget(QtWidgets.QLabel("Перекриття:"))
        options_layout.addWidget(self.overlap_value)
        
        # Додаємо елементи на вкладку
        merge_layout.addWidget(QtWidgets.QLabel("Виберіть карти для об'єднання:"))
        merge_layout.addWidget(self.map_list)
        
        buttons_layout = QtWidgets.QHBoxLayout()
        buttons_layout.addWidget(btn_add_maps)
        buttons_layout.addWidget(btn_remove_maps)
        merge_layout.addLayout(buttons_layout)
        
        merge_layout.addWidget(options_group)
        merge_layout.addWidget(btn_merge)
        
        # Вкладка обрізки карти
        crop_tab = QtWidgets.QWidget()
        crop_layout = QtWidgets.QVBoxLayout(crop_tab)
        
        # Вибір карти для обрізки
        self.crop_map_path = QtWidgets.QLineEdit()
        btn_select_crop_map = QtWidgets.QPushButton("Вибрати карту")
        btn_select_crop_map.clicked.connect(self.select_crop_map)
        
        # Координати для обрізки
        crop_coords_group = QtWidgets.QGroupBox("Координати обрізки (в пікселях)")
        crop_coords_layout = QtWidgets.QFormLayout(crop_coords_group)
        
        self.crop_x1 = QtWidgets.QSpinBox()
        self.crop_y1 = QtWidgets.QSpinBox()
        self.crop_x2 = QtWidgets.QSpinBox()
        self.crop_y2 = QtWidgets.QSpinBox()
        
        # Налаштування спінбоксів для обрізки
        for spinbox in [self.crop_x1, self.crop_y1, self.crop_x2, self.crop_y2]:
            spinbox.setRange(0, 10000)
            spinbox.setValue(0)
        
        crop_coords_layout.addRow("X1:", self.crop_x1)
        crop_coords_layout.addRow("Y1:", self.crop_y1)
        crop_coords_layout.addRow("X2:", self.crop_x2)
        crop_coords_layout.addRow("Y2:", self.crop_y2)
        
        # Кнопки для попереднього перегляду та обрізки
        btn_preview_crop = QtWidgets.QPushButton("Попередній перегляд")
        btn_preview_crop.clicked.connect(self.preview_crop)
        
        btn_crop = QtWidgets.QPushButton("Обрізати карту")
        btn_crop.clicked.connect(self.crop_map)
        
        # Віджет для відображення попереднього перегляду
        self.crop_preview = QtWidgets.QLabel()
        self.crop_preview.setMinimumSize(400, 300)
        self.crop_preview.setAlignment(QtCore.Qt.AlignCenter)
        self.crop_preview.setText("Виберіть карту для попереднього перегляду")
        self.crop_preview.setFrameStyle(QtWidgets.QFrame.Panel | QtWidgets.QFrame.Sunken)
        
        # Додаємо елементи на вкладку
        map_select_layout = QtWidgets.QHBoxLayout()
        map_select_layout.addWidget(self.crop_map_path)
        map_select_layout.addWidget(btn_select_crop_map)
        crop_layout.addLayout(map_select_layout)
        
        preview_layout = QtWidgets.QHBoxLayout()
        preview_layout.addWidget(crop_coords_group)
        preview_layout.addWidget(self.crop_preview)
        crop_layout.addLayout(preview_layout)
        
        crop_buttons_layout = QtWidgets.QHBoxLayout()
        crop_buttons_layout.addWidget(btn_preview_crop)
        crop_buttons_layout.addWidget(btn_crop)
        crop_layout.addLayout(crop_buttons_layout)
        
        # Вкладка для конвертації форматів карт
        convert_tab = QtWidgets.QWidget()
        convert_layout = QtWidgets.QVBoxLayout(convert_tab)
        
        # Вибір карти для конвертації
        self.convert_map_path = QtWidgets.QLineEdit()
        btn_select_convert_map = QtWidgets.QPushButton("Вибрати карту")
        btn_select_convert_map.clicked.connect(self.select_convert_map)
        
        # Вибір формату конвертації
        format_group = QtWidgets.QGroupBox("Формат конвертації")
        format_layout = QtWidgets.QVBoxLayout(format_group)
        
        self.convert_to_jpg = QtWidgets.QRadioButton("JPEG (менший розмір, втрата якості)")
        self.convert_to_png = QtWidgets.QRadioButton("PNG (більший розмір, без втрати якості)")
        self.convert_to_tiff = QtWidgets.QRadioButton("TIFF (геопросторовий формат)")
        self.convert_to_jpg.setChecked(True)
        
        format_layout.addWidget(self.convert_to_jpg)
        format_layout.addWidget(self.convert_to_png)
        format_layout.addWidget(self.convert_to_tiff)
        
        # Кнопка конвертації
        btn_convert = QtWidgets.QPushButton("Конвертувати карту")
        btn_convert.clicked.connect(self.convert_map)
        
        # Додаємо елементи на вкладку
        convert_select_layout = QtWidgets.QHBoxLayout()
        convert_select_layout.addWidget(self.convert_map_path)
        convert_select_layout.addWidget(btn_select_convert_map)
        convert_layout.addLayout(convert_select_layout)
        
        convert_layout.addWidget(format_group)
        convert_layout.addWidget(btn_convert)
        convert_layout.addStretch()
        
        # Додаємо вкладки
        tabs.addTab(merge_tab, "Об'єднання карт")
        tabs.addTab(crop_tab, "Обрізка карти")
        tabs.addTab(convert_tab, "Конвертація форматів")
        
        layout.addWidget(tabs)
        
        # Кнопки діалогу
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def add_maps_to_list(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Вибрати карти", str(self.map_dir),
            "Зображення (*.png *.jpg *.jpeg *.tif *.tiff)"
        )
        for f in files:
            self.map_list.addItem(f)
    
    def remove_selected_maps(self):
        for item in self.map_list.selectedItems():
            self.map_list.takeItem(self.map_list.row(item))
    
    def merge_maps(self):
        # Логіка об'єднання карт
        if self.map_list.count() < 2:
            QtWidgets.QMessageBox.warning(self, "Помилка", "Виберіть хоча б дві карти для об'єднання")
            return
            
        try:
            # Отримуємо шляхи до файлів
            files = []
            for i in range(self.map_list.count()):
                files.append(self.map_list.item(i).text())
            
            # Запитуємо ім'я для об'єднаної карти
            output_file, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "Зберегти об'єднану карту", str(self.map_dir),
                "Зображення (*.png *.jpg *.jpeg *.tif *.tiff)"
            )
            
            if not output_file:
                return
                
            # Читаємо зображення
            images = []
            for f in files:
                img = cv2.imread(f)
                if img is not None:
                    images.append(img)
            
            if not images:
                QtWidgets.QMessageBox.warning(self, "Помилка", "Не вдалося завантажити жодного зображення")
                return
            
            # Отримуємо параметри об'єднання
            horizontal = self.merge_horizontal.isChecked()
            overlap = self.overlap_value.value()
            
            # Об'єднуємо зображення
            if horizontal:
                # Знаходимо найбільшу висоту і обчислюємо загальну ширину
                max_height = max(img.shape[0] for img in images)
                total_width = sum(img.shape[1] for img in images) - overlap * (len(images) - 1)
                
                # Створюємо порожнє зображення для склеювання
                merged_image = np.zeros((max_height, total_width, 3), dtype=np.uint8)
                
                # Склеюємо зображення горизонтально
                current_x = 0
                for img in images:
                    h, w = img.shape[:2]
                    # Центруємо по вертикалі
                    y_offset = (max_height - h) // 2
                    merged_image[y_offset:y_offset+h, current_x:current_x+w] = img
                    current_x += w - overlap
            else:
                # Знаходимо найбільшу ширину і обчислюємо загальну висоту
                max_width = max(img.shape[1] for img in images)
                total_height = sum(img.shape[0] for img in images) - overlap * (len(images) - 1)
                
                # Створюємо порожнє зображення для склеювання
                merged_image = np.zeros((total_height, max_width, 3), dtype=np.uint8)
                
                # Склеюємо зображення вертикально
                current_y = 0
                for img in images:
                    h, w = img.shape[:2]
                    # Центруємо по горизонталі
                    x_offset = (max_width - w) // 2
                    merged_image[current_y:current_y+h, x_offset:x_offset+w] = img
                    current_y += h - overlap
            
            # Зберігаємо результат
            cv2.imwrite(output_file, merged_image)
            
            QtWidgets.QMessageBox.information(
                self, "Успіх",
                f"Карти об'єднано і збережено: {output_file}\n"
                f"Розмір: {merged_image.shape[1]}x{merged_image.shape[0]} пікселів"
            )
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Помилка", f"Не вдалося об'єднати карти: {e}")
    
    def select_crop_map(self):
        file, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Вибрати карту для обрізки", str(self.map_dir),
            "Зображення (*.png *.jpg *.jpeg *.tif *.tiff)"
        )
        if file:
            self.crop_map_path.setText(file)
            # Завантажуємо зображення і встановлюємо максимальні значення для спінбоксів
            try:
                img = cv2.imread(file)
                if img is not None:
                    h, w = img.shape[:2]
                    for spinbox in [self.crop_x1, self.crop_x2]:
                        spinbox.setRange(0, w)
                    for spinbox in [self.crop_y1, self.crop_y2]:
                        spinbox.setRange(0, h)
                    self.crop_x2.setValue(w)
                    self.crop_y2.setValue(h)
                    # Відображаємо попередній перегляд
                    self.preview_crop()
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "Помилка", f"Не вдалося завантажити зображення: {e}")
    
    def preview_crop(self):
        if not self.crop_map_path.text():
            QtWidgets.QMessageBox.warning(self, "Помилка", "Виберіть карту для попереднього перегляду")
            return
            
        try:
            # Завантажуємо зображення
            img = cv2.imread(self.crop_map_path.text())
            if img is None:
                QtWidgets.QMessageBox.warning(self, "Помилка", "Не вдалося завантажити зображення")
                return
                
            # Отримуємо координати обрізки
            x1 = self.crop_x1.value()
            y1 = self.crop_y1.value()
            x2 = self.crop_x2.value()
            y2 = self.crop_y2.value()
            
            # Переконуємося, що x1 < x2 та y1 < y2
            x1, x2 = min(x1, x2), max(x1, x2)
            y1, y2 = min(y1, y2), max(y1, y2)
            
            # Обрізаємо зображення
            cropped = img[y1:y2, x1:x2]
            
            # Відображаємо попередній перегляд
            h, w = cropped.shape[:2]
            rgb = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
            qimg = QtGui.QImage(rgb.data, w, h, 3 * w, QtGui.QImage.Format_RGB888)
            pixmap = QtGui.QPixmap.fromImage(qimg)
            
            # Масштабуємо, якщо потрібно
            scaled_pixmap = pixmap.scaled(
                self.crop_preview.width(),
                self.crop_preview.height(),
                QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            )
            
            self.crop_preview.setPixmap(scaled_pixmap)
            self.crop_preview.setText("")  # Очищаємо текст
            
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Помилка", f"Помилка попереднього перегляду: {e}")
    
    def crop_map(self):
        # Логіка обрізки карти
        if not self.crop_map_path.text():
            QtWidgets.QMessageBox.warning(self, "Помилка", "Виберіть карту для обрізки")
            return
            
        try:
            # Запитуємо ім'я для обрізаної карти
            output_file, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "Зберегти обрізану карту", str(self.map_dir),
                "Зображення (*.png *.jpg *.jpeg *.tif *.tiff)"
            )
            
            if not output_file:
                return
                
            # Завантажуємо зображення
            img = cv2.imread(self.crop_map_path.text())
            if img is None:
                QtWidgets.QMessageBox.warning(self, "Помилка", "Не вдалося завантажити зображення")
                return
                
            # Отримуємо координати обрізки
            x1 = self.crop_x1.value()
            y1 = self.crop_y1.value()
            x2 = self.crop_x2.value()
            y2 = self.crop_y2.value()
            
            # Переконуємося, що x1 < x2 та y1 < y2
            x1, x2 = min(x1, x2), max(x1, x2)
            y1, y2 = min(y1, y2), max(y1, y2)
            
            # Обрізаємо зображення
            cropped = img[y1:y2, x1:x2]
            
            # Зберігаємо результат
            cv2.imwrite(output_file, cropped)
            
            QtWidgets.QMessageBox.information(
                self, "Успіх",
                f"Карту обрізано і збережено: {output_file}\n"
                f"Розмір: {cropped.shape[1]}x{cropped.shape[0]} пікселів"
            )
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Помилка", f"Не вдалося обрізати карту: {e}")
    
    def select_convert_map(self):
        file, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Вибрати карту для конвертації", str(self.map_dir),
            "Зображення (*.png *.jpg *.jpeg *.tif *.tiff)"
        )
        if file:
            self.convert_map_path.setText(file)
    
    def convert_map(self):
        if not self.convert_map_path.text():
            QtWidgets.QMessageBox.warning(self, "Помилка", "Виберіть карту для конвертації")
            return
            
        try:
            # Визначаємо цільовий формат
            target_format = ".jpg"
            if self.convert_to_png.isChecked():
                target_format = ".png"
            elif self.convert_to_tiff.isChecked():
                target_format = ".tif"
            
            # Створюємо базову назву для вихідного файлу
            input_path = Path(self.convert_map_path.text())
            output_base = input_path.stem + "_converted"
            
            # Запитуємо шлях для збереження
            output_file, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "Зберегти конвертовану карту",
                str(self.map_dir / f"{output_base}{target_format}"),
                f"Зображення (*{target_format})"
            )
            
            if not output_file:
                return
                
            # Завантажуємо зображення
            img = cv2.imread(self.convert_map_path.text())
            if img is None:
                QtWidgets.QMessageBox.warning(self, "Помилка", "Не вдалося завантажити зображення")
                return
            
            # Зберігаємо в новому форматі
            if target_format == ".jpg":
                cv2.imwrite(output_file, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            elif target_format == ".png":
                cv2.imwrite(output_file, img, [cv2.IMWRITE_PNG_COMPRESSION, 9])
            else:  # .tif
                cv2.imwrite(output_file, img)
            
            QtWidgets.QMessageBox.information(self, "Успіх", f"Карту конвертовано і збережено: {output_file}")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Помилка", f"Не вдалося конвертувати карту: {e}")
            QtWidgets.QMessageBox.critical(self, "Помилка", f"Не вдалося обрізати карту: {e}")