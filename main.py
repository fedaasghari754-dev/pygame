from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame


WIDTH = 900
HEIGHT = 640
FPS = 60
PLAYER_SPEED = 430
PLAYER_INVULN_MS = 1200
LEVEL_SCORE_STEP = 22
MAX_LIVES = 3

ROOT = Path(__file__).resolve().parent
ASSET_DIR = ROOT / "assets"
HIGH_SCORE_FILE = ROOT / "high_score.txt"


@dataclass(frozen=True)
class LevelTheme:
    name: str
    filenames: tuple[str, ...]
    accent: tuple[int, int, int]
    danger: tuple[int, int, int]


LEVEL_THEMES = [
    LevelTheme(
        "Static Warmup",
        ("level_1_tesla_tongue.jpg", "albert einstein y nikola tesla ABRIR BOCA LENGUA.jpg"),
        (102, 255, 232),
        (255, 85, 85),
    ),
    LevelTheme(
        "Cosmic Current",
        ("level_2_space_lab.jpg", "Nikolas tesla e albert Einstein.jpg"),
        (160, 210, 255),
        (255, 153, 74),
    ),
    LevelTheme(
        "Focus Rush",
        ("level_3_focus.png", "Screenshot 2026-06-11 at 9.32.46*am.png"),
        (255, 218, 96),
        (255, 88, 150),
    ),
    LevelTheme(
        "Useful Mode",
        ("level_4_useful.png", "Screenshot 2026-06-16 at 12.52.39*pm.png"),
        (126, 255, 154),
        (255, 210, 67),
    ),
    LevelTheme(
        "Pain Protocol",
        ("level_5_pain.png", "Screenshot 2026-06-16 at 12.54.04*pm.png"),
        (193, 152, 255),
        (255, 104, 104),
    ),
]


OBSTACLE_WORDS = ["BUG", "LAG", "TYPO", "ERROR", "CRASH", "404", "NOPE"]
PICKUP_WORDS = ["SPARK", "IQ", "XP", "ZAP"]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def scale_to_cover(source: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    target_w, target_h = size
    src_w, src_h = source.get_size()
    scale = max(target_w / src_w, target_h / src_h)
    scaled = pygame.transform.smoothscale(source, (math.ceil(src_w * scale), math.ceil(src_h * scale)))
    result = pygame.Surface(size).convert()
    x = (target_w - scaled.get_width()) // 2
    y = (target_h - scaled.get_height()) // 2
    result.blit(scaled, (x, y))
    return result


def make_fallback_background(size: tuple[int, int], theme: LevelTheme) -> pygame.Surface:
    surf = pygame.Surface(size).convert()
    top = theme.accent
    bottom = (10, 13, 22)
    height = size[1]
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(top[i] * (1 - t) * 0.42 + bottom[i] * t) for i in range(3))
        pygame.draw.line(surf, color, (0, y), (size[0], y))
    return surf


def resolve_theme_image(theme: LevelTheme) -> Path | None:
    for pattern in theme.filenames:
        matches = sorted(ASSET_DIR.glob(pattern))
        if matches:
            return matches[0]
    return None


def load_backgrounds(size: tuple[int, int]) -> list[pygame.Surface]:
    backgrounds: list[pygame.Surface] = []
    for theme in LEVEL_THEMES:
        image_path = resolve_theme_image(theme)
        try:
            if image_path is None:
                raise pygame.error("missing level background")
            image = pygame.image.load(str(image_path)).convert()
            backgrounds.append(scale_to_cover(image, size))
        except pygame.error:
            backgrounds.append(make_fallback_background(size, theme))
    return backgrounds


def load_high_score() -> int:
    try:
        return int(HIGH_SCORE_FILE.read_text(encoding="utf-8").strip() or "0")
    except (OSError, ValueError):
        return 0


def save_high_score(score: int) -> None:
    try:
        HIGH_SCORE_FILE.write_text(str(score), encoding="utf-8")
    except OSError:
        pass


class Player:
    def __init__(self) -> None:
        self.rect = pygame.Rect(0, 0, 58, 74)
        self.rect.midbottom = (WIDTH // 2, HEIGHT - 34)
        self.invulnerable_until = 0

    def reset(self) -> None:
        self.rect.midbottom = (WIDTH // 2, HEIGHT - 34)
        self.invulnerable_until = 0

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        x_axis = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        y_axis = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])

        if x_axis and y_axis:
            x_axis *= 0.7071
            y_axis *= 0.7071

        self.rect.x += round(x_axis * PLAYER_SPEED * dt)
        self.rect.y += round(y_axis * PLAYER_SPEED * dt)
        self.rect.clamp_ip(pygame.Rect(22, 92, WIDTH - 44, HEIGHT - 120))

    def hitbox(self) -> pygame.Rect:
        return self.rect.inflate(-20, -16)

    def draw(self, surf: pygame.Surface, accent: tuple[int, int, int], now: int) -> None:
        blink = self.invulnerable_until > now and (now // 90) % 2 == 0
        if blink:
            return

        glow = pygame.Surface((92, 110), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*accent, 62), glow.get_rect())
        surf.blit(glow, glow.get_rect(center=self.rect.center))

        body = [
            (self.rect.centerx, self.rect.top),
            (self.rect.right, self.rect.centery + 10),
            (self.rect.centerx + 18, self.rect.bottom),
            (self.rect.centerx, self.rect.bottom - 16),
            (self.rect.centerx - 18, self.rect.bottom),
            (self.rect.left, self.rect.centery + 10),
        ]
        pygame.draw.polygon(surf, (24, 30, 42), body)
        pygame.draw.polygon(surf, accent, body, 3)
        pygame.draw.circle(surf, (245, 252, 255), (self.rect.centerx, self.rect.centery - 8), 10)
        pygame.draw.line(surf, accent, (self.rect.centerx, self.rect.bottom - 6), (self.rect.centerx, self.rect.bottom + 14), 5)


class Obstacle:
    def __init__(self, level: int, danger: tuple[int, int, int]) -> None:
        size = random.randint(34, min(78, 38 + level * 7))
        self.rect = pygame.Rect(random.randint(30, WIDTH - 30 - size), -size - 12, size, size)
        self.speed = random.uniform(145 + level * 25, 230 + level * 42)
        self.drift = random.uniform(-44 - level * 2, 44 + level * 2)
        self.phase = random.uniform(0, math.tau)
        self.rotation = random.uniform(0, 360)
        self.spin = random.uniform(-130, 130)
        self.color = danger
        self.word = random.choice(OBSTACLE_WORDS)

    def update(self, dt: float, level: int) -> None:
        self.phase += dt * (2.4 + level * 0.12)
        self.rotation += self.spin * dt
        self.rect.y += round(self.speed * dt)
        self.rect.x += round((self.drift + math.sin(self.phase) * 28) * dt)
        if self.rect.left < 16:
            self.rect.left = 16
            self.drift *= -1
        if self.rect.right > WIDTH - 16:
            self.rect.right = WIDTH - 16
            self.drift *= -1

    def offscreen(self) -> bool:
        return self.rect.top > HEIGHT + 80

    def hitbox(self) -> pygame.Rect:
        return self.rect.inflate(-10, -10)

    def draw(self, surf: pygame.Surface, font: pygame.font.Font) -> None:
        center = self.rect.center
        radius = self.rect.width // 2
        glow = pygame.Surface((radius * 4, radius * 4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.color, 52), (radius * 2, radius * 2), radius * 2)
        surf.blit(glow, glow.get_rect(center=center))

        points = []
        for i in range(8):
            angle = math.radians(self.rotation + i * 45)
            distance = radius * (1.0 if i % 2 == 0 else 0.68)
            points.append((center[0] + math.cos(angle) * distance, center[1] + math.sin(angle) * distance))
        pygame.draw.polygon(surf, (39, 17, 24), points)
        pygame.draw.polygon(surf, self.color, points, 3)

        if self.rect.width > 42:
            label = font.render(self.word, True, (255, 245, 238))
            surf.blit(label, label.get_rect(center=center))


class Pickup:
    def __init__(self, level: int, accent: tuple[int, int, int]) -> None:
        size = random.randint(24, 34)
        self.rect = pygame.Rect(random.randint(35, WIDTH - 35 - size), -size, size, size)
        self.speed = random.uniform(120 + level * 18, 175 + level * 30)
        self.phase = random.uniform(0, math.tau)
        self.accent = accent
        self.word = random.choice(PICKUP_WORDS)

    def update(self, dt: float, level: int) -> None:
        self.phase += dt * (3.2 + level * 0.1)
        self.rect.y += round(self.speed * dt)
        self.rect.x += round(math.sin(self.phase) * 60 * dt)

    def offscreen(self) -> bool:
        return self.rect.top > HEIGHT + 50

    def draw(self, surf: pygame.Surface, font: pygame.font.Font) -> None:
        center = self.rect.center
        radius = self.rect.width // 2
        glow = pygame.Surface((radius * 5, radius * 5), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.accent, 74), (radius * 2 + radius // 2, radius * 2 + radius // 2), radius * 2)
        surf.blit(glow, glow.get_rect(center=center))
        pygame.draw.circle(surf, (12, 18, 26), center, radius)
        pygame.draw.circle(surf, self.accent, center, radius, 3)
        pygame.draw.line(surf, (255, 255, 255), (center[0] - 8, center[1]), (center[0] + 8, center[1]), 3)
        pygame.draw.line(surf, (255, 255, 255), (center[0], center[1] - 8), (center[0], center[1] + 8), 3)


class Particle:
    def __init__(self, pos: tuple[int, int], color: tuple[int, int, int], burst: bool = False) -> None:
        speed = random.uniform(80, 260 if burst else 130)
        angle = random.uniform(0, math.tau)
        self.x, self.y = pos
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.life = random.uniform(0.25, 0.75 if burst else 0.45)
        self.max_life = self.life
        self.color = color
        self.radius = random.uniform(2.2, 5.5 if burst else 3.4)

    def update(self, dt: float) -> None:
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 90 * dt

    def draw(self, surf: pygame.Surface) -> None:
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.max_life))
        color = (*self.color, alpha)
        dot = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.circle(dot, color, (8, 8), int(self.radius))
        surf.blit(dot, dot.get_rect(center=(self.x, self.y)))


class Game:
    def __init__(self, smoke_test: bool = False) -> None:
        pygame.init()
        pygame.display.set_caption("Einstein Tesla Level Rush")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 18, bold=True)
        self.big_font = pygame.font.SysFont("arial", 58, bold=True)
        self.mid_font = pygame.font.SysFont("arial", 30, bold=True)
        self.small_font = pygame.font.SysFont("arial", 15)
        self.backgrounds = load_backgrounds((WIDTH, HEIGHT))
        self.player = Player()
        self.obstacles: list[Obstacle] = []
        self.pickups: list[Pickup] = []
        self.particles: list[Particle] = []
        self.rng = random.Random()
        self.high_score = load_high_score()
        self.smoke_test = smoke_test
        self.running = True
        self.state = "playing" if smoke_test else "menu"
        self.reset()

    def reset(self) -> None:
        self.player.reset()
        self.obstacles.clear()
        self.pickups.clear()
        self.particles.clear()
        self.score = 0
        self.lives = MAX_LIVES
        self.level = 1
        self.prev_level = 1
        self.survival_score_timer = 0.0
        self.spawn_timer = 0.0
        self.pickup_timer = 2.0
        self.level_toast_until = pygame.time.get_ticks() + 1500
        self.shake_until = 0

    @property
    def theme_index(self) -> int:
        return (self.level - 1) % len(LEVEL_THEMES)

    @property
    def theme(self) -> LevelTheme:
        return LEVEL_THEMES[self.theme_index]

    def spawn_obstacle(self) -> None:
        self.obstacles.append(Obstacle(self.level, self.theme.danger))
        if self.level >= 4 and random.random() < 0.25 + self.level * 0.025:
            self.obstacles.append(Obstacle(self.level, self.theme.danger))

    def spawn_pickup(self) -> None:
        self.pickups.append(Pickup(self.level, self.theme.accent))

    def add_burst(self, pos: tuple[int, int], color: tuple[int, int, int], amount: int = 16) -> None:
        for _ in range(amount):
            self.particles.append(Particle(pos, color, burst=True))

    def update_level(self) -> None:
        self.prev_level = self.level
        self.level = max(1, self.score // LEVEL_SCORE_STEP + 1)
        if self.level != self.prev_level:
            self.level_toast_until = pygame.time.get_ticks() + 1500
            self.add_burst(self.player.rect.center, self.theme.accent, 26)

    def handle_collisions(self) -> None:
        now = pygame.time.get_ticks()
        player_hitbox = self.player.hitbox()

        for pickup in self.pickups[:]:
            if player_hitbox.colliderect(pickup.rect):
                self.pickups.remove(pickup)
                self.score += 4
                self.add_burst(pickup.rect.center, self.theme.accent, 18)

        if self.player.invulnerable_until > now:
            return

        for obstacle in self.obstacles[:]:
            if player_hitbox.colliderect(obstacle.hitbox()):
                self.obstacles.remove(obstacle)
                self.lives -= 1
                self.player.invulnerable_until = now + PLAYER_INVULN_MS
                self.shake_until = now + 280
                self.add_burst(obstacle.rect.center, self.theme.danger, 28)
                if self.lives <= 0:
                    self.state = "game_over"
                    self.high_score = max(self.high_score, self.score)
                    if not self.smoke_test:
                        save_high_score(self.high_score)
                break

    def update_playing(self, dt: float) -> None:
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys)

        self.survival_score_timer += dt
        if self.survival_score_timer >= 0.85:
            self.survival_score_timer -= 0.85
            self.score += 1

        spawn_every = max(0.28, 0.95 - self.level * 0.065)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn_obstacle()
            self.spawn_timer = spawn_every

        self.pickup_timer -= dt
        if self.pickup_timer <= 0:
            self.spawn_pickup()
            self.pickup_timer = max(1.3, 3.4 - self.level * 0.12)

        for obstacle in self.obstacles[:]:
            obstacle.update(dt, self.level)
            if obstacle.offscreen():
                self.obstacles.remove(obstacle)
                self.score += 1

        for pickup in self.pickups[:]:
            pickup.update(dt, self.level)
            if pickup.offscreen():
                self.pickups.remove(pickup)

        for particle in self.particles[:]:
            particle.update(dt)
            if particle.life <= 0:
                self.particles.remove(particle)

        self.handle_collisions()
        self.update_level()

    def draw_background(self) -> None:
        self.screen.blit(self.backgrounds[self.theme_index], (0, 0))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 6, 12, 96))
        self.screen.blit(overlay, (0, 0))

        now = pygame.time.get_ticks()
        for y in range(0, HEIGHT, 5):
            alpha = 14 if (y + now // 35) % 30 < 6 else 4
            pygame.draw.line(self.screen, (255, 255, 255, alpha), (0, y), (WIDTH, y))

        for i in range(26):
            x = (i * 91 + now // (13 + i % 5)) % WIDTH
            y = (i * 47 + now // (21 + i % 3)) % HEIGHT
            color = self.theme.accent if i % 3 == 0 else (255, 255, 255)
            pygame.draw.circle(self.screen, color, (x, y), 1 + (i % 2))

    def draw_ui(self) -> None:
        theme = self.theme
        hud = pygame.Surface((WIDTH, 70), pygame.SRCALPHA)
        hud.fill((7, 11, 19, 150))
        self.screen.blit(hud, (0, 0))
        pygame.draw.line(self.screen, (*theme.accent, 190), (0, 70), (WIDTH, 70), 2)

        level_label = f"LVL {self.level}: {theme.name}"
        score_label = f"SCORE {self.score}"
        high_label = f"BEST {self.high_score}"
        lives_label = "LIVES " + " ".join("x" for _ in range(self.lives))

        for label, x in [(level_label, 24), (score_label, 340), (high_label, 510), (lives_label, 690)]:
            rendered = self.font.render(label, True, (244, 248, 255))
            self.screen.blit(rendered, (x, 24))

        progress = (self.score % LEVEL_SCORE_STEP) / LEVEL_SCORE_STEP
        pygame.draw.rect(self.screen, (24, 30, 42), (24, 54, 230, 8), border_radius=4)
        pygame.draw.rect(self.screen, theme.accent, (24, 54, int(230 * progress), 8), border_radius=4)

    def draw_center_text(self, title: str, lines: list[str], accent: tuple[int, int, int]) -> None:
        panel = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 126))
        self.screen.blit(panel, (0, 0))

        title_render = self.big_font.render(title, True, (255, 255, 255))
        self.screen.blit(title_render, title_render.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100)))
        pygame.draw.line(self.screen, accent, (WIDTH // 2 - 220, HEIGHT // 2 - 58), (WIDTH // 2 + 220, HEIGHT // 2 - 58), 4)

        for index, line in enumerate(lines):
            color = accent if index == 0 else (235, 240, 250)
            rendered = self.mid_font.render(line, True, color)
            self.screen.blit(rendered, rendered.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 10 + index * 42)))

    def draw_level_toast(self) -> None:
        now = pygame.time.get_ticks()
        if now > self.level_toast_until:
            return
        text = self.mid_font.render(f"LEVEL {self.level} - {self.theme.name}", True, self.theme.accent)
        backing = pygame.Surface((text.get_width() + 42, text.get_height() + 24), pygame.SRCALPHA)
        backing.fill((4, 8, 14, 188))
        rect = backing.get_rect(center=(WIDTH // 2, 104))
        self.screen.blit(backing, rect)
        pygame.draw.rect(self.screen, self.theme.accent, rect, 2, border_radius=8)
        self.screen.blit(text, text.get_rect(center=rect.center))

    def draw(self) -> None:
        now = pygame.time.get_ticks()
        offset = (0, 0)
        if now < self.shake_until:
            offset = (random.randint(-5, 5), random.randint(-5, 5))

        world = pygame.Surface((WIDTH, HEIGHT)).convert_alpha()
        original_screen = self.screen
        self.screen = world
        self.draw_background()
        for pickup in self.pickups:
            pickup.draw(self.screen, self.small_font)
        for obstacle in self.obstacles:
            obstacle.draw(self.screen, self.small_font)
        for particle in self.particles:
            particle.draw(self.screen)
        self.player.draw(self.screen, self.theme.accent, now)
        self.draw_ui()
        self.draw_level_toast()

        if self.state == "menu":
            self.draw_center_text(
                "LEVEL RUSH",
                ["SPACE to start", "Arrow keys or WASD to move", "Collect sparks. Dodge the chaos."],
                self.theme.accent,
            )
        elif self.state == "paused":
            self.draw_center_text("PAUSED", ["P to continue", "ESC to quit"], self.theme.accent)
        elif self.state == "game_over":
            self.draw_center_text(
                "GAME OVER",
                [f"Score {self.score}   Best {self.high_score}", "SPACE to run it back"],
                self.theme.danger,
            )

        self.screen = original_screen
        self.screen.fill((0, 0, 0))
        self.screen.blit(world, offset)
        pygame.display.flip()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_ESCAPE:
            self.running = False
        elif event.key == pygame.K_SPACE:
            if self.state in {"menu", "game_over"}:
                self.reset()
                self.state = "playing"
        elif event.key == pygame.K_p and self.state in {"playing", "paused"}:
            self.state = "paused" if self.state == "playing" else "playing"

    def run(self) -> None:
        smoke_started = pygame.time.get_ticks()
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)

            if self.state == "playing":
                self.update_playing(dt)
            else:
                for particle in self.particles[:]:
                    particle.update(dt)
                    if particle.life <= 0:
                        self.particles.remove(particle)

            self.draw()

            if self.smoke_test and pygame.time.get_ticks() - smoke_started > 1500:
                self.running = False

        pygame.quit()


def main() -> None:
    smoke_test = "--smoke-test" in sys.argv
    Game(smoke_test=smoke_test).run()


if __name__ == "__main__":
    main()
