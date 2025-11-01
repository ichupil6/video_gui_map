# -*- coding: utf-8 -*-
"""
Діалог для завантаження карт з онлайн-сервісів
"""
import os
import tempfile
from pathlib import Path

import requests
from PySide6 import QtWidgets, QtCore, QtWebEngineWidgets


class WebMapDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, map_dir=None):
        super().__init__(parent)
        self.setWindowTitle("Завантаження карти з онлайн-сервісів")
        self.resize(1000, 700)
        self.map_dir = map_dir or Path(".")
        
        # Створюємо тимчасовий файл для HTML
        self.temp_html = tempfile.NamedTemporaryFile(suffix=".html", delete=False)
        self.temp_html_path = Path(self.temp_html.name)
        
        # Основний лейаут
        layout = QtWidgets.QVBoxLayout(self)
        
        # Вибір сервісу
        service_layout = QtWidgets.QHBoxLayout()
        service_layout.addWidget(QtWidgets.QLabel("Сервіс:"))
        self.cmb_service = QtWidgets.QComboBox()
        self.cmb_service.addItems(["OpenStreetMap", "Google Maps (Satellite)", "Bing Maps"])
        service_layout.addWidget(self.cmb_service)
        
        # Пошук
        search_layout = QtWidgets.QHBoxLayout()
        search_layout.addWidget(QtWidgets.QLabel("Пошук:"))
        self.ed_search = QtWidgets.QLineEdit()
        self.ed_search.returnPressed.connect(self.on_search)
        search_layout.addWidget(self.ed_search)
        self.btn_search = QtWidgets.QPushButton("🔍 Пошук")
        self.btn_search.clicked.connect(self.on_search)
        search_layout.addWidget(self.btn_search)
        
        # Верхня панель
        top_panel = QtWidgets.QHBoxLayout()
        top_panel.addLayout(service_layout)
        top_panel.addLayout(search_layout)
        layout.addLayout(top_panel)
        
        # Веб-переглядач
        self.web_view = QtWebEngineWidgets.QWebEngineView()
        layout.addWidget(self.web_view)
        
        # Координати вибраної області
        coords_group = QtWidgets.QGroupBox("Координати вибраної області")
        coords_layout = QtWidgets.QFormLayout(coords_group)
        
        self.ed_north = QtWidgets.QDoubleSpinBox()
        self.ed_south = QtWidgets.QDoubleSpinBox()
        self.ed_east = QtWidgets.QDoubleSpinBox()
        self.ed_west = QtWidgets.QDoubleSpinBox()
        
        # Налаштування спінбоксів
        for spinbox in [self.ed_north, self.ed_south, self.ed_east, self.ed_west]:
            spinbox.setRange(-180, 180)
            spinbox.setDecimals(8)
            spinbox.setSingleStep(0.00001)
        
        coords_layout.addRow("Північна широта:", self.ed_north)
        coords_layout.addRow("Південна широта:", self.ed_south)
        coords_layout.addRow("Східна довгота:", self.ed_east)
        coords_layout.addRow("Західна довгота:", self.ed_west)
        
        # Назва файлу
        file_layout = QtWidgets.QHBoxLayout()
        file_layout.addWidget(QtWidgets.QLabel("Назва файлу:"))
        self.ed_filename = QtWidgets.QLineEdit("map_download.png")
        file_layout.addWidget(self.ed_filename)
        
        # Кнопки
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        
        # Нижня панель
        bottom_panel = QtWidgets.QVBoxLayout()
        bottom_panel.addWidget(coords_group)
        bottom_panel.addLayout(file_layout)
        bottom_panel.addWidget(buttons)
        layout.addLayout(bottom_panel)
        
        # Завантажуємо початкову карту
        self.load_initial_map()
        
        # Підключаємо JavaScript для взаємодії з картою
        self.web_view.loadFinished.connect(self.on_page_loaded)
        
    def load_initial_map(self):
        """Завантажує початкову карту"""
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8" />
            <title>Вибір області карти</title>
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <link rel="stylesheet" href="https://unpkg.com/leaflet@1.7.1/dist/leaflet.css" />
            <script src="https://unpkg.com/leaflet@1.7.1/dist/leaflet.js"></script>
            <style>
                body { margin: 0; padding: 0; }
                #map { position: absolute; top: 0; bottom: 0; width: 100%; }
                .info { padding: 6px 8px; background: white; background: rgba(255,255,255,0.8); box-shadow: 0 0 15px rgba(0,0,0,0.2); border-radius: 5px; }
                .info h4 { margin: 0 0 5px; color: #777; }
            </style>
        </head>
        <body>
            <div id="map"></div>
            <script>
                var map = L.map('map').setView([50.45, 30.52], 13);
                
                // Базові шари
                var osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                    maxZoom: 19,
                    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                });
                
                var googleSat = L.tileLayer('https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}', {
                    maxZoom: 20,
                    attribution: '&copy; Google'
                });
                
                var bingMaps = L.tileLayer('https://t{s}.ssl.ak.dynamic.tiles.virtualearth.net/comp/ch/{q}?mkt=en-GB&it=G,L&shading=hill&og=66&n=z', {
                    subdomains: [0, 1, 2, 3, 4, 5, 6, 7],
                    attribution: '&copy; <a href="https://www.bing.com/maps">Bing Maps</a>',
                    maxZoom: 21,
                    q: function(data) {
                        var key = "0123456789ABCDEF";
                        var x = data.x;
                        var y = data.y;
                        var z = data.z;
                        var q = "";
                        for (var i = z; i > 0; i--) {
                            var digit = 0;
                            var mask = 1 << (i - 1);
                            if ((x & mask) !== 0) digit += 1;
                            if ((y & mask) !== 0) digit += 2;
                            q += key[digit];
                        }
                        return q;
                    }
                });
                
                // Додаємо OSM як базовий шар
                osm.addTo(map);
                
                // Прямокутник для вибору області
                var rectangle = null;
                var bounds = null;
                
                // Функція для оновлення координат
                function updateCoords() {
                    if (bounds) {
                        window.pywebview.api.update_coords(
                            bounds.getNorth(),
                            bounds.getSouth(),
                            bounds.getEast(),
                            bounds.getWest()
                        );
                    }
                }
                
                // Обробник для створення прямокутника
                map.on('mousedown', function(e) {
                    if (rectangle) {
                        map.removeLayer(rectangle);
                    }
                    
                    var startPoint = e.latlng;
                    
                    function onMouseMove(e) {
                        if (rectangle) {
                            map.removeLayer(rectangle);
                        }
                        
                        bounds = L.latLngBounds(startPoint, e.latlng);
                        rectangle = L.rectangle(bounds, {color: "#ff7800", weight: 1});
                        rectangle.addTo(map);
                        
                        updateCoords();
                    }
                    
                    function onMouseUp(e) {
                        map.off('mousemove', onMouseMove);
                        map.off('mouseup', onMouseUp);
                    }
                    
                    map.on('mousemove', onMouseMove);
                    map.on('mouseup', onMouseUp);
                });
                
                // Функція для зміни базового шару
                function changeBaseLayer(layerName) {
                    map.eachLayer(function(layer) {
                        map.removeLayer(layer);
                    });
                    
                    if (layerName === 'osm') {
                        osm.addTo(map);
                    } else if (layerName === 'google') {
                        googleSat.addTo(map);
                    } else if (layerName === 'bing') {
                        bingMaps.addTo(map);
                    }
                    
                    if (rectangle) {
                        rectangle.addTo(map);
                    }
                }
                
                // Функція для пошуку місця
                function searchLocation(query) {
                    fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}`)
                        .then(response => response.json())
                        .then(data => {
                            if (data && data.length > 0) {
                                var result = data[0];
                                var lat = parseFloat(result.lat);
                                var lon = parseFloat(result.lon);
                                map.setView([lat, lon], 14);
                            } else {
                                alert('Місце не знайдено');
                            }
                        })
                        .catch(error => {
                            console.error('Помилка пошуку:', error);
                            alert('Помилка пошуку');
                        });
                }
                
                // Експортуємо функції для виклику з Python
                window.changeBaseLayer = changeBaseLayer;
                window.searchLocation = searchLocation;
            </script>
        </body>
        </html>
        """
        
        # Записуємо HTML у тимчасовий файл
        with open(self.temp_html_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        # Завантажуємо HTML у веб-переглядач
        self.web_view.load(QtCore.QUrl.fromLocalFile(str(self.temp_html_path)))
    
    def on_page_loaded(self):
        """Викликається після завантаження сторінки"""
        # Підключаємо JavaScript для взаємодії з картою
        self.web_view.page().runJavaScript("""
            // Створюємо канал для комунікації з Python
            new QWebChannel(qt.webChannelTransport, function(channel) {
                window.pywebview = channel.objects.pywebview;
            });
        """)
        
        # Підключаємо обробник зміни сервісу
        self.cmb_service.currentIndexChanged.connect(self.on_service_changed)
    
    def on_service_changed(self, index):
        """Обробляє зміну картографічного сервісу"""
        if index == 0:  # OpenStreetMap
            self.web_view.page().runJavaScript("changeBaseLayer('osm');")
        elif index == 1:  # Google Maps
            self.web_view.page().runJavaScript("changeBaseLayer('google');")
        elif index == 2:  # Bing Maps
            self.web_view.page().runJavaScript("changeBaseLayer('bing');")
    
    def on_search(self):
        """Обробляє пошук місця"""
        query = self.ed_search.text().strip()
        if query:
            js_code = f"searchLocation('{query}');"
            self.web_view.page().runJavaScript(js_code)
    
    def get_selected_bounds(self):
        """Повертає координати вибраної області"""
        return {
            'north': self.ed_north.value(),
            'south': self.ed_south.value(),
            'east': self.ed_east.value(),
            'west': self.ed_west.value()
        }
    
    def download_map_image(self):
        """Завантажує зображення карти для вибраної області"""
        bounds = self.get_selected_bounds()
        
        # Визначаємо URL для завантаження карти залежно від вибраного сервісу
        service_index = self.cmb_service.currentIndex()
        
        # Розмір зображення (можна зробити налаштовуваним)
        width = 1280
        height = 1024
        
        # Формуємо URL для Static Map API
        if service_index == 0:  # OpenStreetMap (використовуємо MapBox Static API)
            # Для MapBox потрібен API ключ, тому використовуємо альтернативу
            url = f"https://static-maps.yandex.ru/1.x/?ll={(bounds['east'] + bounds['west'])/2},{(bounds['north'] + bounds['south'])/2}&spn={(bounds['east'] - bounds['west'])/2},{(bounds['north'] - bounds['south'])/2}&l=map&size={width},{height}"
        elif service_index == 1:  # Google Maps
            # Для Google Maps потрібен API ключ, тому використовуємо альтернативу
            url = f"https://static-maps.yandex.ru/1.x/?ll={(bounds['east'] + bounds['west'])/2},{(bounds['north'] + bounds['south'])/2}&spn={(bounds['east'] - bounds['west'])/2},{(bounds['north'] - bounds['south'])/2}&l=sat&size={width},{height}"
        elif service_index == 2:  # Bing Maps
            # Для Bing Maps потрібен API ключ, тому використовуємо альтернативу
            url = f"https://static-maps.yandex.ru/1.x/?ll={(bounds['east'] + bounds['west'])/2},{(bounds['north'] + bounds['south'])/2}&spn={(bounds['east'] - bounds['west'])/2},{(bounds['north'] - bounds['south'])/2}&l=sat,skl&size={width},{height}"
        
        try:
            # Завантажуємо зображення
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            # Зберігаємо зображення
            filename = self.ed_filename.text().strip()
            if not filename:
                filename = "map_download.png"
            
            # Додаємо розширення, якщо його немає
            if not any(filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.tif', '.tiff']):
                filename += ".png"
            
            # Шлях для збереження
            save_path = self.map_dir / filename
            
            # Зберігаємо зображення
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            return str(save_path)
        
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Помилка завантаження", f"Не вдалося завантажити карту: {e}")
            return None
    
    def closeEvent(self, event):
        """Видаляємо тимчасовий файл при закритті"""
        try:
            if self.temp_html_path.exists():
                os.unlink(self.temp_html_path)
        except Exception:
            pass
        super().closeEvent(event)