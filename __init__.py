# -*- coding: utf-8 -*-
"""
Модуль відтворення відео з функцією плавного програвання та перемотування
"""

import cv2
import time
import numpy as np
from pathlib import Path
from threading import Thread, Event, Lock
from queue import Queue, Empty

from PySide6 import QtCore, QtWidgets, QtGui


class VideoPosition:
    """Клас для управління позицією відео"""
    
    def __init__(self):
        self.current_pos_ms = 0
        self.fps = 0
        self.frame_interval_ms = 0
        self.total_frames = 0
        self.total_duration_ms = 0
        self._lock = Lock()
    
    def initialize(self, cap):
        """Ініціалізує позицію на основі відеокапчури"""
        with self._lock:
            self.fps = cap.get(cv2.CAP_PROP_FPS)
            if self.fps <= 0:
                self.fps = 30
            self.frame_interval_ms = 1000 / self.fps
            self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self.total_duration_ms = (self.total_frames / self.fps) * 1000
            self.current_pos_ms = 0
    
    def update(self, pos_ms):
        """Оновлює поточну позицію"""
        with self._lock:
            self.current_pos_ms = pos_ms
    
    def get_percent(self):
        """Повертає поточну позицію у відсотках"""
        if self.total_duration_ms <= 0:
            return 0
        return (self.current_pos_ms / self.total_duration_ms) * 100
    
    def set_percent(self, percent):
        """Встановлює позицію за відсотками"""
        if self.total_duration_ms <= 0:
            return 0
        pos_ms = (percent / 100.0) * self.total_duration_ms
        return max(0, min(pos_ms, self.total_duration_ms - 100))
    
    def seek_relative(self, offset_ms):
        """Обчислює нову позицію для відносного перемотування"""
        with self._lock:
            new_pos_ms = max(0, self.current_pos_ms + offset_ms)
            if self.total_duration_ms > 0:
                new_pos_ms = min(new_pos_ms, self.total_duration_ms - 100)
            return new_pos_ms


class FrameBuffer:
    """Клас для управління буфером кадрів"""
    
    def __init__(self, buffer_size=30):
        self.buffer = Queue(maxsize=buffer_size)
        self._lock = Lock()
    
    def put(self, frame, pos_ms):
        """Додає кадр до буфера"""
        try:
            self.buffer.put((frame, pos_ms), block=False)
        except:
            pass
    
    def get(self, timeout=1.0):
        """Отримує кадр з буфера"""
        try:
            return self.buffer.get(timeout=timeout)
        except Empty:
            return None
    
    def clear(self):
        """Очищає буфер"""
        with self._lock:
            while not self.buffer.empty():
                try:
                    self.buffer.get_nowait()
                except Empty:
                    break
    
    def size(self):
        """Повертає поточний розмір буфера"""
        return self.buffer.qsize()
    
    def is_full(self):
        """Перевіряє, чи буфер заповнений"""
        return self.size() >= self.buffer.maxsize


class BufferedVideoPlayer:
    """Клас для буферизованого відтворення відео з плавним відтворенням"""
    
    def __init__(self, buffer_size=30):
        """Ініціалізує відеоплеєр з буфером"""
        self.source = None
        self.cap = None
        self.buffer = FrameBuffer(buffer_size)
        self.position = VideoPosition()
        
        self.is_playing = False
        self.stop_event = Event()
        self.buffer_thread = None
        self.play_thread = None
        self.last_frame = None
        
        self.frame_callback = None
    
    def open(self, source):
        """Відкриває відеофайл або джерело"""
        self.close()
        
        self.source = source
        self.cap = cv2.VideoCapture(source)
        
        if not self.cap.isOpened():
            return False
        
        self.position.initialize(self.cap)
        return True
    
    def start_buffering(self):
        """Запускає процес буферизації кадрів у фоновому потоці"""
        if self.cap is None or not self.cap.isOpened():
            return False
        
        if self.buffer_thread and self.buffer_thread.is_alive():
            return True
        
        self.stop_event.clear()
        self.buffer_thread = Thread(target=self._buffer_frames, daemon=True)
        self.buffer_thread.start()
        return True
    
    def _buffer_frames(self):
        """Фоновий процес буферизації кадрів"""
        while not self.stop_event.is_set():
            if self.buffer.is_full():
                time.sleep(0.01)
                continue
            
            ret, frame = self.cap.read()
            
            if not ret:
                if self.source is not None and isinstance(self.source, str):
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                else:
                    break
            
            current_pos = int(self.cap.get(cv2.CAP_PROP_POS_MSEC))
            self.buffer.put(frame, current_pos)
    
    def play(self):
        """Починає відтворення відео"""
        if self.cap is None or not self.cap.isOpened() or self.is_playing:
            return False
        
        self.is_playing = True
        self.start_buffering()
        self.play_thread = Thread(target=self._play_video, daemon=True)
        self.play_thread.start()
        return True
    
    def _play_video(self):
        """Фоновий процес відтворення відео"""
        last_time = time.time() * 1000
        
        while self.is_playing and not self.stop_event.is_set():
            frame_data = self.buffer.get(timeout=1.0)
            if frame_data is None:
                if not self.buffer_thread.is_alive():
                    break
                continue
            
            frame, pos_ms = frame_data
            self.position.update(pos_ms)
            
            current_time = time.time() * 1000
            elapsed = current_time - last_time
            sleep_time = max(0, self.position.frame_interval_ms - elapsed)
            
            if sleep_time > 0:
                time.sleep(sleep_time / 1000.0)
            
            last_time = time.time() * 1000
            self.last_frame = frame
            
            if self.frame_callback:
                self.frame_callback(frame)
    
    def pause(self):
        """Призупиняє відтворення відео"""
        self.is_playing = False
        if self.play_thread:
            self.play_thread.join(timeout=1.0)
            self.play_thread = None
    
    def seek_relative(self, offset_ms):
        """Здійснює відносне перемотування відео"""
        if self.cap is None:
            return
        
        self.buffer.clear()
        new_pos_ms = self.position.seek_relative(offset_ms)
        self._seek_to_position(new_pos_ms)
    
    def seek(self, pos_ms):
        """Встановлює абсолютну позицію відтворення"""
        if self.cap is None:
            return
        
        self.buffer.clear()
        pos_ms = max(0, min(pos_ms, self.position.total_duration_ms - 100))
        self._seek_to_position(pos_ms)
    
    def _seek_to_position(self, pos_ms):
        """Допоміжний метод для встановлення позиції та оновлення кадру"""
        self.cap.set(cv2.CAP_PROP_POS_MSEC, pos_ms)
        self.position.update(pos_ms)
        
        ret, frame = self.cap.read()
        if ret and self.frame_callback:
            self.last_frame = frame
            self.frame_callback(frame)
    
    def get_position_percent(self):
        """Повертає поточну позицію у відсотках"""
        return self.position.get_percent()
    
    def set_position_percent(self, percent):
        """Встановлює позицію відтворення у відсотках"""
        pos_ms = self.position.set_percent(percent)
        self.seek(pos_ms)
    
    @property
    def current_pos_ms(self):
        """Поточна позиція у мілісекундах"""
        return self.position.current_pos_ms
    
    @property
    def total_duration_ms(self):
        """Загальна тривалість у мілісекундах"""
        return self.position.total_duration_ms
    
    @property
    def fps(self):
        """Кількість кадрів на секунду"""
        return self.position.fps
    
    def close(self):
        """Закриває відеофайл та звільняє ресурси"""
        self.is_playing = False
        self.stop_event.set()
        
        if self.buffer_thread:
            self.buffer_thread.join(timeout=1.0)
            self.buffer_thread = None
        
        if self.play_thread:
            self.play_thread.join(timeout=1.0)
            self.play_thread = None
        
        if self.cap:
            self.cap.release()
            self.cap = None
        
        self.buffer.clear()

# ... existing code ...
