"""3U carrier and centred front panel dimensions in mm, front view."""
HP = 22
PANEL_WIDTH = round(HP * 5.08 - .34, 2)
PANEL_HEIGHT = 128.5
LEFT, TOP = 40, 20
WIDTH, HEIGHT = 108, 108
RIGHT, BOTTOM = LEFT + WIDTH, TOP + HEIGHT
MARGIN_X = round((PANEL_WIDTH - WIDTH) / 2, 3)
MARGIN_Y = (PANEL_HEIGHT - HEIGHT) / 2
# Front-mounted controls, except J8, are positioned by mechanical centre.
COLUMN = (90, 106, 122, 138)
POT_ROW = (36, 54)
JACK_ROW = (76, 94, 112)
UI_X = 64
