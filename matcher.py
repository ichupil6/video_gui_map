# -*- coding: utf-8 -*-
import cv2
import numpy as np

def _resize_long_side(im, long_side=1280):
    h, w = im.shape[:2]
    if max(h,w) <= long_side:
        return im, 1.0
    if h >= w:
        scale = long_side / float(h)
        nh, nw = long_side, int(w*scale)
    else:
        scale = long_side / float(w)
        nh, nw = int(h*scale), long_side
    out = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA)
    return out, scale

def _detect_and_describe(img, max_keypoints=4000):
    sift = cv2.SIFT_create(nfeatures=max_keypoints)
    kpts, desc = sift.detectAndCompute(img, None)
    return kpts, desc

def _match(descQ, descT, ratio=0.75):
    index_params = dict(algorithm=1, trees=5)  # FLANN KDTree
    search_params = dict(checks=64)
    flann = cv2.FlannBasedMatcher(index_params, search_params)
    knn = flann.knnMatch(descQ, descT, k=2)
    good = []
    for m,n in knn:
        if m.distance < ratio*n.distance:
            good.append(m)
    return good

def _corners(img_shape):
    h, w = img_shape[:2]
    return np.float32([[0,0],[w,0],[w,h],[0,h]])

def process_frame_against_tiles(frame_bgr, tiles, long_side=1280, ratio=0.75, ransac_thr=3.0, min_inliers=25):
    f_small, sF = _resize_long_side(frame_bgr, long_side)
    grayF = cv2.cvtColor(f_small, cv2.COLOR_BGR2GRAY)
    kF, dF = _detect_and_describe(grayF)
    if dF is None or len(kF) < 8:
        return None

    f_corners_small = _corners(f_small.shape)

    best = None
    best_inl = 0

    for tile in tiles:
        t_small, sT = _resize_long_side(tile.img, long_side)
        grayT = cv2.cvtColor(t_small, cv2.COLOR_BGR2GRAY)
        kT, dT = _detect_and_describe(grayT)
        if dT is None or len(kT) < 8:
            continue

        matches = _match(dF, dT, ratio=ratio)
        if len(matches) < 8:
            continue

        ptsF = np.float32([kF[m.queryIdx].pt for m in matches])
        ptsT = np.float32([kT[m.trainIdx].pt for m in matches])

        H, mask = cv2.findHomography(ptsF, ptsT, cv2.RANSAC, ransac_thr)
        if H is None:
            continue
        inliers = int(mask.sum()) if mask is not None else 0
        if inliers < min_inliers:
            continue

        poly_on_tile_small = cv2.perspectiveTransform(f_corners_small.reshape(-1,1,2), H).reshape(-1,2)
        poly_on_tile = (poly_on_tile_small / sT).astype(np.float32)

        overlay = tile.img.copy()
        pts = poly_on_tile.astype(int).reshape(-1,1,2)
        cv2.polylines(overlay, [pts], isClosed=True, color=(0,255,0), thickness=3)
        cv2.putText(overlay, f"inliers={inliers}", (15,30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,255,0), 2, cv2.LINE_AA)

        if inliers > best_inl:
            best = (tile, inliers, poly_on_tile, overlay)
            best_inl = inliers

    return best
