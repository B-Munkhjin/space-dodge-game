import asyncio
import json
import os
import random
import urllib.error
import urllib.request

import pygame

# ---------- Тохиргоо ----------
WIDTH = 800
HEIGHT = 540
TOP = 72            
SERVER = "https://soliriin-boroo.vercel.app"
COMET_FRAMES = 25        # comet_sheet.png доторх зургийн тоо
ASTRO_FRAMES = 64        # astro_sheet.png доторх зургийн тоо
LEVEL_STEP = 5           # хэдэн оноо тутамд level нэмэгдэх вэ
TWO_METEORS_LEVEL = 7    # энэ түвшингээс 2 солир ирнэ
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
        try:
            return error.code, json.load(error)
        except Exception:
            return error.code, {}
    except Exception:
        return None, {}     # сервер асаагүй


def load_sheet(file_name, count):
    # Хажуугаар нь залгасан олон зургийг тус тусад нь тасалж авна.
    path = os.path.join(folder, file_name)
    if not os.path.exists(path):
        raise SystemExit(file_name + " файл game хавтсанд олдсонгүй.")
    sheet = pygame.image.load(path).convert_alpha()
    width = sheet.get_width() // count
    height = sheet.get_height()
    return [sheet.subsurface((i * width, 0, width, height)) for i in range(count)]


def load_icon(file_name):
    path = os.path.join(folder, file_name)
    if not os.path.exists(path):
        raise SystemExit(file_name + " файл game хавтсанд олдсонгүй.")
    return pygame.transform.smoothscale(pygame.image.load(path).convert_alpha(), (28, 28))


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


def eye_rect(box):
    # Талбарын баруун талд байх нүдний icon-ны байрлал
    return pygame.Rect(box.right - 44, box.centery - 16, 32, 32)


class TextInput:
    # Бичих талбар: курсор, зүүн/баруун сум, Home/End, Delete, хулганаар курсор тавих,
    # урт текст бичвэл курсорыг дагаж гүйлгэнэ.
    def __init__(self, rect, max_len, allowed, has_eye=False):
        self.rect = rect
        self.max_len = max_len
        self.allowed = allowed      # нэг үсэг зөвшөөрөгдөх эсэхийг шалгах функц
        self.has_eye = has_eye      # баруун талд нүдний icon байх уу
        self.text = ""
        self.cursor = 0             # курсор хэд дэх үсгийн өмнө байгаа
        self.scroll = 0             # урт текстийг хэдэн пиксел зүүн тийш гүйлгэсэн
        self.blink = 0              # курсор анивчилтын эхлэх цаг

    def inner(self):
        # Текст зурагдах хэсэг (хүрээ болон нүдний icon-оос дотогш)
        right = self.rect.right - (52 if self.has_eye else 14)
        return pygame.Rect(self.rect.left + 14, self.rect.top + 4, right - self.rect.left - 14, self.rect.height - 8)

    def shown(self):
        # Нууц үг нуугдсан үед од (*) харуулна
        if self.has_eye and not show_password:
            return "*" * len(self.text)
        return self.text

    def set_text(self, text):
        self.text = text
        self.cursor = len(text)
        self.scroll = 0

    def touch(self):
        self.blink = pygame.time.get_ticks()    # бичиж байх үед курсор анивчихгүй, тогтуун харагдана

    def handle_key(self, event):
        # Текст өөрчлөгдсөн бол True буцаана
        self.touch()
        if event.key == pygame.K_LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif event.key == pygame.K_RIGHT:
            self.cursor = min(len(self.text), self.cursor + 1)
        elif event.key == pygame.K_HOME:
            self.cursor = 0
        elif event.key == pygame.K_END:
            self.cursor = len(self.text)
        elif event.key == pygame.K_BACKSPACE:
            if self.cursor > 0:
                self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                self.cursor -= 1
                return True
        elif event.key == pygame.K_DELETE:
            if self.cursor < len(self.text):
                self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
                return True
        elif event.unicode != "" and event.unicode.isprintable() and self.allowed(event.unicode):
            if len(self.text) < self.max_len:
                self.text = self.text[:self.cursor] + event.unicode + self.text[self.cursor:]
                self.cursor += 1
                return True
        return False

    def click(self, mouse_x):
        # Хулганаар дарсан цэгт хамгийн ойр үсгийн завсар курсор тавина
        self.touch()
        target = mouse_x - self.inner().left + self.scroll
        text = self.shown()
        best = 0
        for i in range(len(text) + 1):
            if abs(font_medium.size(text[:i])[0] - target) < abs(font_medium.size(text[:best])[0] - target):
                best = i
        self.cursor = best

    def draw(self, active):
        pygame.draw.rect(screen, (22, 30, 62), self.rect, border_radius=10)
        border = (95, 235, 205) if active else (70, 85, 130)
        pygame.draw.rect(screen, border, self.rect, 2, border_radius=10)

        text = self.shown()
        box = self.inner()
        total = font_medium.size(text)[0]
        cursor_x = font_medium.size(text[:self.cursor])[0]
        # Курсор үргэлж харагдахаар гүйлгэнэ
        if cursor_x - self.scroll > box.width - 2:
            self.scroll = cursor_x - box.width + 2
        if cursor_x - self.scroll < 0:
            self.scroll = cursor_x
        self.scroll = max(0, min(self.scroll, max(0, total - box.width + 2)))

        picture = font_medium.render(text, True, "white")
        y = box.centery - picture.get_height() // 2
        screen.set_clip(box)
        screen.blit(picture, (box.left - self.scroll, y))
        if active and (pygame.time.get_ticks() - self.blink) % 1000 < 500:
            x = box.left + cursor_x - self.scroll
            pygame.draw.line(screen, "white", (x, y + 3), (x, y + picture.get_height() - 3), 2)
        screen.set_clip(None)

        if self.has_eye:
            # Нууц үг нуугдсан үед "eye" (харуулах), харагдаж байвал "eye_off" (нуух)
            icon = eye_off_picture if show_password else eye_picture
            screen.blit(icon, icon.get_rect(center=eye_rect(self.rect).center))


def draw_label(message, box):
    # Талбарын дээд талд бага зэрэг зайтай нэр бичнэ
    write(message, font_small, (170, 185, 220), box.left + 2, box.top - 28)


def new_meteor(extra_x):
    x = WIDTH + random.randint(0, 150) + extra_x
    y = random.randint(TOP + 60, HEIGHT - 60)
    return [x, y]


# ---------- Pygame эхлүүлэх ----------
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Солирын бороо")
clock = pygame.time.Clock()
# Монгол үсэг (Ө, Ү) зөв гарахын тулд системийн фонт ашиглана (олдохгүй бол анхдагч фонт).
FONT_NAMES = "segoeui,arial,helvetica,liberationsans,dejavusans"
font_small = pygame.font.SysFont(FONT_NAMES, 19, bold=True)
font_medium = pygame.font.SysFont(FONT_NAMES, 25, bold=True)
font_big = pygame.font.SysFont(FONT_NAMES, 60, bold=True)

comet_frames = load_sheet("comet_sheet.png", COMET_FRAMES)
astro_frames = load_sheet("astro_sheet.png", ASTRO_FRAMES)
eye_picture = load_icon("eye.png")
eye_off_picture = load_icon("eye_off.png")
comet_width = comet_frames[0].get_width()
astro_width = astro_frames[0].get_width()
astro_height = astro_frames[0].get_height()

stars = []
for i in range(100):
    stars.append([random.randint(0, WIDTH), random.randint(TOP, HEIGHT), random.choice([1, 2, 3])])

# ---------- Тоглоомын хувьсагчид ----------
field = "name"          # аль талбарт бичиж байгаа: "name", "password", "confirm"
mode = "login"          # "login" (нэвтрэх) эсвэл "signup" (бүртгүүлэх)
show_password = False   # нүдний icon-оор нууц үгийг харуулах/нуух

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

# Талбарууд (Нууц үгийг файлд хадгалахгүй, зөвхөн санах ойд байна)
inputs = {
    "name": TextInput(pygame.Rect(WIDTH // 2 - 160, 175, 320, 40), 12, lambda c: c.isalnum() or c in " _-."),
    "password": TextInput(pygame.Rect(WIDTH // 2 - 160, 255, 320, 40), 30, lambda c: c.isascii() and c != " ", True),
    "confirm": TextInput(pygame.Rect(WIDTH // 2 - 160, 335, 320, 40), 30, lambda c: c.isascii() and c != " ", True),
}
inputs["name"].set_text(read_file("last_name.txt")[:12])

start_button = pygame.Rect(WIDTH // 2 - 230, 428, 220, 46)
board_button = pygame.Rect(WIDTH // 2 + 10, 428, 220, 46)
over_start_button = pygame.Rect(WIDTH // 2 - 230, 380, 220, 46)
over_board_button = pygame.Rect(WIDTH // 2 + 10, 380, 220, 46)
switch_link = pygame.Rect(WIDTH // 2 - 170, 478, 340, 24)
current_cursor = None   # хулганы сумны одоогийн хэлбэр

pygame.key.set_repeat(400, 35)    # сум, backspace-ийг дарсаар байхад давтана


# ---------- Тоглоомын үйлдлүүд ----------
def start_game():
    global state, score, level, astro_y, meteors, banner_timer
    state = "play"
    score = 0
    level = 1
    astro_y = (HEIGHT + TOP) // 2
    banner_timer = 0
    meteors = [new_meteor(0)]


def password_problem(password):
    # Дүрэм зөрчсөн бол юу дутууг бичиж буцаана, зөв бол "" буцаана.
    if len(password) < 5:
        return "Нууц үг хамгийн багадаа 5 тэмдэгттэй байх ёстой"
    if not any(c.islower() for c in password):
        return "Нууц үгэнд жижиг үсэг (a-z) орох ёстой"
    if not any(c.isupper() for c in password):
        return "Нууц үгэнд том үсэг (A-Z) орох ёстой"
    if not any(c.isdigit() for c in password):
        return "Нууц үгэнд тоо орох ёстой"
    if all(c.isalnum() for c in password):
        return "Нууц үгэнд тусгай тэмдэгт (!@#...) орох ёстой"
    return ""


def submit():
    # START / SIGN UP товч: mode-оос хамаарч нэвтэрнэ эсвэл бүртгүүлнэ.
    global message, online, saved_best, best_this_run
    inputs["name"].set_text(inputs["name"].text.strip())
    name = inputs["name"].text
    password = inputs["password"].text
    if name == "":
        message = "Эхлээд хоч нэрээ бичнэ үү"
        return

    if mode == "signup":
        problem = password_problem(password)
        if problem != "":
            message = problem
            return
        if password != inputs["confirm"].text:
            message = "Нууц үг таарахгүй байна"
            return
        status, data = ask_server("/register", {"name": name, "password": password})
        if status == 409:
            message = "Энэ хоч нэр авагдсан, өөрийг сонгоно уу"
            return
    else:
        if password == "":
            message = "Нууц үгээ бичнэ үү"
            return
        status, data = ask_server("/login", {"name": name, "password": password})
        if status == 404:
            message = "Ийм хоч нэр алга. Доорх \"Бүртгүүлэх\" дээр дарна уу"
            return
        if status == 401:
            message = "Нууц үг буруу"
            return

    if status == 400:
        message = data.get("error", "Хоч нэр эсвэл нууц үг буруу байна")
        return

    online = status == 200
    if online:
        saved_best = data["best"]
        message = ""
    else:
        saved_best = 0
        message = "Сервер асаагүй: оноо хадгалагдахгүй"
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
        board_message = "Сервер асаагүй байна"
    show_board = True


def game_over():
    global state, result_text, scores, saved_best, best_this_run
    best_this_run = max(best_this_run, score)
    result_text = ""
    if online and score > 0:
        status, data = ask_server("/scores", {"name": inputs["name"].text, "password": inputs["password"].text, "score": score})
        if status == 200:
            scores = data["scores"]
            saved_best = data["best"]
            result_text = "Дээд оноо " + str(data["best"]) + "   |   " + str(data["rank"]) + "-р байр"
        else:
            result_text = "Оноог хадгалж чадсангүй"
    elif not online:
        result_text = "Сервер асаагүй: оноо хадгалагдсангүй"
    state = "over"


def visible_fields():
    return ["name", "password", "confirm"] if mode == "signup" else ["name", "password"]


def focus(key):
    global field
    field = key
    inputs[key].touch()


def menu_key(event):
    # Цэс дээр товч дарахад: Tab/сум = талбар солих, Enter = дараагийн талбар эсвэл илгээх
    global message
    fields = visible_fields()
    i = fields.index(field)
    if event.key == pygame.K_TAB:
        step = -1 if event.mod & pygame.KMOD_SHIFT else 1
        focus(fields[(i + step) % len(fields)])
    elif event.key == pygame.K_DOWN:
        focus(fields[(i + 1) % len(fields)])
    elif event.key == pygame.K_UP:
        focus(fields[(i - 1) % len(fields)])
    elif event.key == pygame.K_RETURN:
        if i < len(fields) - 1:
            focus(fields[i + 1])
        else:
            submit()
    elif inputs[field].handle_key(event):
        message = ""


def menu_click(pos):
    # Хулганаар дарахад: товч, холбоос, нүдний icon, эсвэл талбар дотор курсор тавина
    global show_password
    if start_button.collidepoint(pos):
        submit()
    elif board_button.collidepoint(pos):
        open_board()
    elif switch_link.collidepoint(pos):
        switch_mode()
    else:
        for key in visible_fields():
            box = inputs[key]
            if box.rect.collidepoint(pos):
                if box.has_eye and eye_rect(box.rect).collidepoint(pos):
                    show_password = not show_password
                    focus(key)
                else:
                    focus(key)
                    box.click(pos[0])


def switch_mode():
    # Нэвтрэх <-> Бүртгүүлэх
    global mode, field, message
    mode = "signup" if mode == "login" else "login"
    inputs["password"].set_text("")
    inputs["confirm"].set_text("")
    focus("name")
    message = ""


def update_mouse_cursor():
    # Талбар дээр "I" хэлбэртэй, товч/холбоос/нүд дээр "гар" хэлбэртэй сум болгоно
    global current_cursor
    wanted = pygame.SYSTEM_CURSOR_ARROW
    pos = pygame.mouse.get_pos()
    if not show_board:
        if state == "menu":
            for key in visible_fields():
                box = inputs[key]
                if box.has_eye and eye_rect(box.rect).collidepoint(pos):
                    wanted = pygame.SYSTEM_CURSOR_HAND
                elif box.rect.collidepoint(pos):
                    wanted = pygame.SYSTEM_CURSOR_IBEAM
            if start_button.collidepoint(pos) or board_button.collidepoint(pos) or switch_link.collidepoint(pos):
                wanted = pygame.SYSTEM_CURSOR_HAND
        elif state == "over":
            if over_start_button.collidepoint(pos) or over_board_button.collidepoint(pos):
                wanted = pygame.SYSTEM_CURSOR_HAND
    if wanted != current_cursor:
        try:
            pygame.mouse.set_cursor(wanted)
        except Exception:
            pass
        current_cursor = wanted


# ---------- Үндсэн давталт ----------
async def main():
    global running, state, tick, dying_timer, banner_timer, score, level, astro_y, show_board, message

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
                    menu_key(event)
                elif state == "over":
                    if event.key == pygame.K_r:
                        start_game()
                    elif event.key == pygame.K_n:
                        state = "menu"
                        inputs["password"].set_text("")
                        inputs["confirm"].set_text("")
                        focus("name")
                        message = ""
                    elif event.key == pygame.K_t:
                        open_board()
    
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if state == "menu":
                    menu_click(event.pos)
                elif state == "over":
                    if over_start_button.collidepoint(event.pos):
                        start_game()
                    elif over_board_button.collidepoint(event.pos):
                        open_board()
    
        update_mouse_cursor()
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
            write(inputs["name"].text + "    Оноо " + str(score) + "    Дээд " + str(best) + "    Түвшин " + str(level), font_medium, "white", 20, 24)
            if banner_timer > 0:
                banner_timer -= 1
                write("ТҮВШИН " + str(level), font_big, (255, 215, 120), WIDTH // 2, 200, True)
                if level == TWO_METEORS_LEVEL:
                    write("2 СОЛИР!", font_medium, (255, 140, 100), WIDTH // 2, 260, True)
    
        elif state == "menu":
            screen.blit(astro_picture, (130, 250))
            write("СОЛИРЫН БОРОО", font_big, "white", WIDTH // 2, 76, True)
            write("Бүртгүүлэх" if mode == "signup" else "Нэвтрэх", font_medium, (95, 235, 205), WIDTH // 2, 122, True)
    
            draw_label("Хоч нэр", inputs["name"].rect)
            inputs["name"].draw(field == "name")
            draw_label("Нууц үг", inputs["password"].rect)
            inputs["password"].draw(field == "password")
            if mode == "signup":
                draw_label("Нууц үг давтах", inputs["confirm"].rect)
                inputs["confirm"].draw(field == "confirm")
                write("5+ тэмдэгт: a-z, A-Z, 0-9 ба тусгай тэмдэгт (!@#)", font_small, (150, 165, 200), WIDTH // 2, 392, True)
            write(message, font_small, (255, 170, 93), WIDTH // 2, 410, True)
            draw_button(start_button, "БҮРТГҮҮЛЭХ" if mode == "signup" else "ЭХЛЭХ")
            draw_button(board_button, "ТОП 10")
            link = "Бүртгэлтэй юу? Нэвтрэх" if mode == "signup" else "Шинэ тоглогч уу? Бүртгүүлэх"
            write(link, font_small, (95, 235, 205), WIDTH // 2, 490, True)
            write("Tab, Дээш/Доош: талбар солих    Тоглоомд: Дээш/Доош эсвэл W/S", font_small, (150, 165, 200), WIDTH // 2, 518, True)
    
        elif state == "over":
            write("ТОГЛООМ ДУУСЛАА", font_big, "white", WIDTH // 2, 180, True)
            write("Оноо " + str(score), font_medium, (255, 215, 120), WIDTH // 2, 250, True)
            write(result_text, font_small, (255, 170, 93), WIDTH // 2, 300, True)
            draw_button(over_start_button, "ДАХИН ТОГЛОХ")
            draw_button(over_board_button, "ТОП 10")
            write("R: дахин тоглох   N: хоч солих   T: топ 10   Esc: гарах", font_small, (150, 165, 200), WIDTH // 2, 470, True)
    
        # Top 10 самбар (товч дарахад л гарна)
        if show_board:
            dark = pygame.Surface((WIDTH, HEIGHT))
            dark.set_alpha(170)
            screen.blit(dark, (0, 0))
            panel = pygame.Rect(WIDTH // 2 - 190, 70, 380, 430)
            pygame.draw.rect(screen, (22, 30, 62), panel, border_radius=14)
            pygame.draw.rect(screen, (95, 235, 205), panel, 2, border_radius=14)
            write("ТОП 10", font_medium, "white", WIDTH // 2, 105, True)
            if board_message != "":
                write(board_message, font_small, (255, 170, 93), WIDTH // 2, 260, True)
            elif len(scores) == 0:
                write("Одоогоор оноо алга", font_small, "white", WIDTH // 2, 260, True)
            for i in range(len(scores)):
                color = (255, 170, 93) if scores[i]["name"].lower() == inputs["name"].text.lower() else "white"
                y = 145 + i * 31
                write(str(i + 1) + ".", font_small, color, panel.left + 30, y)
                write(scores[i]["name"], font_small, color, panel.left + 75, y)
                write(str(scores[i]["score"]), font_small, color, panel.right - 70, y)
            write("дурын товч эсвэл хулгана дарж хаана", font_small, (150, 165, 200), WIDTH // 2, 480, True)

        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(main())
# // commit hiih gj uzej bn