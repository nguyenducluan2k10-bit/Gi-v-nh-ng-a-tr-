\# karaoke.py
# Yêu cầu: pygame (pip install pygame)
# Cấu hình: chỉnh các biến dưới đây cho phù hợp với file của bạn.

import os
import sys
import math
import random
import pygame
from pygame import gfxdraw

# ------------------- CẤU HÌNH (thay đổi tại đây) --------------------
BACKGROUND_FILE = "background.jpg"  # ảnh nền (bạn cung cấp)
MUSIC_FILE = "music.mp3"            # file nhạc (bạn cung cấp)
LRC_FILE = "lyrics.lrc"             # nếu có, chương trình sẽ dùng để sync; không bắt buộc
SCREEN_W, SCREEN_H = 1280, 720
FPS = 60
LEFT_AREA_WIDTH = SCREEN_W // 2     # khu vực lyrics (bên trái)
FONT_PATH = None                    # None để dùng font hệ thống mặc định, hoặc đặt đường dẫn tới .ttf
TITLE = "Karaoke - Lyrics chạy theo nhạc"
# --------------------------------------------------------------------

# Lời bài hát (nếu không dùng LRC): (bạn đã cung cấp — mình chép vào đây)
RAW_LYRICS = """Gio thoi chieu nghieng nghieng nga nghieng
Gio thoi tran qua goc pho
Lu tre con ngay tho lam sao
Gio thi lai dinh mua rao

Lu tre chay ngay sang nha ben
Chung minh can ngay cho tron
Tron khoi tran mua dong ke ben
Doa nat tu thang nam nao

Gio thoi chieu nghieng nghieng nga nghieng
Gio thoi tran qua goc pho
Lu tre con ngay tho lam sao
Gio thi lai dinh mua rao

Lu tre chay ngay sang nha ben
Chung minh can ngay cho tron""".splitlines()

# ------------------- Hàm tiện ích -------------------
def parse_lrc(path):
    """
    Parse simple .lrc with lines like [mm:ss.xx]text
    Returns list of (time_ms, text) sorted by time.
    """
    items = []
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            # tìm mọi [mm:ss.xx] trong dòng
            idx = 0
            times = []
            while idx < len(line) and line[idx] == '[':
                end = line.find(']', idx)
                if end == -1:
                    break
                tag = line[idx+1:end]
                idx = end + 1
                # parse mm:ss.xx hoặc mm:ss
                try:
                    parts = tag.split(":")
                    mm = int(parts[0])
                    ss = float(parts[1])
                    ms = int((mm*60 + ss) * 1000)
                    times.append(ms)
                except Exception:
                    continue
            text = line[idx:].strip()
            for t in times:
                items.append((t, text))
    items.sort(key=lambda x: x[0])
    return items

def seconds_to_ms(t):
    return int(t * 1000)

# ------------------- Setup pygame -------------------
pygame.init()
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption(TITLE)
clock = pygame.time.Clock()

# Load background image if có
def load_background(path):
    if not os.path.exists(path):
        return None
    try:
        img = pygame.image.load(path).convert()
        img = pygame.transform.smoothscale(img, (SCREEN_W, SCREEN_H))
        return img
    except Exception as e:
        print("Không thể load background:", e)
        return None

background_img = load_background(BACKGROUND_FILE)

# Load music (pygame mixer)
pygame.mixer.init()
if not os.path.exists(MUSIC_FILE):
    print(f"Khong tim thay file nhac '{MUSIC_FILE}'. Vui long kiem tra name/duoi.")
else:
    try:
        pygame.mixer.music.load(MUSIC_FILE)
    except Exception as e:
        print("Loi khi load nhac:", e)

# Try to get music length via pygame.mixer.Sound (works with many formats)
def get_music_length_seconds(path):
    try:
        s = pygame.mixer.Sound(path)
        return s.get_length()
    except Exception:
        # fallback: unknown length -> return None
        return None

music_length = None
if os.path.exists(MUSIC_FILE):
    music_length = get_music_length_seconds(MUSIC_FILE)

# Fonts
if FONT_PATH and os.path.exists(FONT_PATH):
    base_font = pygame.font.Font(FONT_PATH, 28)
    big_font = pygame.font.Font(FONT_PATH, 42)
else:
    base_font = pygame.font.SysFont("sans", 26)
    big_font = pygame.font.SysFont("sans", 36)

# ------------------- Lyrics data -------------------
# Nếu có lrc, dùng nó
lrc_items = parse_lrc(LRC_FILE)
if lrc_items:
    # convert to arrays start_times, lines
    lyrics_times = [t for (t, _) in lrc_items]
    lyrics_texts = [txt for (_, txt) in lrc_items]
else:
    # dùng RAW_LYRICS (loại bỏ dòng rỗng cuối cùng)
    lyrics_texts = [l for l in RAW_LYRICS if l.strip() != ""]
    # nếu có music_length, chia đều, ngược lại mặc định 4s/dòng
    if music_length:
        duration_total = music_length
        per = duration_total / max(1, len(lyrics_texts))
        lyrics_times = [int(i * per * 1000) for i in range(len(lyrics_texts))]
    else:
        # fallback 4s per line
        per = 4.0
        lyrics_times = [int(i * per * 1000) for i in range(len(lyrics_texts))]

# For easier access, build list of (start_ms, text, duration_ms)
line_count = len(lyrics_texts)
line_starts = lyrics_times[:]
line_durations = []
for i in range(line_count):
    start = line_starts[i]
    if i + 1 < line_count:
        dur = line_starts[i+1] - start
    else:
        # last line duration: if we have music_length, use remaining; else 4000ms
        if music_length:
            total_ms = int(music_length * 1000)
            dur = max(2000, total_ms - start)
        else:
            dur = 4000
    if dur <= 0:
        dur = 3000
    line_durations.append(dur)

lyrics = [{"start": line_starts[i], "dur": line_durations[i], "text": lyrics_texts[i]} for i in range(line_count)]

# ------------------- Particles (hiệu ứng bên phải) -------------------
class Particle:
    def __init__(self):
        self.reset()
    def reset(self):
        self.x = random.uniform(LEFT_AREA_WIDTH + 20, SCREEN_W - 20)
        self.y = random.uniform(20, SCREEN_H - 20)
        self.vx = random.uniform(-0.3, 0.3)
        self.vy = random.uniform(-0.5, -1.5)
        self.size = random.randint(2, 6)
        self.alpha = random.randint(80, 200)
        self.life = random.randint(2000, 6000)
        self.birth = pygame.time.get_ticks()
    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        if pygame.time.get_ticks() - self.birth > self.life or self.y < -10 or self.x < LEFT_AREA_WIDTH:
            self.reset()

particles = [Particle() for _ in range(40)]

# ------------------- Draw helpers -------------------
def draw_text(surface, text, font, pos, color=(255,255,255), aa=True):
    txt = font.render(text, aa, color)
    surface.blit(txt, pos)
    return txt.get_rect(topleft=pos)

def draw_rounded_rect(surf, rect, color, radius=8):
    x, y, w, h = rect
    try:
        pygame.draw.rect(surf, color, rect, border_radius=radius)
    except TypeError:
        # fallback (older pygame)
        pygame.draw.rect(surf, color, rect)

# Karaoke draw area: left side; show several lines, with current highlighted and progress bar
def render_lyrics_area(surface, elapsed_ms):
    area = pygame.Surface((LEFT_AREA_WIDTH, SCREEN_H), pygame.SRCALPHA)
    # semi-transparent dark overlay for readability
    draw_rounded_rect(area, (0, 0, LEFT_AREA_WIDTH, SCREEN_H), (0,0,0,120), radius=0)
    # padding
    pad_x = 24
    pad_y = 36
    line_spacing = 12
    # determine current index
    idx = 0
    for i, ln in enumerate(lyrics):
        if elapsed_ms >= ln["start"]:
            idx = i
    # compute progress within current line
    cur = lyrics[idx]
    progress = max(0.0, min(1.0, (elapsed_ms - cur["start"]) / cur["dur"])) if cur["dur"]>0 else 1.0

    # show a window of lines: previous 3, current, next 3
    start_show = max(0, idx - 3)
    end_show = min(line_count, idx + 4)
    y = pad_y
    for i in range(start_show, end_show):
        ln = lyrics[i]["text"]
        # fade factor: current full opacity, previous faded
        if i == idx:
            alpha = 255
            font = big_font
            color = (255, 240, 180)
        else:
            # fade more as further from idx
            dist = abs(i - idx)
            alpha = max(60, 255 - dist*80)
            font = base_font
            color = (220, 220, 220)
        # compute fade-in/out for the current line start/end
        if i == idx:
            # small vertical pop (ease)
            ease = 1.0 + 0.08 * math.sin(progress * math.pi)
            # render
            txt_surf = font.render(ln, True, color)
            txt_surf.set_alpha(alpha)
            # scale a touch using ease (do not distort, simulate pop by offset)
            txt_rect = txt_surf.get_rect(topleft=(pad_x, y))
            area.blit(txt_surf, txt_rect)
            # draw karaoke progress under current line (a filled rect behind text)
            text_w = txt_rect.width
            bar_h = 8
            bar_y = y + txt_rect.height + 6
            # background bar
            bar_bg_rect = (pad_x, bar_y, text_w, bar_h)
            pygame.draw.rect(area, (60,60,60,200), bar_bg_rect)
            # progress
            bar_rect = (pad_x, bar_y, int(text_w * progress), bar_h)
            pygame.draw.rect(area, (255,200,60), bar_rect)
        else:
            txt_surf = font.render(ln, True, color)
            txt_surf.set_alpha(alpha)
            area.blit(txt_surf, (pad_x, y))
        y += font.get_linesize() + line_spacing

    # small header
    draw_text(area, "Lyrics", big_font, (pad_x, 6), (240,240,240))
    # blit area to main surface
    surface.blit(area, (0,0))

# Right-side effects
def render_effects(surface, dt):
    # if background exists, blend a slight overlay; else fill gradient
    r_area = pygame.Surface((SCREEN_W - LEFT_AREA_WIDTH, SCREEN_H), pygame.SRCALPHA)
    # soft overlay
    r_area.fill((0,0,0,40))
    # draw particles
    for p in particles:
        p.update(dt)
        # small glow
        x = int(p.x - LEFT_AREA_WIDTH)
        y = int(p.y)
        size = p.size
        alpha = p.alpha
        # draw circle with alpha
        s = pygame.Surface((size*4, size*4), pygame.SRCALPHA)
        pygame.draw.circle(s, (255,255,255,alpha), (size*2, size*2), size)
        r_area.blit(s, (x - size*2, y - size*2))
    surface.blit(r_area, (LEFT_AREA_WIDTH, 0))

# ------------------- Main loop -------------------
def main():
    running = True
    started = False
    start_ticks = 0  # pygame.time.get_ticks at music start
    paused = False

    # Instructions overlay (once)
    info_small = pygame.font.SysFont("sans", 16).render("Nhan SPACE de phat/tam dung         ._.         ESC de thoat.", True, (230,230,230))

    # Start playing music
    if os.path.exists(MUSIC_FILE):
        try:
            pygame.mixer.music.play()
            started = True
            start_ticks = pygame.time.get_ticks()
        except Exception as e:
            print("Khong the phat nhac:", e)

    while running:
        dt = clock.tick(FPS)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_SPACE:
                    if not started and os.path.exists(MUSIC_FILE):
                        try:
                            pygame.mixer.music.play()
                            start_ticks = pygame.time.get_ticks()
                            started = True
                            paused = False
                        except Exception as e:
                            print("Loi play:", e)
                    else:
                        if not paused:
                            pygame.mixer.music.pause()
                            paused = True
                        else:
                            pygame.mixer.music.unpause()
                            paused = False
                            # adjust start_ticks to keep time consistent
                            # note: pygame.mixer.music.get_pos() returns ms since play (excluding pauses)
                            # simpler approach: when unpausing we don't adjust start_ticks; we'll rely on get_pos below
                # else: ignore

        # compute elapsed_ms
        if started:
            # try to use pygame.mixer.music.get_pos() which returns ms since music started (or -1)
            pos = pygame.mixer.music.get_pos()
            if pos != -1 and pos != 0:
                # pos is ms since music started, but on some builds it's -1 or 0; fallback to ticks-based
                elapsed_ms = pos
            else:
                # fallback to ticks
                elapsed_ms = pygame.time.get_ticks() - start_ticks
        else:
            # not started -> elapsed 0
            elapsed_ms = 0

        # draw background (full screen)
        if background_img:
            screen.blit(background_img, (0,0))
        else:
            # fallback plain gradient
            screen.fill((18, 24, 32))

        # darken left side a little for legibility
        left_overlay = pygame.Surface((LEFT_AREA_WIDTH, SCREEN_H), pygame.SRCALPHA)
        left_overlay.fill((0,0,0,100))
        screen.blit(left_overlay, (0,0))

        # render lyrics left
        render_lyrics_area(screen, elapsed_ms)

        # render effects right
        render_effects(screen, dt)

        # top-left info
        screen.blit(info_small, (10, SCREEN_H - 26))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
