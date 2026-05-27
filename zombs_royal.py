import math
import random
import pygame

pygame.init()

WIDTH, HEIGHT = 900, 700
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Zombs Royal")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("consolas", 20)
BIG_FONT = pygame.font.SysFont("consolas", 40, bold=True)
SMALL_FONT = pygame.font.SysFont("consolas", 16)

PLAYER_COLOR = (40, 200, 40)
ENEMY_COLOR = (200, 40, 40)
BULLET_COLOR = (255, 255, 100)
SAFE_ZONE_COLOR = (60, 150, 255)
BG_COLOR = (20, 20, 30)
AMMO_BOX_COLOR = (120, 120, 255)
WOOD_PILE_COLOR = (170, 120, 60)
WALL_COLOR = (90, 90, 90)

PLAYER_SPEED = 4.5
SAFE_ZONE_SHRINK_INTERVAL = 5000
SAFE_ZONE_SHRINK_AMOUNT = 60
DAMAGE_OUTSIDE = 18
BUILD_WOOD_COST = 12
MAX_LEVEL = 5

GUNS = {
    "Pistol": {
        "clip_size": 12,
        "reserve": 36,
        "damage": 30,
        "speed": 15,
        "fire_rate": 220,
        "radius": 5,
        "pellets": 1,
        "spread": 0,
        "color": (225, 225, 120),
    },
    "Rifle": {
        "clip_size": 8,
        "reserve": 24,
        "damage": 70,
        "speed": 18,
        "fire_rate": 360,
        "radius": 6,
        "pellets": 1,
        "spread": 0,
        "color": (160, 220, 255),
    },
    "Shotgun": {
        "clip_size": 5,
        "reserve": 15,
        "damage": 24,
        "speed": 14,
        "fire_rate": 700,
        "radius": 5,
        "pellets": 6,
        "spread": 0.35,
        "color": (255, 160, 60),
    },
}
WEAPON_KEYS = ["Pistol", "Rifle", "Shotgun"]


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def rect_circle_collide(rect, x, y, radius):
    nearest_x = clamp(x, rect.left, rect.right)
    nearest_y = clamp(y, rect.top, rect.bottom)
    return distance((nearest_x, nearest_y), (x, y)) < radius


class Bullet:
    def __init__(self, x, y, target_x, target_y, damage, speed, color, radius):
        self.x = x
        self.y = y
        angle = math.atan2(target_y - y, target_x - x)
        self.dx = math.cos(angle) * speed
        self.dy = math.sin(angle) * speed
        self.damage = damage
        self.color = color
        self.radius = radius

    def update(self):
        self.x += self.dx
        self.y += self.dy

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), self.radius)

    def offscreen(self):
        return self.x < 0 or self.x > WIDTH or self.y < 0 or self.y > HEIGHT


class Pawn:
    def __init__(self, x, y, color, radius=16):
        self.x = x
        self.y = y
        self.color = color
        self.radius = radius
        self.health = 100

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), self.radius)
        health_width = self.radius * 2
        health_height = 6
        health_x = self.x - self.radius
        health_y = self.y - self.radius - 14
        pygame.draw.rect(surface, (40, 40, 40), (health_x, health_y, health_width, health_height))
        pygame.draw.rect(surface, (50, 230, 50), (health_x, health_y, health_width * (self.health / 100), health_height))


class Enemy(Pawn):
    def __init__(self, x, y, radius=16, health=100, speed=2.2):
        super().__init__(x, y, ENEMY_COLOR, radius)
        self.health = health
        self.speed = speed

    def update(self, player, walls):
        if self.health <= 0:
            return
        angle = math.atan2(player.y - self.y, player.x - self.x)
        nx = self.x + math.cos(angle) * self.speed
        ny = self.y + math.sin(angle) * self.speed
        future_rect = pygame.Rect(nx - self.radius, ny - self.radius, self.radius * 2, self.radius * 2)
        for wall in walls:
            if wall.rect.colliderect(future_rect):
                nx = self.x + random.uniform(-1, 1) * self.speed
                ny = self.y + random.uniform(-1, 1) * self.speed
                break
        self.x = clamp(nx, self.radius, WIDTH - self.radius)
        self.y = clamp(ny, self.radius, HEIGHT - self.radius)


class Player(Pawn):
    def __init__(self, x, y, color, radius=18):
        super().__init__(x, y, color, radius)
        self.wood = 0
        self.keys = {
            "Pistol": {"clip": GUNS["Pistol"]["clip_size"], "reserve": GUNS["Pistol"]["reserve"]},
            "Rifle": {"clip": GUNS["Rifle"]["clip_size"], "reserve": GUNS["Rifle"]["reserve"]},
            "Shotgun": {"clip": GUNS["Shotgun"]["clip_size"], "reserve": GUNS["Shotgun"]["reserve"]},
        }
        self.current_weapon = "Pistol"
        self.last_shot = 0

    def move(self, keys):
        dx = 0
        dy = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx = -PLAYER_SPEED
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx = PLAYER_SPEED
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy = -PLAYER_SPEED
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy = PLAYER_SPEED
        self.x = clamp(self.x + dx, self.radius, WIDTH - self.radius)
        self.y = clamp(self.y + dy, self.radius, HEIGHT - self.radius)

    def can_shoot(self, now):
        gun = GUNS[self.current_weapon]
        return now - self.last_shot >= gun["fire_rate"] and self.keys[self.current_weapon]["clip"] > 0

    def shoot(self, target_x, target_y, now):
        gun = GUNS[self.current_weapon]
        if self.can_shoot(now):
            self.last_shot = now
            self.keys[self.current_weapon]["clip"] -= 1
            bullets = []
            for _ in range(gun["pellets"]):
                angle = math.atan2(target_y - self.y, target_x - self.x)
                if gun["pellets"] > 1:
                    angle += random.uniform(-gun["spread"], gun["spread"])
                dx = math.cos(angle) * gun["speed"]
                dy = math.sin(angle) * gun["speed"]
                bullets.append(Bullet(self.x, self.y, self.x + dx, self.y + dy, gun["damage"], gun["speed"], gun["color"], gun["radius"]))
            return bullets
        return []

    def reload(self):
        stats = self.keys[self.current_weapon]
        gun = GUNS[self.current_weapon]
        if stats["reserve"] <= 0 or stats["clip"] >= gun["clip_size"]:
            return
        needed = gun["clip_size"] - stats["clip"]
        refill = min(needed, stats["reserve"])
        stats["reserve"] -= refill
        stats["clip"] += refill

    def switch_weapon(self, index):
        self.current_weapon = WEAPON_KEYS[index]

    def collect_ammo(self, ammo_box):
        stats = self.keys[ammo_box.weapon]
        stats["reserve"] += ammo_box.amount

    def collect_wood(self, wood_pile):
        self.wood += wood_pile.amount


class AmmoBox:
    def __init__(self, x, y, weapon, amount):
        self.x = x
        self.y = y
        self.weapon = weapon
        self.amount = amount
        self.radius = 12

    def draw(self, surface):
        box = pygame.Rect(self.x - 16, self.y - 16, 32, 32)
        pygame.draw.rect(surface, AMMO_BOX_COLOR, box)
        pygame.draw.rect(surface, (255, 255, 255), box, 3)
        pygame.draw.line(surface, (20, 20, 20), (self.x - 10, self.y), (self.x + 10, self.y), 3)
        pygame.draw.line(surface, (20, 20, 20), (self.x, self.y - 10), (self.x, self.y + 10), 3)
        label = SMALL_FONT.render(self.weapon[0], True, (255, 255, 255))
        surface.blit(label, (self.x - 8, self.y - 8))


class WoodPile:
    def __init__(self, x, y, amount):
        self.x = x
        self.y = y
        self.amount = amount
        self.radius = 14

    def draw(self, surface):
        pygame.draw.circle(surface, WOOD_PILE_COLOR, (int(self.x), int(self.y)), self.radius)
        for i in range(3):
            offset_x = -6 + i * 6
            pygame.draw.line(surface, (115, 70, 30), (self.x + offset_x, self.y - 8), (self.x + offset_x, self.y + 8), 4)
        label = SMALL_FONT.render("W", True, (255, 255, 255))
        surface.blit(label, (self.x - 6, self.y - 10))


class Wall:
    def __init__(self, x, y, width=70, height=18):
        self.rect = pygame.Rect(x - width // 2, y - height // 2, width, height)

    def draw(self, surface):
        pygame.draw.rect(surface, WALL_COLOR, self.rect)
        pygame.draw.rect(surface, (180, 180, 180), self.rect, 2)


def spawn_enemy(level, safe_center, safe_radius):
    angle = random.random() * math.tau
    distance_from_center = random.uniform(safe_radius + 40, safe_radius + 140)
    x = clamp(safe_center[0] + math.cos(angle) * distance_from_center, 20, WIDTH - 20)
    y = clamp(safe_center[1] + math.sin(angle) * distance_from_center, 20, HEIGHT - 20)
    health = 80 + level * 18
    speed = 1.7 + level * 0.14
    return Enemy(x, y, radius=16, health=health, speed=speed)


def spawn_pickups(level, safe_center, safe_radius):
    ammo_boxes = []
    wood_piles = []
    for i in range(3 + level):
        angle = random.random() * math.tau
        radius = random.uniform(40, safe_radius - 40)
        x = clamp(safe_center[0] + math.cos(angle) * radius, 30, WIDTH - 30)
        y = clamp(safe_center[1] + math.sin(angle) * radius, 30, HEIGHT - 30)
        weapon = random.choice(WEAPON_KEYS)
        ammo_boxes.append(AmmoBox(x, y, weapon, 8 + level * 4))
    for i in range(2 + level):
        x = random.randint(50, WIDTH - 50)
        y = random.randint(80, HEIGHT - 50)
        wood_piles.append(WoodPile(x, y, 8 + level * 3))
    return ammo_boxes, wood_piles


def create_level(level):
    safe_center = (random.randint(200, WIDTH - 200), random.randint(200, HEIGHT - 200))
    enemies = [spawn_enemy(level, safe_center, 260) for _ in range(5 + level * 2)]
    ammo_boxes, wood_piles = spawn_pickups(level, safe_center, 260)
    return safe_center, 280, enemies, ammo_boxes, wood_piles


def draw_text_lines(surface, lines, x, y, color=(220, 220, 220)):
    for i, line in enumerate(lines):
        surface.blit(FONT.render(line, True, color), (x, y + i * 24))


def main():
    player = Player(WIDTH / 2, HEIGHT / 2, PLAYER_COLOR)
    bullets = []
    walls = []
    level = 1
    safe_center, safe_radius, enemies, ammo_boxes, wood_piles = create_level(level)
    last_shrink = pygame.time.get_ticks()
    running = True
    game_over = False
    level_cleared = False
    victory = False

    while running:
        dt = clock.tick(60)
        now = pygame.time.get_ticks()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not game_over and not level_cleared:
                mx, my = pygame.mouse.get_pos()
                bullets.extend(player.shoot(mx, my, now))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    if game_over:
                        return main()
                    player.reload()
                elif event.key == pygame.K_1:
                    player.switch_weapon(0)
                elif event.key == pygame.K_2:
                    player.switch_weapon(1)
                elif event.key == pygame.K_3:
                    player.switch_weapon(2)
                elif event.key == pygame.K_b and player.wood >= BUILD_WOOD_COST and not game_over:
                    mx, my = pygame.mouse.get_pos()
                    walls.append(Wall(mx, my))
                    player.wood -= BUILD_WOOD_COST
                elif event.key == pygame.K_e and not game_over:
                    for box in ammo_boxes[:]:
                        if distance((player.x, player.y), (box.x, box.y)) < player.radius + box.radius + 8:
                            player.collect_ammo(box)
                            ammo_boxes.remove(box)
                    for pile in wood_piles[:]:
                        if distance((player.x, player.y), (pile.x, pile.y)) < player.radius + pile.radius + 8:
                            player.collect_wood(pile)
                            wood_piles.remove(pile)
                elif event.key == pygame.K_RETURN and level_cleared and not game_over:
                    if level < MAX_LEVEL:
                        level += 1
                        safe_center, safe_radius, enemies, ammo_boxes, wood_piles = create_level(level)
                        walls.clear()
                        level_cleared = False
                    else:
                        victory = True
                        game_over = True

        keys = pygame.key.get_pressed()
        if not game_over and not level_cleared:
            player.move(keys)

            for box in ammo_boxes[:]:
                if distance((player.x, player.y), (box.x, box.y)) < player.radius + box.radius + 16:
                    player.collect_ammo(box)
                    ammo_boxes.remove(box)
            for pile in wood_piles[:]:
                if distance((player.x, player.y), (pile.x, pile.y)) < player.radius + pile.radius + 16:
                    player.collect_wood(pile)
                    wood_piles.remove(pile)

            if now - last_shrink > SAFE_ZONE_SHRINK_INTERVAL:
                last_shrink = now
                safe_radius = max(100, safe_radius - SAFE_ZONE_SHRINK_AMOUNT)

            inside_safe = distance((player.x, player.y), safe_center) <= safe_radius
            if not inside_safe:
                player.health -= DAMAGE_OUTSIDE * (dt / 1000)

            for bullet in bullets[:]:
                bullet.update()
                if bullet.offscreen():
                    bullets.remove(bullet)
                    continue
                hit_wall = False
                for wall in walls:
                    if rect_circle_collide(wall.rect, bullet.x, bullet.y, bullet.radius):
                        hit_wall = True
                        break
                if hit_wall:
                    bullets.remove(bullet)
                    continue
                for enemy in enemies:
                    if enemy.health > 0 and distance((bullet.x, bullet.y), (enemy.x, enemy.y)) < enemy.radius + bullet.radius:
                        enemy.health -= bullet.damage
                        if bullet in bullets:
                            bullets.remove(bullet)
                        break

            enemies = [enemy for enemy in enemies if enemy.health > 0]

            for enemy in enemies:
                enemy.update(player, walls)
                if distance((player.x, player.y), (enemy.x, enemy.y)) < player.radius + enemy.radius:
                    player.health -= 28 * (dt / 1000)

            if player.health <= 0:
                game_over = True

            if not enemies:
                level_cleared = True

        screen.fill(BG_COLOR)
        pygame.draw.circle(screen, SAFE_ZONE_COLOR, safe_center, int(safe_radius), 4)

        for wall in walls:
            wall.draw(screen)

        for box in ammo_boxes:
            box.draw(screen)

        for pile in wood_piles:
            pile.draw(screen)

        for enemy in enemies:
            enemy.draw(screen)

        for bullet in bullets:
            bullet.draw(screen)

        player.draw(screen)

        title = BIG_FONT.render("Zombs Royal", True, (255, 255, 255))
        screen.blit(title, (18, 18))

        weapon = GUNS[player.current_weapon]
        stats = [
            f"Level: {level}/{MAX_LEVEL}",
            f"Health: {int(player.health)}",
            f"Weapon: {player.current_weapon}",
            f"Ammo: {player.keys[player.current_weapon]['clip']}/{player.keys[player.current_weapon]['reserve']}",
            f"Wood: {player.wood}",
            f"Enemies: {len(enemies)}",
            f"Safe zone: {int(safe_radius)}",
        ]
        draw_text_lines(screen, stats, 18, 80)

        command_lines = [
            "WASD / arrows = move",
            "Left click = shoot",
            "R = reload",
            "1/2/3 = switch gun",
            "E = collect ammo/wood",
            "B = build wall (cost 12 wood)",
        ]
        draw_text_lines(screen, command_lines, WIDTH - 320, 18)

        if game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))
            result = "Victory!" if victory else "Eliminated"
            result_text = BIG_FONT.render(result, True, (255, 255, 255))
            prompt = "Press R to restart"
            prompt_text = FONT.render(prompt, True, (220, 220, 220))
            screen.blit(result_text, (WIDTH / 2 - result_text.get_width() / 2, HEIGHT / 2 - 40))
            screen.blit(prompt_text, (WIDTH / 2 - prompt_text.get_width() / 2, HEIGHT / 2 + 20))
        elif level_cleared:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 140))
            screen.blit(overlay, (0, 0))
            text = f"Level {level} cleared!"
            action = "Press Enter to continue"
            screen.blit(BIG_FONT.render(text, True, (255, 255, 255)), (WIDTH / 2 - 220, HEIGHT / 2 - 40))
            screen.blit(FONT.render(action, True, (220, 220, 220)), (WIDTH / 2 - 130, HEIGHT / 2 + 20))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
