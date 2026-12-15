"""Prepare the planar PCB colour maps from the exact-board P1/P2 photos.

Run with Python + opencv-python and NumPy. Blender only needs the resulting PNGs.
Sources: CircusCat / The Retro Web, CC BY-SA 4.0; see model/NOTES.md.
"""
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'model' / 'surfaces'
W, H = 1328, 701
# P1, P2 pixel fiducials on 1600 px versions, ordered in the same board frame.
# Lower corners are where the main shoulder line (not the PCI tips) meets the
# board's sides, extrapolated over the left screw tab and right bevel.
CORNERS = {
    'top': [(299, 412), (1502, 421), (1502, 998), (298, 994)],
    'bottom': [(1351, 375), (77, 385), (84, 986), (1350, 989)],
}


def map_face(side):
    src = cv.imread(str(ROOT / 'reference' / 'images' / f'ovislink_{side}.jpg'))
    src = cv.resize(src, (1600, round(src.shape[0] * 1600 / src.shape[1])), interpolation=cv.INTER_AREA)
    m = cv.getPerspectiveTransform(np.float32(CORNERS[side]), np.float32([(0, 0), (1328, 0), (1328, 627), (0, 627)]))
    img = cv.warpPerspective(src, m, (W, H), flags=cv.INTER_CUBIC)
    mask = np.zeros((H, W), np.uint8)
    if side == 'top':
        for x0, y0, x1, y1 in [
            (0, 250, 165, 461), (0, 459, 147, 646), (0, 182, 113, 254),
            (174, 29, 532, 222), (84, 52, 177, 139), (116, 127, 181, 186),
            (106, 229, 242, 284), (263, 222, 500, 434), (179, 451, 416, 567),
            (581, 20, 712, 170), (742, 39, 823, 123), (838, 35, 866, 181),
            (589, 272, 876, 487), (931, 157, 1306, 345), (1059, 50, 1176, 152),
            (1205, 61, 1289, 151), (203, 288, 242, 426), (240, 307, 274, 424),
        ]:
            cv.rectangle(mask, (x0, y0), (x1, y1), 255, -1)
        for x, y, r in [(52, 50, 23), (1274, 46, 24), (572, 202, 33), (469, 584, 31),
                         (561, 582, 30), (1203, 590, 32), (1291, 586, 32)]:
            cv.circle(mask, (x, y), r, 255, -1)
        # Keep the traced substrate inside the empty DIP socket.
        mask[206:300, 971:1263] = 0
    else:
        for x, y, r in [(52, 50, 22), (1274, 47, 24), (68, 212, 33), (57, 668, 32)]:
            cv.circle(mask, (x, y), r, 255, -1)
        label = [(531, 443), (934, 426), (939, 526), (533, 544)]
        matrix = cv.getPerspectiveTransform(np.float32(label), np.float32([(0, 0), (407, 0), (407, 101), (0, 101)]))
        cv.imwrite(str(OUT / 'barcode.png'), cv.warpPerspective(img, matrix, (408, 102)))
        cv.fillConvexPoly(mask, np.int32([(526, 439), (940, 420), (948, 532), (527, 550)]), 255)
    mask[626:, 143:413] = 255
    mask[625:, 1215:] = 255
    # Pads will be modelled separately from the bare beige connector laminate.
    cv.rectangle(mask, (407, 628), (1227, H - 1), 255, -1)
    filled = cv.inpaint(cv.resize(img, (664, 351)), cv.resize(mask, (664, 351), interpolation=cv.INTER_NEAREST), 4, cv.INPAINT_TELEA)
    filled = cv.resize(filled, (W, H), interpolation=cv.INTER_CUBIC)
    a = cv.GaussianBlur(mask, (9, 9), 1.7).astype(np.float32)[:, :, None] / 255
    colour = img * (1 - a) + filled * a
    if side == 'top':
        # Flash-lit original leads otherwise bleed white across the replaced
        # QFP site. Restore dark solder mask under the new geometric leads.
        q = np.zeros((H, W), np.uint8)
        cv.rectangle(q, (596, 278), (869, 479), 255, -1)
        qa = cv.GaussianBlur(q, (13, 13), 2.4).astype(np.float32)[:, :, None] / 255
        local = colour[265:493, 581:885]
        mix = qa[265:493, 581:885]
        local[:] = local * (1 - mix) + np.array([49, 88, 44]) * mix
    colour[627:, 410:1216] = (119, 157, 170)
    # Tone down direct flash and retain the characteristic green/copper contrast.
    colour = np.clip(colour * np.array([.88, .92, .93]) + (2, 3, 2), 0, 255).astype(np.uint8)
    cv.imwrite(str(OUT / f'{side}.png'), colour, [cv.IMWRITE_PNG_COMPRESSION, 8])


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for face in CORNERS:
        map_face(face)
