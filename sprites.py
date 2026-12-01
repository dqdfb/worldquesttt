import os
import time
import zlib
import statistics
import pygame as pg
from settings import *

vec = pg.math.Vector2

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(ROOT, ".cache")
_T0 = time.perf_counter()


def log(stage):
    """Print how many seconds the program has been running (startup profiling)."""
    print(f"[TIME] {time.perf_counter() - _T0:6.2f}s  {stage}")


# --- Asset lookup -----------------------------------------------------------
# Only a few known folders are scanned (NOT the whole project tree), once.
_SEARCH_FOLDERS = ["assets", "assets/player", "assets/audio", "player", "audio",
                   "img", "snd", "fonts", ""]
_file_index = None
_image_cache = {}
_warned = set()


def _warn_once(message):
    if message not in _warned:
        _warned.add(message)
        print(message)


def _build_index():
    global _file_index
    _file_index = {}
    for folder in _SEARCH_FOLDERS:
        base = os.path.join(ROOT, folder)
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for name in names:
            _file_index.setdefault(name, os.path.join(base, name))


def locate_asset(filename, folders=None):
    for folder in folders or ():
        candidate = os.path.join(ROOT, folder, filename)
        if os.path.isfile(candidate):
            return candidate
    if _file_index is None:
        _build_index()
    path = _file_index.get(filename)
    return path if path and os.path.isfile(path) else None


# --- Disk cache for resized images -----------------------------------------
# Big source PNGs are resized once and stored in .cache/. Later launches load
# the small cached file instead of decoding + smoothscaling the huge original.
def _cache_file(filename, size, tag=""):
    return os.path.join(CACHE_DIR, f"{tag}{size[0]}x{size[1]}_{filename}")


def _cache_is_fresh(cache_path, source_path):
    try:
        return os.path.getmtime(cache_path) >= os.path.getmtime(source_path)
    except OSError:
        return False


def _save_cache(cache_path, surface):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        pg.image.save(surface, cache_path)
    except (OSError, pg.error):
        pass


def load_image(filename, size=None, alpha=True):
    """Load (and cache) an image. alpha=False for opaque art (faster blits)."""
    size = tuple(size) if size else None
    key = (filename, size, alpha)
    if key in _image_cache:
        return _image_cache[key]

    image = None
    path = locate_asset(filename, ["assets", "assets/player", "img", ""])
    if not path:
        _warn_once(f"[ASSET] Missing image: {filename}")
    else:
        try:
            cache_path = _cache_file(filename, size, "a" if alpha else "o") if size else None
            if cache_path and _cache_is_fresh(cache_path, path):
                image = pg.image.load(cache_path)
            else:
                image = pg.image.load(path)
                if size and image.get_size() != size:
                    image = image.convert_alpha() if alpha else image.convert()
                    image = pg.transform.smoothscale(image, size)
                    _save_cache(cache_path, image)
            image = image.convert_alpha() if alpha else image.convert()
        except pg.error as error:
            _warn_once(f"[ASSET] Could not load {path}: {error}")
            image = None
    _image_cache[key] = image
    return image


def load_sound(filename):
    path = locate_asset(filename, ["assets/audio", "audio", "snd", ""])
    if not path:
        _warn_once(f"[SOUND] Missing sound: {filename}")
        return None
    try:
        return pg.mixer.Sound(path)
    except pg.error as error:
        _warn_once(f"[SOUND] Could not load {path}: {error}")
        return None


ANIM_FOLDERS = ["assets/player", "player", "assets", "img"]


def load_animation_frames():
    """Load all animation frames so the CHARACTER has the same size in every
    animation, no matter how the PNGs were exported.

    1. Each frame is cropped to the character's real pixels (empty margins
       are ignored, so differently-sized canvases don't matter).
    2. idle sets the reference size. Every other animation is scaled so its
       median character height matches idle's. Frames inside one animation
       share a single scale, so the motion is preserved.
    3. Frames are drawn bottom-centre on the hitbox (see Game.draw_world).
    Tune individual animations with ANIM_SCALE_ADJUST in settings.py.
    """
    sources = {}
    for state, count in ANIMATION_COUNTS.items():
        names = [f"{state}_{i}.png" for i in range(count)]
        paths = [locate_asset(n, ANIM_FOLDERS) for n in names]
        if not all(paths):
            for n, pth in zip(names, paths):
                if pth is None:
                    _warn_once(f"[ANIMATION] Missing {n}")
            names, paths = [], []          # state unusable -> fallback sprite
        sources[state] = (names, paths)

    # Cache files depend on the settings that affect them.
    sig = zlib.crc32(repr((PLAYER_DRAW_SIZE, sorted(ANIM_SCALE_ADJUST.items()))).encode())

    def cache_path(name):
        return os.path.join(CACHE_DIR, f"anim3_{sig:08x}_{name}")

    # Fast path: everything already processed in .cache/
    if all(_cache_is_fresh(cache_path(n), pth)
           for names, paths in sources.values() for n, pth in zip(names, paths)):
        return {state: [pg.image.load(cache_path(n)).convert_alpha() for n in names]
                for state, (names, paths) in sources.items()}

    # Slow path (first run, or art/settings changed): decode, measure, cache.
    raw, boxes = {}, {}
    for state, (names, paths) in sources.items():
        try:
            frames = [pg.image.load(pth).convert_alpha() for pth in paths]
        except pg.error as error:
            _warn_once(f"[ANIMATION] Failed {state}: {error}")
            frames = []
        raw[state] = frames
        boxes[state] = []
        for f in frames:
            box = f.get_bounding_rect(min_alpha=1)    # the character's real pixels
            boxes[state].append(box if box.w > 0 and box.h > 0 else f.get_rect())

    usable = [st for st in ANIMATION_COUNTS if raw.get(st)]
    if not usable:
        return {state: [] for state in sources}

    median_h = {st: statistics.median(b.h for b in boxes[st]) for st in usable}
    ref = "idle" if "idle" in usable else usable[0]
    ref_w = statistics.median(b.w for b in boxes[ref])
    base = min(PLAYER_DRAW_SIZE[0] / ref_w, PLAYER_DRAW_SIZE[1] / median_h[ref])

    result = {}
    for state, (names, paths) in sources.items():
        frames = []
        if state in usable:
            factor = base * median_h[ref] / median_h[state] * ANIM_SCALE_ADJUST.get(state, 1.0)
            print(f"[ANIMATION] {state}: character height {median_h[state]:.0f}px in source, "
                  f"scale {factor:.3f} -> {median_h[state] * factor:.0f}px on screen")
            for name, frame, box in zip(names, raw[state], boxes[state]):
                crop = frame.subsurface(box).copy()
                size = (max(1, round(box.w * factor)), max(1, round(box.h * factor)))
                scaled = pg.transform.smoothscale(crop, size)
                _save_cache(cache_path(name), scaled)
                frames.append(scaled.convert_alpha())
        result[state] = frames
    return result


class Player(pg.sprite.Sprite):
    def __init__(self, game, x, y):
        super().__init__()
        self.game = game
        self.pos = vec(x, y)
        self.vel = vec(0, 0)
        self.on_ground = False
        self.facing = 1
        self.image = game.player_fallback
        self.rect = self.image.get_rect(midbottom=(x, y))
        self.frame_sets = self.load_animations()
        self.anim_state = "idle"
        self.frame_index = 0
        self.anim_timer = 0.0
        self.footstep_timer = 0.0

    def load_animations(self):
        return load_animation_frames()

    def choose_animation(self):
        if not self.on_ground:
            return "jump" if self.vel.y < 0 else "fall"
        if self.vel.x < 0:
            return "walk_l"
        if self.vel.x > 0:
            return "walk_r"
        return "idle"

    def animate(self, dt):
        new_state = self.choose_animation()
        if new_state != self.anim_state:
            self.anim_state = new_state
            self.frame_index = 0
            self.anim_timer = 0.0

        frames = self.frame_sets.get(self.anim_state)
        if frames:
            self.anim_timer += dt
            if self.anim_timer >= ANIMATION_FRAME_TIME:
                self.anim_timer = 0.0
                self.frame_index = (self.frame_index + 1) % len(frames)
            self.image = frames[self.frame_index]
        else:
            self.image = (self.game.player_fallback if self.facing >= 0
                          else self.game.player_fallback_flipped)

    def update(self, dt):
        keys = pg.key.get_pressed()
        self.vel.x = 0
        if keys[pg.K_LEFT] or keys[pg.K_a]:
            self.vel.x = -PLAYER_SPEED
            self.facing = -1
        elif keys[pg.K_RIGHT] or keys[pg.K_d]:
            self.vel.x = PLAYER_SPEED
            self.facing = 1

        # Variable jump height: if SPACE is released while the player is still
        # moving up fast, cut the upward speed. Tap = small hop, hold = full jump.
        if self.vel.y < JUMP_CUT_VELOCITY and not keys[pg.K_SPACE]:
            self.vel.y = JUMP_CUT_VELOCITY

        platforms = self.game.solid_platforms   # one-way platforms are ignored sideways

        # Horizontal movement
        self.pos.x += self.vel.x
        self.rect.midbottom = (round(self.pos.x), round(self.pos.y))
        for platform in platforms:
            if self.rect.colliderect(platform):
                if self.vel.x > 0:
                    self.rect.right = platform.left
                elif self.vel.x < 0:
                    self.rect.left = platform.right
                self.pos.x = self.rect.centerx

        # Walls at the room edges: never walk past ROOM_LEFT / ROOM_RIGHT.
        if self.rect.left < ROOM_LEFT:
            self.rect.left = ROOM_LEFT
            self.pos.x = self.rect.centerx
        elif self.rect.right > ROOM_RIGHT:
            self.rect.right = ROOM_RIGHT
            self.pos.x = self.rect.centerx

        # Vertical movement
        old_bottom = self.rect.bottom
        old_top = self.rect.top
        self.vel.y = min(self.vel.y + PLAYER_GRAVITY, MAX_FALL_SPEED)
        self.pos.y += self.vel.y
        self.rect.midbottom = (round(self.pos.x), round(self.pos.y))

        self.on_ground = False
        for platform in platforms:
            if self.rect.colliderect(platform):
                if self.vel.y >= 0 and old_bottom <= platform.top:
                    self.rect.bottom = platform.top
                    self.vel.y = 0
                    self.on_ground = True
                elif self.vel.y < 0 and old_top >= platform.bottom:
                    self.rect.top = platform.bottom
                    self.vel.y = 0

        # One-way (floating) platforms: only catch the player while FALLING onto
        # them from above. Going up, or walking into their side, passes through.
        if self.vel.y >= 0:
            for platform in self.game.one_way_platforms:
                if self.rect.colliderect(platform) and old_bottom <= platform.top:
                    self.rect.bottom = platform.top
                    self.vel.y = 0
                    self.on_ground = True

        self.pos.y = self.rect.bottom

        if self.on_ground and self.vel.x != 0:
            self.footstep_timer += dt
            if self.footstep_timer >= 0.32:
                self.footstep_timer = 0
                self.game.play_sound("footsteps")
        else:
            self.footstep_timer = 0

        self.animate(dt)

    def respawn(self):
        """Back to the original starting position."""
        self.pos = vec(PLAYER_START)
        self.vel = vec(0, 0)
        self.rect.midbottom = PLAYER_START
        self.on_ground = False

    def jump(self):
        if self.on_ground:
            self.vel.y = PLAYER_JUMP
            self.on_ground = False
            self.game.play_sound("jump")


class Furniture(pg.sprite.Sprite):
    def __init__(self, game, name, rect, item_key=None, pushable=False,
                 active=True, move_msg=None):
        super().__init__()
        self.active = active        # inactive furniture is invisible and can't be used
        self.move_msg = move_msg
        self.game = game
        self.name = name
        self.rect = pg.Rect(rect)
        self.item_key = item_key
        self.pushable = pushable
        self.searched = False
        self.moved = False

    def interact(self):
        if self.pushable and not self.moved:
            self.rect.x += 75
            self.moved = True
            self.game.play_sound("furniture")
            self.game.reveal_item(self.item_key, self)
            return self.move_msg or f"You moved the {self.name}!"
        if not self.pushable and not self.searched:
            self.searched = True
            self.game.play_sound("open")
            self.game.reveal_item(self.item_key, self)
            return f"You searched the {self.name}!"
        return f"Nothing else inside the {self.name}."


class Collectible(pg.sprite.Sprite):
    def __init__(self, game, key, english, german, midbottom):
        super().__init__(game.collectibles)
        self.game = game
        self.key = key
        self.english = english
        self.german = german
        self.image = game.object_images.get(key)
        if self.image is None:
            self.image = pg.Surface((38, 34), pg.SRCALPHA)
            pg.draw.ellipse(self.image, PINK, self.image.get_rect())
        self.rect = self.image.get_rect(midbottom=midbottom)   # sits on top of its furniture

    def update(self, dt):
        if self.rect.colliderect(self.game.player.rect):
            self.game.collect_word(self)