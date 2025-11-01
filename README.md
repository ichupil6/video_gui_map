# UAV Optical Navigation — PRO (Video/Camera + Advanced map.csv)

Windows 11 • Python 3.10–3.13 • PySide6 + OpenCV + GDAL + pyproj

## Нове у PRO-версії
- 🖼️ Візуальний попередній перегляд у діалозі створення `map.csv`.
- 🛰️ Автозаповнення кутів із GeoTIFF (GDAL).
- ➕ Кілька тайлів за один раз (кілька рядків у `map.csv`).
- 🌍 Перемикання систем координат (WGS84 / UTM / Gauss‑Krüгер), зберігаємо у WGS84.

## Встановлення
```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install PySide6 opencv-contrib-python numpy pillow pyproj gdal
```

## Запуск
```bat
python main.py
```
