import math
import random

import asyncio
import pygame as pg
from settings import *
from sprites import (Player, Furniture, Collectible, load_image, load_sound,
                     locate_asset, vec, log)

log("imports done")
pg.display.init()
pg.font.init()
try:
    pg.mixer.init()
except pg.error:
    pass
log("pygame modules initialised")

#sound files, loaded on first use instead of at startup
SOUND_FILES = {
    "footsteps": "footsteps.ogg", "jump": "jump.ogg",
    "furniture": "furniture_slide.ogg", "open": "furniture_open.ogg",
    "door": "door_open.ogg", "collect": "collect.ogg",
    "death": "death.ogg", "badge": "badge.ogg",
}


def load_font(filename, size):
    """Load a font from assets/ (pygame's default font if the file is missing)."""
    return pg.font.Font(locate_asset(filename, ["assets", "fonts", ""]), size)


# item = vocabulary word that appears ON TOP of this furniture when it is used.
# active=False -> the furniture is not in the room yet.
FURNITURE_DEFS = [
    # Appears only after the floor button is pressed (see Game.update).
    dict(name="wardrobe", rect=(650, 400, 145, 175), item="hat", pushable=True, active=False),
    dict(name="shelf", rect=(200, 180, 135, 90), item="book"),
    dict(name="armchair", rect=(260, 330, 90, 95), item="armchair"),
    dict(name="drawer", rect=(500, 300, 95, 70), item="remote control"),
    dict(name="fridge", rect=(50, 350, 80, 155), item="strawberry"),
    dict(name="pot", rect=(245, 520, 45, 45), item="pot"),
    dict(name="coat rack", rect=(880, 360, 85, 120), item="hanger"),
    # Its lamp and stuffed animal are revealed together in Game.update.
    dict(name="bedside cabinet", rect=(650, 110, 75, 65), pushable=True),
    dict(name="bed", rect=(750, 75, 200, 100), item="pillow"),
    # Sits on the lower-right platform and hides the button.
    dict(name="cabinet", rect=(800, 497, 90, 75), pushable=True,
         move_msg="Cabinet moved - a button is underneath!"),
]

# key -> (png file, size)
ITEM_FILES = {
    "hat": ("hat.png", (50, 40)),
    "pot": ("pot.png", (44, 40)),
    "book": ("book.png", (40, 50)),
    "pillow": ("pillow.png", (44, 40)),
    "lamp": ("lamp.png", (44, 44)),
    "remote control": ("remote_control.png", (20, 40)),
    "strawberry": ("strawberry.png", (44, 30)),
    "armchair": ("armchair_item.png", (44, 44)),
    "hanger": ("hanger.png", (50, 40)),
    "stuffed animal": ("stuffed_animal.png", (44, 44)),
}

EXIT_SIZE = (120, 25)

# HUD (top right): bag, then hearts.
HEART_SIZE = (30, 35)
BAG_SIZE = (46, 46)
HUD_PANEL = (764, 8, 224, 58)
BAG_CENTER = (810, 37)
HEART_X0, HEART_Y, HEART_STEP = 846, 22, 40
FLY_TIME = 1        # seconds for a collected item to fly into the bag
BAG_BOUNCE_TIME = 0.35

BUTTON_RECT = (830, 560, 50, 20)  # sits on top of the lower-right platform (y=570)

CARD_ICON_BOX = (42, 42)        # default: fit inside this box, proportions kept
CARD_ICON_SIZES = {             # your own size per item: (width, height)
    "book": (40, 50),
    "remote control": (20, 40),
    "strawberry": (44, 30),}
CARD_ICON_CENTER = (63, 35)


class Game:
    def __init__(self):
        self.screen = pg.display.set_mode((WIDTH, HEIGHT))
        pg.display.set_caption(TITLE)
        self.clock = pg.time.Clock()
        self.screen.fill((250, 243, 220))
        loading = pg.font.Font(None, 48).render("Loading...", True, DARK)
        self.screen.blit(loading, loading.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        pg.display.flip()
        log("window shown")

        # Only process events we actually use.
        pg.event.set_blocked(None)
        pg.event.set_allowed([pg.QUIT, pg.KEYDOWN, pg.MOUSEBUTTONDOWN])

        self.font = load_font("Jersey10-Regular.ttf.ttf", 24)
        self.small_font = load_font("Jersey10-Regular.ttf.ttf", 18)
        self.inventory_font = load_font("Jersey10-Regular.ttf.ttf", 16)
        self.tiny_font = load_font("Jersey25-Regular.ttf", 15)
        self.title_font = load_font("Jersey25-Regular.ttf", 25)
        self.text_cache = {}
        self.panel_cache = {}
        self.icon_cache = {}

        # Opaque full-screen art: convert() (no alpha) blits much faster.
        self.background = load_image("background_room.png", (WIDTH, HEIGHT), alpha=False)
        self.intro_background = load_image("intro_background.png", (WIDTH, HEIGHT), alpha=False)
        self.vocab_background = load_image("vocab_background.png", (WIDTH, HEIGHT), alpha=False)
        self.vocab_panel = load_image("vocab_panel.png", (900, 620))
        self.inventory_panel_img = load_image("inventory_panel.png", INVENTORY_PANEL.size)

        self.player_fallback = load_image("alien.png", PLAYER_DRAW_SIZE)
        if self.player_fallback is None:
            self.player_fallback = pg.Surface(PLAYER_DRAW_SIZE, pg.SRCALPHA)
            pg.draw.ellipse(self.player_fallback, BLUE, (4, 4, 68, 78))
            pg.draw.circle(self.player_fallback, BLACK, (27, 37), 4)
            pg.draw.circle(self.player_fallback, BLACK, (49, 37), 4)
        self.player_fallback_flipped = pg.transform.flip(self.player_fallback, True, False)

        # Cat and alien pictures, each scaled once here (not every frame).
        self.cat_intro = load_image("wonder_cat.png", (250, 275))
        self.cat_popup = load_image("wonder_cat.png", (150, 155))
        self.cat_complete = load_image("wonder_cat.png", (180, 205))
        self.cat_wordlist = load_image("wonder_cat2.png", (150, 175))
        self.alien_popup = load_image("alien.png", (80, 130))
        self.alien_complete = load_image("alien.png", (90, 140))
        self.alien_wordlist = load_image("alien.png", (80, 120))
        self.badge_img = load_image("room_badge.png", (145, 105))

        self.exit_locked_img = load_image("exit_locked.png", EXIT_SIZE)
        self.exit_open_img = load_image("exit_open.png", EXIT_OPEN_SIZE)
        self.heart_full = load_image("heart_full.png", HEART_SIZE)
        self.heart_empty = load_image("heart_empty.png", HEART_SIZE)
        self.bag_img = load_image("bag.png", BAG_SIZE)
        self.button_up_img = load_image("button_up.png", BUTTON_RECT[2:])
        self.button_down_img = load_image("button_down.png", BUTTON_RECT[2:])

        self.object_images = {key: load_image(f, size) for key, (f, size) in ITEM_FILES.items()}
        self.card_icons = {}
        for key, (filename, _) in ITEM_FILES.items():
            original = load_image(filename)
            if not original:
                continue
            size = CARD_ICON_SIZES.get(key)
            if size is None:                          #default: keep the pictures proportions
                w, h = original.get_size()
                k = min(CARD_ICON_BOX[0] / w, CARD_ICON_BOX[1] / h)
                size = (max(1, round(w * k)), max(1, round(h * k)))
            self.card_icons[key] = load_image(filename, size)


        self.platform_images = [load_image(f"platform_{i}.png", (r[2], r[3]))
                                for i, r in enumerate(PLATFORM_RECTS)]
        self.spike_images = [load_image(f"spike_{i}.png", (r[2], r[3]))
                             for i, r in enumerate(SPIKE_RECTS)]
        self.spike_glow_img = load_image("spike_glow_overlay.png", (WIDTH, HEIGHT))
        if self.spike_glow_img:
            self.spike_glow_img.set_alpha(210)

        self.dim_overlay = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        self.dim_overlay.fill((15, 20, 35, 180))

        self.sounds = {}  #filled by play_sound()

        #background music
        self.bg_music = load_sound("background_music.ogg")

        if self.bg_music:
            self.bg_music.set_volume(0.25)
            self.bg_music.play(-1)


        log("images loaded")

        self.state = "intro"
        self.new_run()
        log("level ready")

    #setup________________________________________________________________________________________________
    def play_sound(self, name):
        if name not in self.sounds:
            self.sounds[name] = load_sound(SOUND_FILES[name])
        sound = self.sounds[name]
        if sound:
            sound.play()

    def new_run(self):
        """(Re)start the level: lives, words, bag and room all reset."""
        self.message = ""
        self.inventory = []
        self.found = set()
        self.lives = MAX_LIVES
        self.invuln = 0.0
        self.fly_items = []
        self.bag_bounce = 0.0
        self.show_all_found_popup = False
        self.quiz_index = 0
        self.quiz_feedback = ""
        self.quiz_correct = False
        self.quiz_order = list(VOCABULARY)
        random.shuffle(self.quiz_order)
        self.current_options = []
        self.create_level()

    def create_level(self):
        self.collectibles = pg.sprite.Group()
        self.platforms = [pg.Rect(r) for r in PLATFORM_RECTS]
        self.solid_platforms = [p for i, p in enumerate(self.platforms) if i not in ONE_WAY_PLATFORMS]
        self.one_way_platforms = [p for i, p in enumerate(self.platforms) if i in ONE_WAY_PLATFORMS]
        self.spikes = [pg.Rect(r) for r in SPIKE_RECTS]
        self.player = Player(self, *PLAYER_START)

        self.furniture = []
        self.furniture_images = {}
        for d in FURNITURE_DEFS:
            self.furniture.append(Furniture(self, d["name"], d["rect"], d.get("item"),
                                            d.get("pushable", False), d.get("active", True),
                                            d.get("move_msg")))
            self.furniture_images[d["name"]] = self.load_furniture_image(d["name"], d["rect"][2:])
        by_name = {f.name: f for f in self.furniture}
        self.wardrobe = by_name["wardrobe"]
        self.cabinet = by_name["cabinet"]
        self.bedside_cabinet = by_name["bedside cabinet"]
        self.bedside_items_revealed = False

        self.button_rect = pg.Rect(BUTTON_RECT)
        self.button_pressed = False

        self.door_rect = pg.Rect(60, 83, 70, 30)
        self.exit_unlocked = False
        self.build_static_layer()

    @staticmethod
    def load_furniture_image(name, size):
        slug = name.replace(" ", "_")
        image = load_image(f"furn_{slug}.png", size)
        if image is None and slug in ("wardrobe", "shelf", "armchair"):
            image = load_image(f"{slug}.png", size)
        return image

    def build_static_layer(self):
        """Background, platforms and spikes never change, so draw them once."""
        layer = pg.Surface((WIDTH, HEIGHT)).convert()
        if self.background:
            layer.blit(self.background, (0, 0))
        else:
            layer.fill((255, 244, 190))
            pg.draw.rect(layer, (160, 105, 75), (0, 650, WIDTH, 50))

        for rect, image in zip(self.platforms, self.platform_images):
            if image:
                layer.blit(image, rect)
            else:
                pg.draw.rect(layer, BROWN, rect, border_radius=5)

        if self.spike_glow_img:
            layer.blit(self.spike_glow_img, (0, 0))

        for rect, image in zip(self.spikes, self.spike_images):
            if image:
                layer.blit(image, rect)
            else:
                points = [(rect.left, rect.bottom), (rect.centerx, rect.top), (rect.right, rect.bottom)]
                pg.draw.polygon(layer, PINK, points)

        self.static_layer = layer

    #gameplay_______________________________________________________________________________
    def reveal_item(self, key, furniture, offset=(0, 0)):
        #show the word object on top of the furniture it came from
        if not key or key in self.found:
            return
        vocab = next((v for v in VOCABULARY if v[2] == key), None)
        if vocab:
            english, german, _ = vocab
            position = (furniture.rect.centerx + offset[0], furniture.rect.top + offset[1])
            Collectible(self, key, english, german, position)

    def collect_word(self, item):
        if item.key in self.found:
            return
        self.found.add(item.key)
        self.inventory.append((item.english, item.german, item.image))
        self.play_sound("collect")
        # The object flies into the bag in the top-right corner.
        self.fly_items.append({"image": item.image, "start": vec(item.rect.center), "t": 0.0})
        item.kill()
        self.message = f"{item.english} = {item.german}"
        if len(self.found) == len(VOCABULARY):
            self.exit_unlocked = True
            self.show_all_found_popup = True
            self.message = "All words found!"

    def nearest_furniture(self):
        zone = self.player.rect.inflate(70, 45)
        px = self.player.rect.centerx
        best, best_dist = None, None
        for f in self.furniture:
            if f.active and zone.colliderect(f.rect):
                dist = abs(px - f.rect.centerx)
                if best is None or dist < best_dist:
                    best, best_dist = f, dist
        return best

    def start_quiz(self):
        self.state = "quiz"
        self.quiz_index = 0
        self.quiz_feedback = ""
        self.prepare_question()

    def prepare_question(self):
        """Build the answer choices once per question (not every frame)."""
        if self.quiz_index >= len(self.quiz_order):
            self.state = "complete"
            self.play_sound("badge")
            return
        german = self.quiz_order[self.quiz_index][1]
        options = [german] + random.sample([v[1] for v in VOCABULARY if v[1] != german], 2)
        random.shuffle(options)
        self.current_options = options

    def hit_spike(self):
        self.lives -= 1
        self.play_sound("death")
        self.player.respawn()          # back to the original start position
        if self.lives <= 0:
            self.state = "game_over"
        else:
            self.invuln = INVULN_TIME
            self.message = f"Ouch! {self.lives} {'heart' if self.lives == 1 else 'hearts'} left."

    # drawing____________________________________________________________________________________
    def render_text(self, value, color, font):
        key = (value, color, id(font))
        surf = self.text_cache.get(key)
        if surf is None:
            if len(self.text_cache) > 400:
                self.text_cache.clear()
            surf = font.render(value, True, color)
            self.text_cache[key] = surf
        return surf

    def draw_text(self, value, x, y, color=BLACK, font=None):
        self.screen.blit(self.render_text(value, color, font or self.font), (x, y))

    def draw_text_center(self, value, cx, y, color=BLACK, font=None):
        surf = self.render_text(value, color, font or self.font)
        self.screen.blit(surf, (cx - surf.get_width() // 2, y))

    def draw_panel(self, rect):
        rect = pg.Rect(rect)
        surf = self.panel_cache.get(rect.size)
        if surf is None:
            surf = pg.Surface(rect.size, pg.SRCALPHA)
            pg.draw.rect(surf, (*CREAM, 230), surf.get_rect(), border_radius=10)
            surf = surf.convert_alpha()
            self.panel_cache[rect.size] = surf
        self.screen.blit(surf, rect.topleft)

    def draw_hud(self):
        #left: word counter and controls
        self.draw_panel((17, 17, 108, 32))
        self.draw_text(f"Words: {len(self.found)}/{len(VOCABULARY)}", 25, 20, DARK)
        self.draw_text("B: OPEN VOCABULARY BAG   E: INTERACT", 35, 675, CREAM, self.small_font)

        #middle: message
        if self.message:
            self.draw_panel((215, 12, 200, 40))
            self.draw_text(self.message, 225, 22, DARK, self.small_font)

        #top right: bag + hearts
        self.draw_panel(HUD_PANEL)
        bounce = 0
        if self.bag_bounce > 0:
            progress = 1 - self.bag_bounce / BAG_BOUNCE_TIME
            bounce = -math.sin(progress * math.pi) * 7
        self.screen.blit(self.bag_img, self.bag_img.get_rect(center=(BAG_CENTER[0], BAG_CENTER[1] + bounce)))
        if self.inventory:
            badge = (BAG_CENTER[0] + 17, BAG_CENTER[1] - 15)
            pg.draw.circle(self.screen, PINK, badge, 11)
            pg.draw.circle(self.screen, DARK, badge, 11, 2)
            self.draw_text_center(str(len(self.inventory)), badge[0], badge[1] - 8, WHITE, self.tiny_font)
        for i in range(MAX_LIVES):
            image = self.heart_full if i < self.lives else self.heart_empty
            self.screen.blit(image, (HEART_X0 + i * HEART_STEP, HEART_Y))

    def draw_fly_items(self):
        for fly in self.fly_items:
            p = min(1.0, fly["t"] / FLY_TIME)
            ease = p * p * (3 - 2 * p)
            pos = fly["start"].lerp(BAG_CENTER, ease)
            pos.y -= math.sin(p * math.pi) * 60           #arc
            image = fly["image"]
            k = 1 - 0.5 * p
            image = pg.transform.scale(image, (max(1, int(image.get_width() * k)),
                                               max(1, int(image.get_height() * k))))
            self.screen.blit(image, image.get_rect(center=(round(pos.x), round(pos.y))))

    def draw_world(self):
        self.screen.blit(self.static_layer, (0, 0))

        #floor button, only visible once the cabinet has been pushed away
        if self.cabinet.moved:
            image = self.button_down_img if self.button_pressed else self.button_up_img
            if image:
                self.screen.blit(image, self.button_rect)
            else:
                color = (150, 50, 60) if self.button_pressed else (225, 70, 85)
                height = 6 if self.button_pressed else 12
                pg.draw.rect(self.screen, color, (self.button_rect.x + 5,
                             self.button_rect.bottom - height, self.button_rect.w - 10, height))

        for furniture in self.furniture:
            if not furniture.active:
                continue
            image = self.furniture_images.get(furniture.name)
            if image:
                self.screen.blit(image, furniture.rect)
            else:
                pg.draw.rect(self.screen, (174, 128, 100), furniture.rect)
                pg.draw.rect(self.screen, DARK, furniture.rect, 2)
                self.draw_text(furniture.name, furniture.rect.x, furniture.rect.y - 22, DARK, self.small_font)

        self.collectibles.draw(self.screen)

        #player blinks while protected after a hit
        if self.invuln <= 0 or int(self.invuln * 10) % 2 == 0:
            image = self.player.image
            self.screen.blit(image, image.get_rect(midbottom=self.player.rect.midbottom))

        #exit door
        if self.exit_unlocked:
            door_img, offset = self.exit_open_img, EXIT_OPEN_OFFSET
        else:
            door_img, offset = self.exit_locked_img, (0, 0)
        if door_img:
            door_pos = door_img.get_rect(midbottom=self.door_rect.midbottom)
            door_pos.move_ip(offset)
            self.screen.blit(door_img, door_pos)

        self.draw_hud()
        self.draw_fly_items()
        if self.show_all_found_popup:
            self.draw_all_found_popup()

    def draw_all_found_popup(self):
        self.screen.blit(self.dim_overlay, (0, 0))
        self.draw_panel((170, 175, 660, 350))
        if self.cat_popup:
            self.screen.blit(self.cat_popup, (640, 370))
        if self.alien_popup:
            self.screen.blit(self.alien_popup, (220, 380))

        lines = (
            ("CONGRATULATIONS!", 210, PINK, self.title_font),
            ("You found all the items!", 275, DARK, self.font),
            ("Now it is time to review!", 325, DARK, self.font),
            ("If you remember all the words,", 375, DARK, self.small_font),
            ("you are ready to open the door", 405, DARK, self.small_font),
            ("to the next room. Good luck!", 435, DARK, self.small_font),
            ("PRESS ENTER TO CONTINUE", 485, BLUE, self.small_font),
        )
        for text, y, color, font in lines:
            self.draw_text_center(text, WIDTH // 2, y, color, font)

    def get_inventory_icon(self, english, image):
        """Scale each bag icon once and cache it."""
        key = english.lower()
        if key not in self.icon_cache:
            size = INVENTORY_ICON_SIZES.get(key)
            if size is None:                                  # automatic fallback
                w, h = image.get_size()
                k = min(INVENTORY_ICON_FIT[0] / w, INVENTORY_ICON_FIT[1] / h)
                size = (max(1, round(w * k)), max(1, round(h * k)))
            self.icon_cache[key] = pg.transform.smoothscale(image, size)
        return self.icon_cache[key]

    def draw_inventory(self):
        self.draw_world()
        if self.inventory_panel_img:
            self.screen.blit(self.inventory_panel_img, INVENTORY_PANEL.topleft)
        else:
            self.draw_panel(INVENTORY_PANEL)

        self.draw_text("VOCABULARY BAG", 395, 130, DARK, self.title_font)
        if not self.inventory:
            self.draw_text("Your bag is empty. Find objects in the room!", 260, 205,
                           DARK, self.inventory_font)
        else:
            ICON_CX, TEXT_X, ROW_H = 275, 315, 40
            line_h = self.inventory_font.get_height()
            for i, (english, german, image) in enumerate(self.inventory):
                col, row = divmod(i, ROWS_PER_COLUMN)      # later words go to the next column
                dx = col * COLUMN_STEP
                row_top = 195 + row * ROW_STEP

                icon = self.get_inventory_icon(english, image)
                self.screen.blit(icon, icon.get_rect(center=(ICON_CX + dx, row_top + ROW_H // 2)))

                # English on top, German below, centred next to the icon
                text_top = row_top + (ROW_H - 2 * line_h) // 2
                self.draw_text(english.title(), TEXT_X + dx, text_top, DARK, self.inventory_font)
                self.draw_text(german, TEXT_X + dx, text_top + line_h, DARK, self.inventory_font)

        self.draw_text("Press B or ESC to close", 420, 515, DARK, self.small_font)

    def draw_game_over(self):
        self.draw_world()
        self.draw_panel((250, 200, 500, 240))
        self.draw_text_center("GAME OVER", WIDTH // 2, 230, DARK, self.title_font)
        self.draw_text_center("You ran out of hearts!", WIDTH // 2, 310, DARK)
        self.draw_text_center("Press ENTER to try again", WIDTH // 2, 370, PINK)

    def draw_intro(self):
        if self.intro_background:
            self.screen.blit(self.intro_background, (0, 0))
        else:
            self.screen.fill((250, 243, 220))

        self.draw_panel((230, 190, 680, 300))
        if self.cat_intro:
            self.screen.blit(self.cat_intro, (100, 255))
        self.draw_text("THE WONDER CAT", 280, 220, DARK, self.title_font)
        lines = (
            ("Hello, explorer!", 290, DARK, self.font),
            ("Help the alien find nine hidden objects in this room.", 335, DARK, self.small_font),
            ("Move furniture, search cabinets and collect vocabulary.", 370, DARK, self.small_font),
            ("Careful: spikes cost a heart, and you only have three!", 405, DARK, self.small_font),
            ("Press ENTER to continue.", 445, PINK, self.font),
        )
        for text, y, color, font in lines:
            self.draw_text(text, 335, y, color, font)

    def draw_word_list(self):
        if self.vocab_background:
            self.screen.blit(self.vocab_background, (0, 0))
        else:
            self.screen.fill((38, 49, 72))
        if self.vocab_panel:
            self.screen.blit(self.vocab_panel, (5, 55))

        self.draw_text("WORLD 01", 185, 110, BLUE, self.small_font)
        if self.cat_wordlist:
            self.screen.blit(self.cat_wordlist, (770, 75))
        if self.alien_wordlist:
            self.screen.blit(self.alien_wordlist, (170, 135))

        self.draw_text_center("ROOM MISSION", WIDTH // 2, 145, DARK, self.title_font)
        self.draw_text_center("COLLECT ALL 9 WORDS!", WIDTH // 2, 210, PINK, self.small_font)

        # Vocabulary cards: 3 columns x 3 rows
        for i, (english, german, key) in enumerate(VOCABULARY):
            x = 155 + (i % 3) * 235
            y = 275 + (i // 3) * 95
            card = pg.Rect(x, y, 210, 70)
            pg.draw.rect(self.screen, (230, 220, 190), card)

            self.draw_text(f"{i + 1:02d}", x + 8, y + 22, PINK, self.small_font)

            icon = self.card_icons.get(key)
            if icon:
                self.screen.blit(icon, icon.get_rect(center=(x + CARD_ICON_CENTER[0], y + CARD_ICON_CENTER[1])))

            # Long names are split over two lines
            word = english.upper()
            if len(word) <= 8:
                lines = [word]
            elif " " in word:
                lines = word.split(" ", 1)
            else:
                lines = [word[:10], word[10:]]
            lines = [line for line in lines if line]

            if len(lines) == 1:
                self.draw_text(lines[0], x + 92, y + 22, DARK, self.small_font)
            else:
                self.draw_text(lines[0], x + 92, y + 12, DARK, self.small_font)
                self.draw_text(lines[1], x + 92, y + 38, DARK, self.small_font)

        self.draw_text_center("PRESS ENTER TO START", WIDTH // 2, 580, BLUE, self.small_font)

    def draw_quiz(self):
        if self.vocab_background:
            self.screen.blit(self.vocab_background, (0, 0))
        else:
            self.screen.fill((38, 49, 72))

        self.draw_panel((145, 95, 710, 500))
        self.draw_text("ROOM BOSS QUIZ", 410, 120, DARK, self.title_font)
        english = self.quiz_order[self.quiz_index][0]
        self.draw_text(f"Question {self.quiz_index + 1}/{len(self.quiz_order)}", 210, 190)
        self.draw_text(f"What is the German word for '{english}'?", 210, 245)

        for i, option in enumerate(self.current_options):
            self.draw_panel((250, 315 + i * 65, 500, 48))
            self.draw_text(f"{i + 1}. {option}", 275, 325 + i * 65)
        if self.quiz_feedback:
            self.draw_text(self.quiz_feedback, 400, 525, GREEN if self.quiz_correct else PINK)
            self.draw_text("Press ENTER to continue", 401, 565, DARK, self.small_font)

    def draw_complete(self):
        if self.vocab_background:
            self.screen.blit(self.vocab_background, (0, 0))
        else:
            self.screen.fill((38, 49, 72))
        
        self.draw_panel((240, 100, 500, 500))
        if self.badge_img:
            self.screen.blit(self.badge_img, (435, 185))
        if self.cat_complete:
            self.screen.blit(self.cat_complete, (660, 400))
        if self.alien_complete:
            self.screen.blit(self.alien_complete, (180, 430))

        self.draw_text("LEVEL COMPLETED!", 395, 135, DARK, self.title_font)
        self.draw_text("The Wonder Cat awards you the Room Badge!", 300, 350, DARK)
        self.draw_text("Press ENTER to finish.", 395, 500, PINK)

    #events____________________________________________________________________________
    def handle_event(self, event):
        if event.type == pg.QUIT:
            return False
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE:
                if self.state == "inventory":
                    self.state = "playing"
                    return True
                return False

            if self.state == "intro" and event.key == pg.K_RETURN:
                self.state = "word_list"
            elif self.state == "word_list" and event.key == pg.K_RETURN:
                self.state = "playing"
            elif self.state == "playing":
                if self.show_all_found_popup:
                    if event.key == pg.K_RETURN:
                        self.show_all_found_popup = False
                    return True
                if event.key == pg.K_SPACE:
                    self.player.jump()
                elif event.key == pg.K_b:
                    self.state = "inventory"
                elif event.key == pg.K_e:
                    nearby = self.nearest_furniture()
                    if nearby:
                        self.message = nearby.interact()
                    elif self.door_rect.colliderect(self.player.rect):
                        if self.exit_unlocked:
                            self.start_quiz()
                        else:
                            self.message = "Find all nine objects first!"
            elif self.state == "inventory":
                if event.key == pg.K_b:
                    self.state = "playing"
            elif self.state == "game_over":
                if event.key == pg.K_RETURN:
                    self.new_run()
                    self.state = "playing"
            elif self.state == "quiz":
                if self.quiz_feedback:
                    if event.key == pg.K_RETURN:
                        if self.quiz_correct:
                            self.quiz_index += 1
                            self.quiz_feedback = ""
                            self.prepare_question()
                        else:
                            self.quiz_feedback = ""
                    return True
                if event.key in (pg.K_1, pg.K_2, pg.K_3):
                    selected = self.current_options[event.key - pg.K_1]
                    correct = self.quiz_order[self.quiz_index][1]
                    self.quiz_correct = selected == correct
                    self.quiz_feedback = ("Correct! Well done." if self.quiz_correct
                                          else f"Not quite! Correct answer: {correct}")
            elif self.state == "complete" and event.key == pg.K_RETURN:
                return False
        elif event.type == pg.MOUSEBUTTONDOWN and self.state == "playing" and event.button == 3:
            nearby = self.nearest_furniture()
            if nearby:
                self.message = nearby.interact()
        return True

    #update___________________________________________________________________________________________
    def update_effects(self, dt):
        self.invuln = max(0.0, self.invuln - dt)
        self.bag_bounce = max(0.0, self.bag_bounce - dt)
        for fly in self.fly_items:
            fly["t"] += dt
        arrived = [f for f in self.fly_items if f["t"] >= FLY_TIME]
        if arrived:
            self.fly_items = [f for f in self.fly_items if f["t"] < FLY_TIME]
            self.bag_bounce = BAG_BOUNCE_TIME        # bag wobbles when something lands in it

    def update(self, dt):
        if self.state != "playing":
            return
        self.player.update(dt)
        self.collectibles.update(dt)
        self.update_effects(dt)
        player_rect = self.player.rect

        #moving the bedside cabinet reveals both objects
        if self.bedside_cabinet.moved and not self.bedside_items_revealed:
            self.reveal_item("lamp", self.bedside_cabinet, (-20, 10))
            self.reveal_item("stuffed animal", self.bedside_cabinet, (25, 25))
            self.bedside_items_revealed = True
            self.message = "You found a lamp and a stuffed animal!"

        #walking onto the revealed button presses it for good; the wardrobe appears
        if (self.cabinet.moved and not self.button_pressed
                and player_rect.colliderect(self.button_rect)):
            self.button_pressed = True
            self.wardrobe.active = True
            self.play_sound("open")
            self.message = "Click! A wardrobe appeared!"

        #spikes cost one heart, then back to the start
        if self.invuln <= 0 and player_rect.collidelist(self.spikes) != -1:
            self.hit_spike()
            return
        if player_rect.top > HEIGHT:             #safety net: fell out of the room
            self.player.respawn()

        #reaching the exit with all words collected starts the quiz
        if self.exit_unlocked and not self.show_all_found_popup and player_rect.colliderect(self.door_rect):
            self.play_sound("door")
            self.start_quiz()



async def main():
    game = Game()
    running = True
    log("entering main loop")

    while running:
        dt = game.clock.tick(FPS) / 1000.0

        for event in pg.event.get():
            if not game.handle_event(event):
                running = False

        if not running:
            break

        game.update(dt)

        if game.state == "intro":
            game.draw_intro()
        elif game.state == "word_list":
            game.draw_word_list()
        elif game.state == "playing":
            game.draw_world()
        elif game.state == "inventory":
            game.draw_inventory()
        elif game.state == "game_over":
            game.draw_game_over()
        elif game.state == "quiz":
            game.draw_quiz()
        elif game.state == "complete":
            game.draw_complete()

        pg.display.flip()
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())