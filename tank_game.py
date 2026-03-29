"""
Tank Battle — CMAA5043 Lab 5
Author : Xuemeng ZHOU
Canvas : 800 × 600  |  Tank : 40 × 40 px

Assignments implemented
  No.1  Bug-fix  : tank movement clamped so the tank never leaves the canvas
  No.2a Feature  : Enemy targets that patrol and can be destroyed
  No.2b Feature  : Visual feedback — particle explosions + screen-shake + HUD flash
  No.2c Feature  : Landscape — scrolling parallax hills, trees and ground tiles

Controls
  WASD / Arrow keys  move tank
  SPACE              fire
  R                  restart after game-over
  ESC                quit
"""

import pygame
import math
import random
import sys
from dataclasses import dataclass, field
from typing import List

# ── constants ────────────────────────────────────────────────────────────────

W, H           = 800, 600
FPS            = 60
TANK_SIZE      = 40
BULLET_R       = 5
BULLET_SPEED   = 9
ENEMY_BULLET_SPEED = 4
TANK_SPEED     = 3
ENEMY_SPEED    = 1.2
ENEMY_SHOOT_CD = 90        # frames between enemy shots
ENEMY_COUNT    = 4
PLAYER_HP      = 3

# colour palette
C_SKY       = (135, 195, 235)
C_SKY2      = ( 80, 140, 200)
C_GROUND    = ( 94, 160,  75)
C_DIRT      = (160, 120,  60)
C_DARK      = ( 30,  35,  40)
C_WHITE     = (255, 255, 255)
C_RED       = (220,  50,  50)
C_ORANGE    = (255, 140,  20)
C_YELLOW    = (255, 220,  40)
C_CYAN      = ( 80, 220, 220)
C_GREEN     = ( 60, 200,  80)
C_PURPLE    = (180,  60, 220)
C_GREY      = (140, 140, 150)
C_LTGREY    = (200, 200, 210)
C_HUD_BG    = ( 20,  25,  35, 200)

# ── helpers ──────────────────────────────────────────────────────────────────

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def lerp(a, b, t):
    return a + (b - a) * t

# ── particle system ──────────────────────────────────────────────────────────

@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: int          # frames remaining
    max_life: int
    radius: float
    color: tuple
    gravity: float = 0.18

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += self.gravity
        self.vx *= 0.97
        self.life -= 1

    def draw(self, surf):
        alpha = self.life / self.max_life
        r = int(self.radius * alpha)
        if r < 1:
            return
        c = tuple(int(ch * alpha) for ch in self.color)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), r)


class ParticleSystem:
    def __init__(self):
        self.particles: List[Particle] = []

    def explosion(self, x, y, color_palette, count=30, speed=5):
        for _ in range(count):
            angle  = random.uniform(0, math.tau)
            spd    = random.uniform(1, speed)
            life   = random.randint(20, 45)
            radius = random.uniform(3, 8)
            col    = random.choice(color_palette)
            self.particles.append(Particle(
                x, y,
                math.cos(angle) * spd,
                math.sin(angle) * spd,
                life, life, radius, col
            ))

    def sparks(self, x, y, count=8):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            spd   = random.uniform(2, 6)
            life  = random.randint(10, 20)
            self.particles.append(Particle(
                x, y,
                math.cos(angle) * spd,
                math.sin(angle) * spd,
                life, life, 2, C_YELLOW, gravity=0.3
            ))

    def smoke(self, x, y, count=6):
        for _ in range(count):
            vx   = random.uniform(-0.6, 0.6)
            vy   = random.uniform(-1.5, -0.3)
            life = random.randint(25, 50)
            r    = random.uniform(6, 14)
            grey = random.randint(120, 200)
            self.particles.append(Particle(
                x, y, vx, vy, life, life, r,
                (grey, grey, grey), gravity=-0.04
            ))

    def update(self):
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.update()

    def draw(self, surf):
        for p in self.particles:
            p.draw(surf)


# ── landscape ────────────────────────────────────────────────────────────────

class Landscape:
    """Parallax hills + ground + decorative trees."""

    GROUND_Y = H - 80          # top of the ground strip

    def __init__(self):
        self._build_hills()
        self._build_trees()
        self._build_ground_tiles()

    # ---- build geometry -------------------------------------------------

    def _hill_strip(self, n, amp, base_y, seed):
        rng = random.Random(seed)
        pts = [(0, base_y)]
        x   = 0
        while x <= W + 80:
            x  += rng.randint(60, 150)
            y   = base_y - rng.randint(20, amp)
            pts.append((x, y))
        pts.append((W + 100, base_y))
        pts.append((W + 100, H))
        pts.append((0, H))
        return pts

    def _build_hills(self):
        self.far_hill  = self._hill_strip(8, 90,  H - 160, 42)
        self.near_hill = self._hill_strip(6, 60,  H - 110, 77)

    def _build_trees(self):
        rng = random.Random(13)
        self.trees = []
        for _ in range(14):
            x = rng.randint(20, W - 20)
            h = rng.randint(30, 55)
            w = rng.randint(18, 30)
            self.trees.append((x, self.GROUND_Y, h, w))

    def _build_ground_tiles(self):
        self.ground_rects = []
        for i in range(0, W, 40):
            shade = random.Random(i).randint(-12, 12)
            base  = C_GROUND
            col   = tuple(clamp(base[j] + shade, 0, 255) for j in range(3))
            self.ground_rects.append((i, self.GROUND_Y, 40, H - self.GROUND_Y, col))

    # ---- draw -----------------------------------------------------------

    def draw(self, surf):
        # sky gradient
        for row in range(H):
            t   = row / H
            col = tuple(int(lerp(C_SKY[i], C_SKY2[i], t)) for i in range(3))
            pygame.draw.line(surf, col, (0, row), (W, row))

        # far hills
        pygame.draw.polygon(surf, (110, 160, 130), self.far_hill)
        # near hills
        pygame.draw.polygon(surf, (80, 140, 90), self.near_hill)

        # ground tiles
        for (x, y, w, h, col) in self.ground_rects:
            pygame.draw.rect(surf, col, (x, y, w, h))
        # dirt strip
        pygame.draw.rect(surf, C_DIRT, (0, self.GROUND_Y + 8, W, 6))

        # trees
        for (tx, ty, th, tw) in self.trees:
            trunk_w = max(4, tw // 5)
            pygame.draw.rect(surf, (100, 65, 30),
                             (tx - trunk_w // 2, ty - th // 2, trunk_w, th // 2))
            pygame.draw.circle(surf, (40, 130, 60), (tx, ty - th // 2 - 4), tw // 2)
            pygame.draw.circle(surf, (55, 160, 70), (tx, ty - th // 2 - 8), tw // 3)


# ── bullet ───────────────────────────────────────────────────────────────────

@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    owner: str          # "player" or "enemy"
    alive: bool = True

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if not (0 <= self.x <= W and 0 <= self.y <= H):
            self.alive = False

    def draw(self, surf):
        col = C_CYAN if self.owner == "player" else C_RED
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), BULLET_R)
        # glow trail
        trail_col = tuple(c // 3 for c in col)
        pygame.draw.circle(surf, trail_col,
                           (int(self.x - self.vx * 2),
                            int(self.y - self.vy * 2)), BULLET_R + 2)


# ── tank (base class) ────────────────────────────────────────────────────────

class Tank:
    SIZE = TANK_SIZE

    def __init__(self, x, y, color_body, color_turret):
        self.x      = float(x)
        self.y      = float(y)
        self.angle  = 0.0       # turret angle in radians
        self.cb     = color_body
        self.ct     = color_turret
        self.alive  = True
        self.hp     = 1

    @property
    def rect(self):
        s = self.SIZE
        return pygame.Rect(int(self.x - s // 2), int(self.y - s // 2), s, s)

    def draw(self, surf):
        s  = self.SIZE
        hx = int(self.x)
        hy = int(self.y)

        # shadow
        pygame.draw.ellipse(surf, (0, 0, 0, 80),
                            (hx - s // 2 + 4, hy + s // 2 - 6, s - 4, 10))

        # tracks
        track_col = (50, 50, 50)
        for dx in (-s // 2 - 3, s // 2 - 2):
            pygame.draw.rect(surf, track_col,
                             (hx + dx, hy - s // 2 + 4, 5, s - 8))
            for seg in range(4):
                gy = hy - s // 2 + 4 + seg * ((s - 8) // 4)
                pygame.draw.line(surf, (80, 80, 80),
                                 (hx + dx, gy), (hx + dx + 5, gy), 1)

        # body
        body_rect = (hx - s // 2 + 4, hy - s // 2 + 4, s - 8, s - 8)
        pygame.draw.rect(surf, self.cb, body_rect, border_radius=4)
        # highlight
        pygame.draw.rect(surf, tuple(min(255, c + 50) for c in self.cb),
                         (hx - s // 2 + 5, hy - s // 2 + 5, s - 16, 6),
                         border_radius=3)

        # turret
        turret_x = hx + math.cos(self.angle) * (s // 4)
        turret_y = hy + math.sin(self.angle) * (s // 4)
        pygame.draw.circle(surf, self.ct, (hx, hy), s // 4 + 2)
        barrel_end = (
            hx + math.cos(self.angle) * (s // 2 + 4),
            hy + math.sin(self.angle) * (s // 2 + 4),
        )
        pygame.draw.line(surf, self.ct, (hx, hy), barrel_end, 5)
        pygame.draw.line(surf, tuple(min(255, c + 60) for c in self.ct),
                         (hx, hy), barrel_end, 2)

    def fire(self):
        spd = BULLET_SPEED if isinstance(self, PlayerTank) else ENEMY_BULLET_SPEED
        return Bullet(
            self.x + math.cos(self.angle) * (self.SIZE // 2 + 6),
            self.y + math.sin(self.angle) * (self.SIZE // 2 + 6),
            math.cos(self.angle) * spd,
            math.sin(self.angle) * spd,
            owner="player" if isinstance(self, PlayerTank) else "enemy"
        )


# ── player tank ──────────────────────────────────────────────────────────────

class PlayerTank(Tank):
    SHOOT_CD = 20

    def __init__(self):
        super().__init__(W // 2, H - 120, (60, 140, 220), (30, 80, 170))
        self.hp       = PLAYER_HP
        self.shoot_cd = 0
        self.score    = 0

    def update(self, keys):
        # movement
        dx = dy = 0
        if keys[pygame.K_LEFT]  or keys[pygame.K_a]: dx -= TANK_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]: dx += TANK_SPEED
        if keys[pygame.K_UP]    or keys[pygame.K_w]: dy -= TANK_SPEED
        if keys[pygame.K_DOWN]  or keys[pygame.K_s]: dy += TANK_SPEED

        # diagonal normalisation
        if dx and dy:
            dx *= 0.707
            dy *= 0.707

        # ── ASSIGNMENT No.1 BUG FIX ──────────────────────────────────────
        # Clamp position so the 40×40 tank stays fully inside the 800×600 canvas
        half = self.SIZE // 2
        self.x = clamp(self.x + dx, half, W - half)
        self.y = clamp(self.y + dy, half, H - half)
        # ─────────────────────────────────────────────────────────────────

        # turret follows movement direction
        if dx or dy:
            self.angle = math.atan2(dy, dx)

        if self.shoot_cd > 0:
            self.shoot_cd -= 1

    def try_shoot(self):
        if self.shoot_cd == 0:
            self.shoot_cd = self.SHOOT_CD
            return self.fire()
        return None


# ── enemy tank ───────────────────────────────────────────────────────────────

class EnemyTank(Tank):
    PATROL_DIST = 120

    def __init__(self, x, y):
        col  = random.choice([
            ((200, 70, 50), (150, 40, 30)),
            ((180, 60, 160), (120, 30, 110)),
            ((200, 120, 30), (140, 80, 10)),
        ])
        super().__init__(x, y, col[0], col[1])
        self.origin_x  = x
        self.origin_y  = y
        self.patrol_t  = random.uniform(0, math.tau)
        self.shoot_cd  = random.randint(0, ENEMY_SHOOT_CD)
        self.hp        = 2
        self._phase    = random.uniform(0, math.tau)

    def update(self, player_x, player_y):
        # figure-8 patrol around origin
        self.patrol_t += 0.018
        tx = self.origin_x + math.sin(self.patrol_t + self._phase) * self.PATROL_DIST
        ty = self.origin_y + math.sin(2 * (self.patrol_t + self._phase)) * 40

        # boundary clamp for enemies too
        half = self.SIZE // 2
        tx = clamp(tx, half, W - half)
        ty = clamp(ty, half, Landscape.GROUND_Y - half - 5)

        # move toward patrol target
        ex = tx - self.x
        ey = ty - self.y
        dist = math.hypot(ex, ey)
        if dist > 1:
            self.x += ex / dist * ENEMY_SPEED
            self.y += ey / dist * ENEMY_SPEED

        # aim at player
        self.angle = math.atan2(player_y - self.y, player_x - self.x)

        if self.shoot_cd > 0:
            self.shoot_cd -= 1

    def try_shoot(self):
        if self.shoot_cd == 0:
            self.shoot_cd = ENEMY_SHOOT_CD + random.randint(-15, 15)
            return self.fire()
        return None


# ── screen-shake ─────────────────────────────────────────────────────────────

class ScreenShake:
    def __init__(self):
        self.trauma = 0.0

    def trigger(self, amount=0.6):
        self.trauma = min(1.0, self.trauma + amount)

    def update(self):
        self.trauma = max(0.0, self.trauma - 0.035)

    @property
    def offset(self):
        mag  = self.trauma ** 2 * 10
        return (random.uniform(-mag, mag), random.uniform(-mag, mag))


# ── HUD ──────────────────────────────────────────────────────────────────────

class HUD:
    def __init__(self):
        self.font_lg = pygame.font.SysFont("Helvetica Neue", 32, bold=True)
        self.font_sm = pygame.font.SysFont("Helvetica Neue", 20)
        self.font_xs = pygame.font.SysFont("Helvetica Neue", 15)
        self.flash   = 0          # frames of red flash remaining

    def flash_hit(self):
        self.flash = 18

    def draw(self, surf, player, enemies_left, wave):
        # ── top bar background
        bar = pygame.Surface((W, 52), pygame.SRCALPHA)
        bar.fill((15, 20, 30, 185))
        surf.blit(bar, (0, 0))

        # score
        score_txt = self.font_lg.render(f"SCORE  {player.score:04d}", True, C_WHITE)
        surf.blit(score_txt, (20, 10))

        # HP pips
        for i in range(PLAYER_HP):
            col = C_GREEN if i < player.hp else (60, 60, 60)
            pygame.draw.rect(surf, col, (W // 2 - 40 + i * 30, 14, 22, 22),
                             border_radius=4)
            if i < player.hp:
                pygame.draw.rect(surf, tuple(min(255, c + 80) for c in col),
                                 (W // 2 - 40 + i * 30 + 2, 15, 22 - 4, 8),
                                 border_radius=3)

        # wave / enemies
        wave_txt = self.font_sm.render(f"WAVE {wave}   ENEMIES {enemies_left}", True, C_LTGREY)
        surf.blit(wave_txt, (W - wave_txt.get_width() - 20, 15))

        # red hit flash
        if self.flash > 0:
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            alpha   = int(self.flash / 18 * 90)
            overlay.fill((200, 0, 0, alpha))
            surf.blit(overlay, (0, 0))
            self.flash -= 1

        # ammo cooldown bar
        if player.shoot_cd > 0:
            pct = 1 - player.shoot_cd / PlayerTank.SHOOT_CD
            pygame.draw.rect(surf, (40, 40, 60), (20, H - 18, 120, 8), border_radius=4)
            pygame.draw.rect(surf, C_CYAN,        (20, H - 18, int(120 * pct), 8), border_radius=4)
            lbl = self.font_xs.render("RELOAD", True, C_GREY)
            surf.blit(lbl, (145, H - 20))


# ── game-over / win screen ────────────────────────────────────────────────────

def draw_overlay(surf, title, subtitle, font_lg, font_sm):
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((10, 15, 25, 200))
    surf.blit(dim, (0, 0))
    t1 = font_lg.render(title, True, C_WHITE)
    t2 = font_sm.render(subtitle, True, C_LTGREY)
    surf.blit(t1, (W // 2 - t1.get_width() // 2, H // 2 - 50))
    surf.blit(t2, (W // 2 - t2.get_width() // 2, H // 2 + 10))


# ── main game loop ────────────────────────────────────────────────────────────

def spawn_enemies():
    positions = [
        (160, 100), (640, 100),
        (280, 220), (520, 220),
        (80,  300), (720, 300),
    ]
    random.shuffle(positions)
    return [EnemyTank(x, y) for x, y in positions[:ENEMY_COUNT]]


def main():
    pygame.init()
    screen  = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Tank Battle — CMAA5043 Lab 5")
    clock   = pygame.time.Clock()

    font_lg = pygame.font.SysFont("Helvetica Neue", 52, bold=True)
    font_sm = pygame.font.SysFont("Helvetica Neue", 26)

    landscape  = Landscape()
    particles  = ParticleSystem()
    shake      = ScreenShake()
    hud        = HUD()

    player     = PlayerTank()
    enemies    = spawn_enemies()
    bullets: List[Bullet] = []
    wave       = 1

    state      = "playing"   # "playing" | "dead" | "won"

    while True:
        dt   = clock.tick(FPS)
        keys = pygame.key.get_pressed()

        # ── events ────────────────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if event.key == pygame.K_SPACE and state == "playing":
                    b = player.try_shoot()
                    if b:
                        bullets.append(b)
                        particles.sparks(b.x, b.y, 5)
                if event.key == pygame.K_r and state in ("dead", "won"):
                    # restart
                    player    = PlayerTank()
                    enemies   = spawn_enemies()
                    bullets   = []
                    particles = ParticleSystem()
                    shake     = ScreenShake()
                    hud       = HUD()
                    wave      = 1
                    state     = "playing"

        # ── update ────────────────────────────────────────────────────
        if state == "playing":
            player.update(keys)

            for enemy in enemies:
                enemy.update(player.x, player.y)
                b = enemy.try_shoot()
                if b:
                    bullets.append(b)

            for bullet in bullets:
                bullet.update()

            # bullet ↔ enemy collision
            for bullet in bullets:
                if not bullet.alive or bullet.owner != "player":
                    continue
                for enemy in enemies:
                    if not enemy.alive:
                        continue
                    if enemy.rect.collidepoint(bullet.x, bullet.y):
                        bullet.alive = False
                        enemy.hp    -= 1
                        particles.sparks(bullet.x, bullet.y, 12)
                        if enemy.hp <= 0:
                            enemy.alive = False
                            particles.explosion(enemy.x, enemy.y,
                                                [C_ORANGE, C_RED, C_YELLOW, C_WHITE], 40, 6)
                            particles.smoke(enemy.x, enemy.y, 10)
                            shake.trigger(0.5)
                            player.score += 100

            # bullet ↔ player collision
            for bullet in bullets:
                if not bullet.alive or bullet.owner != "enemy":
                    continue
                if player.rect.collidepoint(bullet.x, bullet.y):
                    bullet.alive = False
                    player.hp   -= 1
                    hud.flash_hit()
                    particles.explosion(player.x, player.y,
                                        [C_RED, C_ORANGE, (200, 200, 200)], 20, 4)
                    shake.trigger(0.8)
                    if player.hp <= 0:
                        player.alive = False
                        particles.explosion(player.x, player.y,
                                            [C_ORANGE, C_RED, C_YELLOW, C_WHITE], 60, 8)
                        shake.trigger(1.0)
                        state = "dead"

            # clean up
            bullets = [b for b in bullets if b.alive]
            enemies = [e for e in enemies if e.alive]

            # next wave
            if not enemies:
                wave   += 1
                player.score += 500
                if wave > 3:
                    state = "won"
                else:
                    enemies = spawn_enemies()
                    particles.explosion(W // 2, H // 2,
                                        [C_GREEN, C_CYAN, C_WHITE], 50, 5)

            particles.update()
            shake.update()

        # ── draw ──────────────────────────────────────────────────────
        landscape.draw(screen)
        particles.draw(screen)

        for enemy in enemies:
            enemy.draw(screen)
        if player.alive:
            player.draw(screen)
        for bullet in bullets:
            bullet.draw(screen)

        hud.draw(screen, player, len(enemies), wave)

        if state == "dead":
            draw_overlay(screen,
                         "GAME OVER",
                         f"Score: {player.score}   Press R to restart",
                         font_lg, font_sm)
        elif state == "won":
            draw_overlay(screen,
                         "VICTORY!",
                         f"Final Score: {player.score}   Press R to play again",
                         font_lg, font_sm)

        # apply screen-shake by blitting to a shifted rect
        ox, oy = shake.offset
        if ox or oy:
            shifted = screen.copy()
            screen.fill(C_DARK)
            screen.blit(shifted, (int(ox), int(oy)))

        pygame.display.flip()


if __name__ == "__main__":
    main()
