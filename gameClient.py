import json
import os
import random
import urllib.error
import urllib.request

import pygame

# ---------- Тохиргоо ----------
WIDTH = 800
HEIGHT = 540
TOP = 72                 # дээд самбарын өндөр
# Өөрийн компьютер дээр туршихад:  "http://localhost:8000/api"
# Vercel дээр deploy хийсний дараа:  "https://таны-төсөл.vercel.app/api"
SERVER = "http://localhost:8000/api"
COMET_FRAMES = 25        # comet_sheet.png доторх зургийн тоо
ASTRO_FRAMES = 64        # astro_sheet.png доторх зургийн тоо
LEVEL_STEP = 5           # хэдэн оноо тутамд level нэмэгдэх вэ
TWO_METEORS_LEVEL = 7    # энэ level-ээс 2 солир ирнэ
ASTRO_X = 90             # нисгэгчийн x байрлал (тогтмол)

# Солирын толгойн байрлал (comet_sheet.png доторх нэг зураг дээр, пикселээр)
HEAD_X = 22
HEAD_Y = 126
HEAD_R = 13

folder = os.path.dirname(os.path.abspath(__file__))


# ---------- Туслах функцууд ----------
def read_file(name):
    try:
        with open(os.path.join(folder, name), "r", encoding="utf-8") as file:
            return file.read().strip()
    except FileNotFoundError:
        return ""


def write_file(name, text):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as file:
        file.write(text)


def ask_server(path, data=None):
    # data өгвөл POST, өгөхгүй бол GET. (статус, хариу) буцаана.
    try:
        if data is None:
            request = urllib.request.Request(SERVER + path)
        else:
            request = urllib.request.Request(
                SERVER + path,
                json.dumps(data).encode("utf-8"),
                {"Content-Type": "application/json"},
            )
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}
    except Exception:
        return None, {}     # сервер асаагүй


def load_sheet(file_name, count):
    # Хажуугаар нь залгасан олон зургийг тус тусад нь тасалж авна.
    path = os.path.join(folder, file_name)
    if not os.path.exists(path):
        raise SystemExit(file_name + " файл олдсонгүй. gameClient.py-тай нэг хавтсанд хийнэ үү.")
    sheet = pygame.image.load(path).convert_alpha()
    width = sheet.get_width() // count
    height = sheet.get_height()
    return [sheet.subsurface((i * width, 0, width, height)) for i in range(count)]


def write(message, font, color, x, y, center=False):
    picture = font.render(message, True, color)
    if center:
        screen.blit(picture, picture.get_rect(center=(x, y)))
    else:
        screen.blit(picture, (x, y))


def draw_button(rect, label):
    color = (95, 235, 205) if rect.collidepoint(pygame.mouse.get_pos()) else (60, 190, 170)
    pygame.draw.rect(screen, color, rect, border_radius=10)
    write(label, font_medium, (10, 20, 40), rect.centerx, rect.centery, True)


def draw_input(rect, text, active):
    # Бичих талбар. Идэвхтэй талбар нь тод хүрээтэй, цонхигор курсортой.
    pygame.draw.rect(screen, (22, 30, 62), rect, border_radius=10)
    border = (95, 235, 205) if active else (70, 85, 130)
    pygame.draw.rect(screen, border, rect, 2, border_radius=10)
    cursor = "_" if active and pygame.time.get_ticks() % 1000 < 500 else ""
    write(text + cursor, font_medium, "white", rect.centerx, rect.centery, True)


def new_meteor(extra_x):
    x = WIDTH + random.randint(0, 150) + extra_x
    y = random.randint(TOP + 60, HEIGHT - 60)
    return [x, y]


# ---------- Pygame эхлүүлэх ----------
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Space Dodge")
clock = pygame.time.Clock()
font_small = pygame.font.Font(None, 26)
font_medium = pygame.font.Font(None, 36)
font_big = pygame.font.Font(None, 84)

comet_frames = load_sheet("comet_sheet.png", COMET_FRAMES)
astro_frames = load_sheet("astro_sheet.png", ASTRO_FRAMES)
comet_width = comet_frames[0].get_width()
astro_width = astro_frames[0].get_width()
astro_height = astro_frames[0].get_height()

stars = []
for i in range(100):
    stars.append([random.randint(0, WIDTH), random.randint(TOP, HEIGHT), random.choice([1, 2, 3])])

# ---------- Тоглоомын хувьсагчид ----------
name = read_file("last_name.txt")[:12]
password = ""           # нууц үгийг файлд хадгалахгүй, зөвхөн санах ойд байна
field = "name"          # аль талбарт бичиж байгаа: "name" эсвэл "password"
state = "menu"          # menu, play, dying, over
message = ""            # цэс дээр харуулах анхааруулга
result_text = ""        # game over дээрх "Best / Rank" мэдээлэл
online = False
saved_best = 0
best_this_run = 0
scores = []
show_board = False
board_message = ""

score = 0
level = 1
astro_y = 300
meteors = []
banner_timer = 0
dying_timer = 0
tick = 0

name_box = pygame.Rect(WIDTH // 2 - 140, 195, 280, 46)
password_box = pygame.Rect(WIDTH // 2 - 140, 282, 280, 46)
start_button = pygame.Rect(WIDTH // 2 - 175, 385, 165, 50)
board_button = pygame.Rect(WIDTH // 2 + 10, 385, 165, 50)


# ---------- Тоглоомын үйлдлүүд ----------
def start_game():
    global state, score, level, astro_y, meteors, banner_timer
    state = "play"
    score = 0
    level = 1
    astro_y = (HEIGHT + TOP) // 2
    banner_timer = 0
    meteors = [new_meteor(0)]


def login():
    # Nickname + нууц үгээр нэвтэрнэ. Nickname шинэ бол шинэ хэрэглэгч үүснэ.
    global name, online, saved_best, best_this_run, message
    name = name.strip()
    if name == "":
        message = "Type a nickname first"
        return
    if len(password) < 4:
        message = "Password must be at least 4 characters"
        return
    status, data = ask_server("/login", {"name": name, "password": password})
    if status == 401:
        message = "Wrong password for this nickname"
        return
    if status == 400:
        message = "Invalid nickname or password"
        return
    online = status == 200
    if online:
        saved_best = data["best"]
    else:
        saved_best = 0
        message = "Server off: scores will not be saved"
    best_this_run = 0
    write_file("last_name.txt", name)
    start_game()


def open_board():
    global scores, show_board, board_message
    status, data = ask_server("/scores")
    if status == 200:
        scores = data["scores"]
        board_message = ""
    else:
        board_message = "Server is off"
    show_board = True


def game_over():
    global state, result_text, scores, saved_best, best_this_run
    best_this_run = max(best_this_run, score)
    result_text = ""
    if online and score > 0:
        status, data = ask_server("/scores", {"name": name, "password": password, "score": score})
        if status == 200:
            scores = data["scores"]
            saved_best = data["best"]
            result_text = "Best " + str(data["best"]) + "   |   Rank #" + str(data["rank"])
        else:
            result_text = "Could not save score"
    elif not online:
        result_text = "Server off: score not saved"
    state = "over"


def type_into_field(event):
    # Цэс дээр товч дарахад nickname эсвэл нууц үгийг засна.
    global name, password, message, field
    if event.key == pygame.K_TAB:
        field = "password" if field == "name" else "name"
    elif event.key == pygame.K_RETURN:
        if field == "name" and password == "":
            field = "password"      # nickname-ийн дараа нууц үг рүү шилжинэ
        else:
            login()
    elif event.key == pygame.K_BACKSPACE:
        if field == "name":
            name = name[:-1]
        else:
            password = password[:-1]
    elif event.unicode != "" and event.unicode.isascii() and event.unicode.isprintable():
        letter = event.unicode
        if field == "name" and len(name) < 12 and (letter.isalnum() or letter in " _-."):
            name = name + letter
            message = ""
        elif field == "password" and len(password) < 30 and letter != " ":
            password = password + letter
            message = ""


# ---------- Үндсэн давталт ----------
running = True
while running:
    # --- Товч, хулгана ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif show_board:
            # Top 10 самбар нээлттэй үед дурын товч дарвал хаагдана
            if event.type == pygame.MOUSEBUTTONDOWN or event.type == pygame.KEYDOWN:
                show_board = False

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            elif state == "menu":
                type_into_field(event)
            elif state == "over":
                if event.key == pygame.K_r:
                    start_game()
                elif event.key == pygame.K_n:
                    state = "menu"
                    password = ""
                    field = "name"
                    message = ""
                elif event.key == pygame.K_t:
                    open_board()

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if state == "menu":
                if name_box.collidepoint(event.pos):
                    field = "name"
                elif password_box.collidepoint(event.pos):
                    field = "password"
                elif start_button.collidepoint(event.pos):
                    login()
                elif board_button.collidepoint(event.pos):
                    open_board()
            elif state == "over":
                if start_button.collidepoint(event.pos):
                    start_game()
                elif board_button.collidepoint(event.pos):
                    open_board()

    tick += 1
    speed = min(7 + 0.8 * (level - 1), 15)      # level нэмэгдэх тусам хурдан

    # --- Тоглоомын логик ---
    if state == "play":
        keys = pygame.key.get_pressed()
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            astro_y -= 9
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            astro_y += 9
        astro_y = max(TOP + astro_height // 2, min(HEIGHT - astro_height // 2, astro_y))

        # Нисгэгчийн мөргөлдөх хэсэг (зургаасаа арай жижиг)
        astro_box = pygame.Rect(0, 0, int(astro_width * 0.45), int(astro_height * 0.65))
        astro_box.center = (ASTRO_X, astro_y)

        for i in range(len(meteors)):
            meteors[i][0] -= speed
            # Солирын толгойн хүрээ
            head_box = pygame.Rect(meteors[i][0] + HEAD_X - HEAD_R, meteors[i][1] - HEAD_R, HEAD_R * 2, HEAD_R * 2)
            if head_box.colliderect(astro_box):
                state = "dying"
                dying_timer = 0
            if meteors[i][0] + comet_width < 0:      # зүүн талаар гарч одвол оноо нэмнэ
                score += 1
                meteors[i] = new_meteor(0)

        new_level = score // LEVEL_STEP + 1
        if new_level != level:
            level = new_level
            banner_timer = 90
        if level >= TWO_METEORS_LEVEL and len(meteors) < 2:
            meteors.append(new_meteor(300))

    elif state == "dying":
        dying_timer += 1
        for meteor in meteors:
            meteor[0] -= 2                           # удаанаар үргэлжилнэ
        if dying_timer >= 60:
            game_over()

    # --- Зурах ---
    screen.fill((8, 10, 30))
    for star in stars:
        star[0] -= star[2] * 0.5 + speed * 0.2
        if star[0] < 0:
            star[0] = WIDTH
            star[1] = random.randint(TOP, HEIGHT)
        brightness = 120 + star[2] * 45
        pygame.draw.circle(screen, (brightness, brightness, 255), (int(star[0]), int(star[1])), star[2] // 2 + 1)

    astro_picture = astro_frames[(tick // 4) % ASTRO_FRAMES]

    if state == "play" or state == "dying":
        for i in range(len(meteors)):
            picture = comet_frames[(tick // 3 + i * 7) % COMET_FRAMES]
            screen.blit(picture, (meteors[i][0], meteors[i][1] - HEAD_Y))

    if state == "play":
        screen.blit(astro_picture, astro_picture.get_rect(center=(ASTRO_X, astro_y)))

    elif state == "dying":
        # Мөргөлдөхөд: эргэлдэж, жижгэрч, бүдгэрнэ + дөл цагираг
        small = max(0.1, 1 - dying_timer / 60)
        spinning = pygame.transform.rotozoom(astro_picture, dying_timer * 12, small)
        spinning.set_alpha(255 - dying_timer * 4)
        screen.blit(spinning, spinning.get_rect(center=(ASTRO_X, astro_y)))
        pygame.draw.circle(screen, (255, 170, 70), (ASTRO_X, astro_y), dying_timer * 4 + 1, 3)

    if state == "play" or state == "dying":
        pygame.draw.rect(screen, (18, 24, 56), (0, 0, WIDTH, TOP))
        best = max(saved_best, best_this_run, score)
        write(name + "    Score " + str(score) + "    Best " + str(best) + "    Level " + str(level), font_medium, "white", 20, 24)
        if banner_timer > 0:
            banner_timer -= 1
            write("LEVEL " + str(level), font_big, (255, 215, 120), WIDTH // 2, 200, True)
            if level == TWO_METEORS_LEVEL:
                write("2 METEORS!", font_medium, (255, 140, 100), WIDTH // 2, 260, True)

    elif state == "menu":
        screen.blit(astro_picture, (130, 250))
        write("SPACE DODGE", font_big, "white", WIDTH // 2, 110, True)
        write("Nickname", font_small, (170, 185, 220), WIDTH // 2, 178, True)
        draw_input(name_box, name, field == "name")
        write("Password", font_small, (170, 185, 220), WIDTH // 2, 265, True)
        draw_input(password_box, "*" * len(password), field == "password")
        write(message, font_small, (255, 170, 93), WIDTH // 2, 355, True)
        draw_button(start_button, "START")
        draw_button(board_button, "TOP 10")
        write("New nickname = new account.  Tab: switch field", font_small, (150, 165, 200), WIDTH // 2, 465, True)
        write("Up/Down or W/S to move", font_small, (150, 165, 200), WIDTH // 2, 495, True)

    elif state == "over":
        write("GAME OVER", font_big, "white", WIDTH // 2, 180, True)
        write("Score " + str(score), font_medium, (255, 215, 120), WIDTH // 2, 250, True)
        write(result_text, font_small, (255, 170, 93), WIDTH // 2, 300, True)
        draw_button(start_button, "PLAY AGAIN")
        draw_button(board_button, "TOP 10")
        write("R: play again   N: change nickname   T: top 10   Esc: quit", font_small, (150, 165, 200), WIDTH // 2, 470, True)

    # Top 10 самбар (товч дарахад л гарна)
    if show_board:
        dark = pygame.Surface((WIDTH, HEIGHT))
        dark.set_alpha(170)
        screen.blit(dark, (0, 0))
        panel = pygame.Rect(WIDTH // 2 - 190, 70, 380, 430)
        pygame.draw.rect(screen, (22, 30, 62), panel, border_radius=14)
        pygame.draw.rect(screen, (95, 235, 205), panel, 2, border_radius=14)
        write("TOP 10", font_medium, "white", WIDTH // 2, 105, True)
        if board_message != "":
            write(board_message, font_small, (255, 170, 93), WIDTH // 2, 260, True)
        elif len(scores) == 0:
            write("No scores yet", font_small, "white", WIDTH // 2, 260, True)
        for i in range(len(scores)):
            color = (255, 170, 93) if scores[i]["name"].lower() == name.lower() else "white"
            y = 145 + i * 31
            write(str(i + 1) + ".", font_small, color, panel.left + 30, y)
            write(scores[i]["name"], font_small, color, panel.left + 75, y)
            write(str(scores[i]["score"]), font_small, color, panel.right - 70, y)
        write("click or press any key to close", font_small, (150, 165, 200), WIDTH // 2, 480, True)

    pygame.display.flip()
    clock.tick(60)

pygame.quit()