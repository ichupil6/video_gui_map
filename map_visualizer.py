# -*- coding: utf-8 -*-
"""
Модуль для візуалізації результатів на інтерактивній карті
"""
import csv
from pathlib import Path
import webbrowser

def visualize_results_on_map(results_csv_path, output_html=None):
    """Створює інтерактивну карту з результатами обробки"""
    try:
        import folium
        from folium.plugins import MarkerCluster, HeatMap
        
        # Визначаємо шлях для HTML файлу
        if output_html is None:
            output_html = results_csv_path.parent / "results_map.html"
        
        # Перевіряємо наявність CSV файлу
        if not results_csv_path.exists():
            print(f"Файл результатів не знайдено: {results_csv_path}")
            return False
        
        # Зчитуємо координати з CSV
        coords = []
        with open(results_csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    lat = float(row.get("lat", 0))
                    lon = float(row.get("lon", 0))
                    frame = row.get("frame", "")
                    tile = row.get("tile", "")
                    inliers = int(row.get("inliers", "0"))
                    coords.append((lat, lon, frame, tile, inliers))
                except (ValueError, TypeError):
                    continue
        
        if not coords:
            print("Немає координат для відображення")
            return False
        
        # Обчислюємо центр карти
        center_lat = sum(c[0] for c in coords) / len(coords)
        center_lon = sum(c[1] for c in coords) / len(coords)
        
        # Створюємо карту
        m = folium.Map(location=[center_lat, center_lon], zoom_start=14,
                      tiles="OpenStreetMap")
        
        # Додаємо вибір базової карти
        folium.TileLayer('openstreetmap').add_to(m)
        folium.TileLayer('Stamen Terrain').add_to(m)
        folium.TileLayer('Stamen Toner').add_to(m)
        folium.TileLayer('CartoDB positron').add_to(m)
        folium.TileLayer('CartoDB dark_matter').add_to(m)
        
        # Додаємо групу маркерів для кращої продуктивності
        marker_cluster = MarkerCluster().add_to(m)
        
        # Дані для теплової карти
        heat_data = [[lat, lon, min(inliers/100, 1.0)] for lat, lon, _, _, inliers in coords]
        
        # Додаємо теплову карту
        HeatMap(heat_data).add_to(m)
        
        # Додаємо маркери для кожної точки
        for lat, lon, frame, tile, inliers in coords:
            popup_content = f"""
            <div style="font-family: Arial, sans-serif; width: 250px;">
                <h4 style="margin-bottom: 10px; color: #2a82da;">Деталі точки</h4>
                <table style="width: 100%; border-collapse: collapse;">
                    <tr><td style="padding: 3px; font-weight: bold;">Кадр:</td><td>{frame}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">Карта:</td><td>{tile}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">Збіги:</td><td>{inliers}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">Координати:</td><td>{lat:.6f}, {lon:.6f}</td></tr>
                </table>
            </div>
            """
            
            # Іконка залежить від кількості збігів
            if inliers > 100:
                icon_color = "green"
            elif inliers > 50:
                icon_color = "blue"
            else:
                icon_color = "red"
                
            folium.Marker(
                [lat, lon],
                popup=folium.Popup(popup_content, max_width=300),
                tooltip=f"Кадр: {frame}",
                icon=folium.Icon(color=icon_color, icon="map-marker")
            ).add_to(marker_cluster)
        
        # Додаємо лінію маршруту
        points = [(lat, lon) for lat, lon, _, _, _ in coords]
        if len(points) > 1:
            folium.PolyLine(
                points,
                color="blue",
                weight=3,
                opacity=0.7,
                dash_array="5"
            ).add_to(m)
        
        # Додаємо контрол для шарів
        folium.LayerControl().add_to(m)
        
        # Зберігаємо карту як HTML файл
        m.save(str(output_html))
        print(f"Карта збережена: {output_html}")
        
        # Відкриваємо карту у браузері
        webbrowser.open(str(output_html))
        
        return str(output_html)
        
    except ImportError:
        print("Для відображення карти потрібно встановити бібліотеку folium")
        print("Встановіть командою: pip install folium")
        return False