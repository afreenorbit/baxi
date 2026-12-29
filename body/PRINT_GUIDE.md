# BAXI shell: print guide

This is an earlier, smaller design than [the body we printed](../README.md#baxis-body-designed-then-3d-printed). Make its files first:

```powershell
pip install "manifold3d<4" trimesh numpy pillow
python body/build_shell.py
```

Assembled size: about 158 mm wide (with arms), 108 mm deep, 194 mm tall.
Fits any printer with a bed of 180 x 180 mm or larger.

| File (in stl/) | Qty | Material |
|---|---|---|
| 1_body_front | 1 | White PETG |
| 2_body_back | 1 | White PETG |
| 3_base | 1 | White PETG |
| 4_head_front | 1 | White PETG or PLA |
| 5_head_back | 1 | White PETG or PLA |
| 6_neck_core | 1 | Any PETG or PLA |
| 7_neck_ring_TRANSLUCENT | 1 | Translucent or natural PETG |
| 8_lcd_strap_PRINT_2 | 2 | Any |

Orientation: the files are already laid out for printing. Do not rotate them.

Settings: 0.4 mm nozzle, 0.2 mm layers, 3 walls, 20% infill.
Supports: tree supports ON for parts 1, 2, 4, 5 (for the inner posts).
Neck ring: 2 walls, 100% infill, no supports.

## Hardware
- M3 self-tapping screws: 4 x 12 mm for the body base; 5 x 16 mm for the seams (2 body, 3 head)
- M2.5 self-tapping screws: 4 x 6 mm for the Pi, 4 x 8 mm for the LCD straps
- M2 x 6 mm self-tapping screws: 2 for the PIR
- 4 rubber feet, hot glue for the speaker

## Assembly order
1. Screw the Pi to the base (USB-C edge towards the back).
2. Fix the PIR on its 2 posts in body_front, dome through the hole.
3. Press the speaker into its cup and fix with hot glue.
4. Wrap the 12 LEDs around neck_core, wires through its slot. Feed all head wires through the core.
5. Close body_front and body_back around the core's lower flange, with the seam screws.
6. Lower the body onto the base and fix with the 4 screws from underneath.
7. Slide the translucent ring down over the core until it sits on the body.
8. Fix the LCD behind the window with the 2 straps: centre the screen in the window, then tighten.
9. Close head_front and head_back around the core's top flange, with the 3 seam screws.

To change a size, edit the settings at the top of build_shell.py and run it again.
