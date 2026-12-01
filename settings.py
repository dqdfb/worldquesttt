import pygame as pg

TITLE = "Word Quest - Level Home"
WIDTH = 1000
HEIGHT = 700
FPS = 60

# Platformer physics
PLAYER_SPEED = 4.5
PLAYER_GRAVITY = 0.65
PLAYER_JUMP = -14
# Variable jump: releasing SPACE while still rising cuts the upward speed down to
# this value. Closer to 0 = smaller short hops, more negative = bigger short hops.
JUMP_CUT_VELOCITY = -4.0
MAX_FALL_SPEED = 16         # keeps the player from falling through thin platforms


# Player start / lives
PLAYER_START = (600, 635)   # spawn + respawn point (midbottom of the player)
MAX_LIVES = 3
INVULN_TIME = 1.5           # seconds of blinking/immunity after being hit



# Invisible walls: the player can't go closer than this to the screen edge
ROOM_MARGIN = 28
ROOM_LEFT = ROOM_MARGIN
ROOM_RIGHT = WIDTH - ROOM_MARGIN

# Colors
WHITE = (255, 255, 255)
BLACK = (30, 30, 38)
CREAM = (255, 250, 240)
PINK = (255, 64, 207)
BLUE = (60, 209, 206)
BROWN = (135, 91, 68)
DARK = (55, 48, 55)
GREEN = (0, 255, 179)

# Level 1 room layout
PLATFORM_RECTS = [
    # 왼쪽
    (28, 500, 150, 152),
    (28, 644, 944, 30),

    # 중앙
    (360, 368, 260, 145),
    (325, 423, 145, 240),
    (260, 423, 100, 40),

    # 침대쪽
    (625, 170, 347, 25),
    (370, 190, 603, 35),
    (625, 222, 150, 48),

    # 오른쪽 아래
    (752, 570, 220, 102),

    # 오른쪽 아래 미니
    (670, 440, 50, 30),

    # 미니 왼쪽
    (58, 330, 100, 30),
    (200, 260, 135, 30),
    (275, 140, 80, 30),

    # pot 
    (242, 560, 50, 30),
]
SPIKE_RECTS = [
    (228, 605, 80, 40),
    (690, 605, 50, 40),
    (500, 151, 80, 40),
]

# Animation frame counts and names
ANIMATION_COUNTS = {
    "idle": 4,
    "walk_r": 6,
    "walk_l": 6,
    "jump": 3,
    "fall": 2,
}
ANIMATION_FRAME_TIME = 0.11


#1.0 = same size as idle. If e.g. the walk still looks slightly small, use 1.05.
ANIM_SCALE_ADJUST = {
    "idle": 1.0,
    "walk_r": 1.0,
    "walk_l": 1.0,
    "jump": 1.0,
    "fall": 1.0,
}
PLAYER_DRAW_SIZE = (60, 72)



# Floating platforms: you can jump UP through them and land on top when falling.
# Numbers are positions in PLATFORM_RECTS (0 = first rect). Everything not listed
# here (floor, big blocks) stays solid.
#   3 = small step by the pillar   5, 6 = bed-side platforms
#   9, 10, 11 = right mini steps    12, 13, 14 = small left/top platforms
ONE_WAY_PLATFORMS = {9, 10, 11, 12, 13, 14}


VOCABULARY = [
    ("hat", "der Hut", "hat"),
    ("pot", "der Topf", "pot"),
    ("book", "das Buch", "book"),
    ("pillow", "das Kissen", "pillow"),
    ("lamp", "die Lampe", "lamp"),
    ("armchair", "der Sessel", "armchair"),
    ("hanger", "der Kleiderbügel", "hanger"),
    ("remote control", "die Fernbedienung", "remote control"),
    ("strawberry", "die Erdbeere", "strawberry"),
    ("stuffed animal", "das Kuscheltier", "stuffed animal"),
]


#Constants for setting the 'bag' inventory sizes and scale
# Icon size per object in the bag. Key = English word in lower case.

ROWS_PER_COLUMN = 5     # after this many words, continue in the next column
COLUMN_STEP = 300       # how far right the next column starts (px)
ROW_STEP = 60           # vertical distance between rows

INVENTORY_ICON_SIZES = {
    "strawberry": (44, 30),
    "book": (40, 50),
    "remote control": (20, 40),
}
INVENTORY_ICON_FIT = (40, 40)   # objects not listed are fitted into this box, proportions kept
INVENTORY_PANEL = pg.Rect(180, 100, 640, 490)



EXIT_SIZE = (55, 75)           # closed / locked door
EXIT_OPEN_SIZE = (120, 100)     # open door: change this to scale it differently
EXIT_OPEN_OFFSET = (0, 70)      # (x, y) nudge of the open door, e.g. (10, 0) = 10 px right