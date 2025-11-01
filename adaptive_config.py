
# -*- coding: utf-8 -*-
"""
Адаптивна система конфігурації з автоматичним підлаштуванням параметрів
"""
import configparser
import os
import cv2
import numpy as np
from typing import Dict, Any, Optional
import json
import logging


class AdaptiveConfig:
    """Клас для управління адаптивною конфігурацією"""
    
    def __init__(self, config_file: str = 'config_adaptive.ini'):
        self.config_file = config_file
        self.config = configparser.ConfigParser()
        self.runtime_stats = {
            'processed_frames': 0,
            'avg_match_quality': 0.0,
            'avg_processing_time': 0.0,
            'current_fps': 0.0
        }
        self.load()
        self._setup_logging()
        
    def load(self):
        """Завантаження конфігурації з файлу"""
        if os.path.exists(self.config_file):
            self.config.read(self.config_file, encoding='utf-8')
        else:
            self._create_default_config()
            
    def _create_default_config(self):
        """Створення конфігурації за замовчуванням"""
        pass
    
    def _setup_logging(self):
        """Налаштування логування"""
        log_level = self.get('General', 'log_level', 'info').upper()
        logging.basicConfig(
            level=getattr(logging, log_level, logging.INFO),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger('AdaptiveConfig')
    
    def get(self, section: str, option: str, fallback: Any = None) -> Any:
        try:
            value = self.config.get(section, option)
            return self._parse_value(value)
        except (configparser.NoSectionError, configparser.NoOptionError):
            return fallback
    
    def _parse_value(self, value: str) -> Any:
        """Парсинг значення з автоматичним визначенням типу"""
        value = value.strip()
        
        if value.lower() in ('true', 'yes', '1', 'on'):
            return True
        if value.lower() in ('false', 'no', '0', 'off'):
            return False
        
        if value.lower() in ('none', 'null', 'auto'):
            return None
        
        try:
            return int(value)
        except ValueError:
            pass
        
        try:
            return float(value)
        except ValueError:
            pass
        
        if ',' in value:
            return [self._parse_value(v.strip()) for v in value.split(',')]
        
        return value
    
    def set(self, section: str, option: str, value: Any):
        """Встановлення значення параметра"""
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, option, str(value))
    
    def save(self):
        """Збереження конфігурації у файл"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            self.config.write(f)
        self.logger.info(f"Конфігурація збережена у {self.config_file}")
    
    def get_processing_mode(self) -> str:
        """Отримання режиму обробки"""
        mode = self.get('General', 'processing_mode', 'auto')
        if mode == 'auto':
            return self._detect_optimal_mode()
        return mode
    
    def _detect_optimal_mode(self) -> str:
        """Автоматичне визначення оптимального режиму"""
        try:
            if cv2.cuda.getCudaEnabledDeviceCount() > 0:
                return 'performance'
        except:
            pass
        
        if self.runtime_stats['avg_processing_time'] > 0.5:
            return 'performance'
        elif self.runtime_stats['avg_match_quality'] < 0.5:
            return 'quality'
        
        return 'balanced'
    
    def adapt_frame_skip(self, match_quality: float) -> int:
        """Адаптивне визначення кроку пропуску кадрів"""
        if not self.get('Video', 'adaptive_frame_skip', True):
            return self.get('Video', 'frame_skip', 5)
        
        min_skip = self.get('Video', 'frame_skip_min', 3)
        max_skip = self.get('Video', 'frame_skip_max', 15)
        
        optimal_skip = int(min_skip + (max_skip - min_skip) * match_quality)
        return optimal_skip
    
    def adapt_feature_count(self, frame_complexity: float) -> int:
        """Адаптивне визначення кількості точок"""
        if not self.get('Feature Detection', 'adaptive_features', True):
            return self.get('Feature Detection', 'max_features', 5000)
        
        min_features = self.get('Feature Detection', 'features_min', 1000)
        max_features = self.get('Feature Detection', 'features_max', 10000)
        
        optimal_features = int(min_features + 
                              (max_features - min_features) * frame_complexity)
        
        return optimal_features
    
    def get_detector_params(self) -> Dict[str, Any]:
        """Отримання параметрів детектора ознак"""
        detector_type = self.get('Feature Detection', 'detector_type', 'SIFT')
        
        if detector_type == 'auto':
            detector_type = self._select_best_detector()
        
        params = {
            'type': detector_type,
            'max_features': self.get('Feature Detection', 'max_features', 5000)
        }
        
        if detector_type == 'SIFT':
            params.update({
                'contrastThreshold': self.get('Feature Detection', 
                                             'sift_contrast_threshold', 0.04),
                'edgeThreshold': self.get('Feature Detection', 
                                         'sift_edge_threshold', 10),
                'sigma': self.get('Feature Detection', 'sift_sigma', 1.6)
            })
        elif detector_type == 'ORB':
            params.update({
                'scaleFactor': self.get('Feature Detection', 
                                       'orb_scale_factor', 1.2),
                'nlevels': self.get('Feature Detection', 'orb_nlevels', 8),
                'edgeThreshold': self.get('Feature Detection', 
                                         'orb_edge_threshold', 31)
            })
        elif detector_type == 'AKAZE':
            params.update({
                'threshold': self.get('Feature Detection', 
                                     'akaze_threshold', 0.001)
            })
        
        return params
    
    def _select_best_detector(self) -> str:
        """Автоматичний вибір найкращого детектора"""
        mode = self.get_processing_mode()
        
        if mode == 'performance':
            return 'ORB'
        elif mode == 'quality':
            return 'SIFT'
        else:
            return 'AKAZE'
    
    def check_frame_quality(self, frame: np.ndarray) -> Dict[str, Any]:
        """Перевірка якості кадру"""
        quality = {
            'is_good': True,
            'blur_score': 0.0,
            'exposure_ok': True,
            'reasons': []
        }
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        if self.get('Quality Control', 'blur_detection', True):
            blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
            quality['blur_score'] = blur_score
            
            blur_threshold = self.get('Quality Control', 'blur_threshold', 100.0)
            if blur_score < blur_threshold:
                quality['is_good'] = False
                quality['reasons'].append(f'Розмитий кадр (score: {blur_score:.2f})')
        
        if self.get('Quality Control', 'exposure_check', True):
            mean_brightness = np.mean(gray)
            over_threshold = self.get('Quality Control', 
                                     'overexposure_threshold', 250)
            under_threshold = self.get('Quality Control', 
                                      'underexposure_threshold', 20)
            
            if mean_brightness > over_threshold:
                quality['is_good'] = False
                quality['exposure_ok'] = False
                quality['reasons'].append('Надекспозиція')
            elif mean_brightness < under_threshold:
                quality['is_good'] = False
                quality['exposure_ok'] = False
                quality['reasons'].append('Недоекспозиція')
        
        return quality
    
    def preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """Попередня обробка кадру згідно з налаштуваннями"""
        result = frame.copy()
        
        # Масштабування
        if self.get('Image Processing', 'adaptive_scaling', True):
            scale = self.get('Image Processing', 'scale_factor', 1.0)
            if scale != 1.0:
                h, w = result.shape[:2]
                result = cv2.resize(result, (int(w * scale), int(h * scale)))
        
        # CLAHE
        if self.get('Image Processing', 'clahe_enabled', True):
            lab = cv2.cvtColor(result, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            
            clip_limit = self.get('Image Processing', 'clahe_clip_limit', 2.0)
            tile_size = self.get('Image Processing', 'clahe_tile_size', 8)
            
            clahe = cv2.createCLAHE(clipLimit=clip_limit, 
                                   tileGridSize=(tile_size, tile_size))
            l = clahe.apply(l)
            
            lab = cv2.merge([l, a, b])
            result = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        
        # Фільтрація шумів
        if self.get('Image Processing', 'bilateral_filter', True):
            d = self.get('Image Processing', 'bilateral_d', 9)
            sigma_color = self.get('Image Processing', 'bilateral_sigma_color', 75)
            sigma_space = self.get('Image Processing', 'bilateral_sigma_space', 75)
            result = cv2.bilateralFilter(result, d, sigma_color, sigma_space)
        
        # Різкість
        if self.get('Image Processing', 'sharpening', False):
            kernel_size = self.get('Image Processing', 'sharpen_kernel_size', 3)
            strength = self.get('Image Processing', 'sharpen_strength', 1.5)
            
            kernel = np.array([[-1, -1, -1],
                              [-1, 9 * strength, -1],
                              [-1, -1, -1]]) / strength
            result = cv2.filter2D(result, -1, kernel)
        
        return result
    
    def update_runtime_stats(self, stats: Dict[str, float]):
        """Оновлення статистики виконання"""
        for key, value in stats.items():
            if key in self.runtime_stats:
                alpha = 0.1
                self.runtime_stats[key] = (alpha * value + 
                                          (1 - alpha) * self.runtime_stats[key])
    
    def get_optimization_suggestions(self) -> list:
        """Отримання рекомендацій для оптимізації"""
        suggestions = []
        
        if self.runtime_stats['current_fps'] < self.get('Performance', 'min_fps', 10):
            suggestions.append('Зменшити якість обробки або frame_skip')
        
        if self.runtime_stats['avg_match_quality'] < 0.5:
            suggestions.append('Збільшити кількість точок або покращити якість відео')
        
        if self.runtime_stats['avg_processing_time'] > 1.0:
            suggestions.append('Увімкнути GPU прискорення або зменшити розмір кадрів')
        
        return suggestions
    
    def export_to_json(self, output_file: str):
        """Експорт конфігурації у JSON"""
        config_dict = {}
        for section in self.config.sections():
            config_dict[section] = dict(self.config.items(section))
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(config_dict, f, indent=4, ensure_ascii=False)
        
        self.logger.info(f"Конфігурація експортована у {output_file}")
    
    def __repr__(self):
        return f"AdaptiveConfig(file='{self.config_file}', mode='{self.get_processing_mode()}')"
