"""Provisional SH1106 module geometry, mm from the midpoint of its top edge.

Front view, +Y down. Check oled-fit.svg against the actual module before fab.
The pictured header is further from the edge than the HS13L01W2C01 drawing.
"""
NAME = 'OLED_SH1106_1.3in_1x04_P2.54mm'
WIDTH, HEIGHT = 35.4, 33.5
HOLES = [(x, y) for y in (2.5, 31) for x in (-15.2, 15.2)]
DRILL = 3.2
HEADER_Y = 3.5
PINS = [(-3.81, 'GND'), (-1.27, '+3.3V'), (1.27, 'OLED_SCL'), (3.81, 'OLED_SDA')]
ACTIVE_Y = 14.7
ACTIVE = (29.42, 14.7)
WINDOW = (32, 18)


def write_footprint(directory):
    directory.mkdir(exist_ok=True)
    parts = [f'''(footprint "{NAME}"
  (version 20241229)
  (generator "MesoShatter")
  (layer "F.Cu")
  (descr "Draft 1.3 inch SH1106, 4-pin vertical, GND 3V3 SCL SDA. Verify against oled-fit.svg.")
  (attr through_hole)
  (property "Reference" "REF**" (at 0 -1.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "{NAME}" (at 0 26) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))''']
    # Opposite-side PTH leads occupy the area under the raised display.
    for layer, margin in [('F.Fab', 0), ('F.CrtYd', .5)]:
        edge = WIDTH/2 + margin
        parts.append(f'  (fp_rect (start {-edge:g} {-margin:g}) (end {edge:g} {HEIGHT+margin:g}) '
                     f'(stroke (width 0.1) (type default)) (fill none) (layer "{layer}"))')
    w, h = ACTIVE
    parts.append(f'  (fp_rect (start {-w/2:g} {ACTIVE_Y-h/2:g}) (end {w/2:g} {ACTIVE_Y+h/2:g}) '
                 '(stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))')
    for x,y in HOLES:
        parts.append(f'  (pad "" np_thru_hole circle (at {x} {y}) (size {DRILL} {DRILL}) '
                     f'(drill {DRILL}) (layers "*.Cu" "*.Mask"))')
        parts.append(f'  (fp_circle (center {x} {y}) (end {x+3:g} {y}) '
                     '(stroke (width 0.05) (type default)) (fill none) (layer "B.CrtYd"))')
    for n, ((x, _), label) in enumerate(zip(PINS, ('GND','3V3','SCL','SDA')), 1):
        shape = 'rect' if n == 1 else 'circle'
        parts.append(f'  (pad "{n}" thru_hole {shape} (at {x} {HEADER_Y}) (size 1.7 1.7) '
                     '(drill 1) (layers "*.Cu" "*.Mask"))')
        parts.append(f'  (fp_text user "{label}" (at {x} {HEADER_Y+3:g} 90) (layer "F.SilkS") '
                     '(effects (font (size 0.8 0.8) (thickness 0.12))))')
    parts.append('  (model "${KIPRJMOD}/libs/3dmodels/SH1106-envelope.wrl" '
                 '(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)')
    (directory / (NAME+'.kicad_mod')).write_text('\n'.join(parts)+'\n')


def envelope(box, cylinder):
    # VRML +Y up. Direct-solder pins, no tall socket. Carrier surface z=0.
    blue, glass = '0.04 0.21 0.39', '0.035 0.045 0.065'
    model = box(0, -HEIGHT/2, 6.1, WIDTH, HEIGHT, 1.2, blue)
    model += box(0, -16.75, 7.7, 34.5, 23, 2, glass)
    model += box(0, -ACTIVE_Y, 8.72, *ACTIVE, .04, '0.08 0.14 0.19')
    model += box(0, -29, 7.2, 13, 4.5, 1, glass)
    model += box(0, -HEADER_Y, 4.25, 10.16, 2.54, 2.5, glass)
    for x,_ in PINS:
        model += box(x, -HEADER_Y, 2.25, .64, .64, 10, '0.88 0.71 0.26')
    for x,y in HOLES:
        model += cylinder(x, -y, 2.75, 2.25, 5.5, '0.75 0.76 0.74')
        model += cylinder(x, -y, 7.3, 2.25, 1.2, '0.60 0.62 0.65')
    return model


def fit_template():
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="68mm" viewBox="0 0 100 68">',
             '<g font-family="sans-serif" font-size="2.6" fill="#172331">',
             '<text x="5" y="6">SH1106 · front view · print at 100% (no scaling)</text>',
             '<g transform="translate(25 12)" fill="none" stroke="black" stroke-width="0.15">',
             f'<rect x="{-WIDTH/2}" y="0" width="{WIDTH}" height="{HEIGHT}"/>']
    for x,y in HOLES:
        parts.append(f'<circle cx="{x}" cy="{y}" r="{DRILL/2}"/>')
    for x,_ in PINS:
        parts.append(f'<circle cx="{x}" cy="{HEADER_Y}" r=".5"/>')
    for (w,h),color in [(ACTIVE,'#345678'),(WINDOW,'#c43c00')]:
        parts.append(f'<rect x="{-w/2}" y="{ACTIVE_Y-h/2:g}" width="{w}" height="{h}" stroke="{color}"/>')
    parts.extend(['</g>', '<text x="47" y="15">1 → 4: GND  3V3  SCK  SDA</text>',
                  f'<text x="47" y="21">Header {HEADER_Y} mm from top</text>',
                  '<text x="47" y="27">Check hole centres and pins.</text>',
                  '<text x="47" y="33" fill="#345678">Blue: active pixels</text>',
                  '<text x="47" y="39" fill="#c43c00">Orange: panel opening</text>',
                  '<path d="M8 52v4m0-2h50m0-2v4" stroke="black" stroke-width=".2"/>',
                  '<text x="61" y="55">50 mm scale check</text>',
                  '<text x="5" y="63">Provisional fit only — verify with the actual module before fabrication.</text>',
                  '</g></svg>'])
    return '\n'.join(parts)+'\n'
