# -*- coding: utf-8 -*-
"""
Витяг кадрів із 1080p відео з адаптивними налаштуваннями.
"""
import cv2, argparse
from pathlib import Path
from datetime import timedelta

# Імпортуємо адаптивну конфігурацію
try:
    from adaptive_config import AdaptiveConfig
    
    HAS_ADAPTIVE_CONFIG = True
except ImportError:
    HAS_ADAPTIVE_CONFIG = False


def hhmmss(ms):
    td = timedelta(milliseconds=ms)
    total_seconds = int(td.total_seconds())
    h = total_seconds // 3600
    m = (total_seconds % 3600) // 60
    s = total_seconds % 60
    ms_rem = int(ms % 1000)
    return f"{h:02d}{m:02d}{s:02d}_{ms_rem:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--video", required=True)
    ap.add_argument("-o", "--outdir", default="query")
    ap.add_argument("--every", type=float, default=0.5)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--adaptive", action="store_true", help="Використовувати адаптивну конфігурацію")
    ap.add_argument("--config", default="config_adaptive.ini", help="Файл адаптивної конфігурації")
    args = ap.parse_args()
    
    out = Path(args.outdir);
    out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened(): raise SystemExit("Не вдалося відкрити відео")
    
    # Ініціалізуємо адаптивну конфігурацію, якщо потрібно
    adaptive_config = None
    if args.adaptive and HAS_ADAPTIVE_CONFIG:
        adaptive_config = AdaptiveConfig(args.config)
        print(f"✅ Використовується адаптивна конфігурація: {args.config}")
        print(f"   Режим: {adaptive_config.get_processing_mode()}")
    
    step_ms = int(args.every * 1000)
    frame_count = 0
    saved_count = 0
    
    while True:
        pos_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
        ok, frame = cap.read()
        if not ok: break
        
        frame_count += 1
        
        # Перевірка якості кадру, якщо використовується адаптивна конфігурація
        if adaptive_config and adaptive_config.get('Quality Control', 'quality_check', True):
            quality = adaptive_config.check_frame_quality(frame)
            if not quality['is_good']:
                print(f"⚠️ Кадр {frame_count} пропущено: {', '.join(quality['reasons'])}")
                cap.set(cv2.CAP_PROP_POS_MSEC, pos_ms + step_ms)
                continue
        
        # Попередня обробка кадру
        if adaptive_config:
            frame = adaptive_config.preprocess_frame(frame)
        elif args.scale != 1.0:
            h, w = frame.shape[:2]
            frame = cv2.resize(frame, (int(w * args.scale), int(h * args.scale)), cv2.INTER_AREA)
        
        name = out / f"frame_{hhmmss(pos_ms)}.jpg"
        cv2.imwrite(str(name), frame)
        saved_count += 1
        
        if saved_count % 10 == 0:
            print(f"✅ Збережено {saved_count} кадрів...")
        
        if args.limit and saved_count >= args.limit:
            break
        
        cap.set(cv2.CAP_PROP_POS_MSEC, pos_ms + step_ms)
    
    cap.release()
    print(f"🎬 Завершено! Оброблено {frame_count} кадрів, збережено {saved_count}")


if __name__ == "__main__":
    main()