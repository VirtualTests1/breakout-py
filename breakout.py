import tkinter
import tkinter.messagebox
import random
import json
import os


def is_valid_rect(rect):
    return isinstance(rect, list) and len(rect) == 4


def is_intersect(rect1, rect2):
    if not is_valid_rect(rect1) or not is_valid_rect(rect2):
        return False
    return rect1[2] >= rect2[0] and rect1[0] <= rect2[2] and rect1[3] >= rect2[1] and rect1[1] <= rect2[3]


BLOCK_TYPES = [
    {'color': '#2ecc71', 'health': 1, 'score': 100},
    {'color': '#3498db', 'health': 2, 'score': 200},
    {'color': '#e67e22', 'health': 3, 'score': 300},
]

POWERUP_TYPES = {
    'paddle_grow': {'color': '#9b59b6', 'label': '+'},
    'paddle_shrink': {'color': '#e74c3c', 'label': '-'},
    'ball_speed_up': {'color': '#f39c12', 'label': '>>'},
    'ball_speed_down': {'color': '#1abc9c', 'label': '<<'},
    'penetrate': {'color': '#e91e63', 'label': 'P'},
}


class Block:
    def __init__(self, canvas, x, y, block_type=0):
        self.canvas = canvas
        self.type = block_type
        self.health = BLOCK_TYPES[block_type]['health']
        self.max_health = self.health
        self.score = BLOCK_TYPES[block_type]['score']
        self.color = BLOCK_TYPES[block_type]['color']
        self.width = 50
        self.height = 20
        self.id = canvas.create_rectangle(0, 0, self.width, self.height, fill=self.color, outline='white')
        self.canvas.move(self.id, x, y)
        self._pos = None
        self.update_color()

    def update_color(self):
        health_ratio = self.health / self.max_health
        if health_ratio >= 0.66:
            color = self.color
        elif health_ratio >= 0.33:
            color = self._darken_color(self.color, 0.7)
        else:
            color = self._darken_color(self.color, 0.4)
        self.canvas.itemconfig(self.id, fill=color)

    def _darken_color(self, color, factor):
        r = int(color[1:3], 16)
        g = int(color[3:5], 16)
        b = int(color[5:7], 16)
        r = int(r * factor)
        g = int(g * factor)
        b = int(b * factor)
        return f'#{r:02x}{g:02x}{b:02x}'

    def hit(self):
        self.health -= 1
        if self.health <= 0:
            return True
        self.update_color()
        return False

    def get_pos(self):
        if self._pos is None:
            self._pos = self.canvas.coords(self.id)
        return self._pos


class PowerUp:
    def __init__(self, canvas, x, y, powerup_type, speed=2):
        self.canvas = canvas
        self.type = powerup_type
        self.speed = speed
        self.size = 20
        self.color = POWERUP_TYPES[powerup_type]['color']
        self.label = POWERUP_TYPES[powerup_type]['label']
        self.id = canvas.create_oval(0, 0, self.size, self.size, fill=self.color, outline='white')
        self.text_id = canvas.create_text(self.size/2, self.size/2, text=self.label, fill='white', font=('Arial', 8, 'bold'))
        self.canvas.move(self.id, x - self.size/2, y)
        self.canvas.move(self.text_id, x - self.size/2, y)

    def draw(self):
        self.canvas.move(self.id, 0, self.speed)
        self.canvas.move(self.text_id, 0, self.speed)
        return self.get_pos()

    def get_pos(self):
        return self.canvas.coords(self.id)

    def delete(self):
        self.canvas.delete(self.id)
        self.canvas.delete(self.text_id)


class Bullet:
    def __init__(self, canvas, x, y, speed=5):
        self.canvas = canvas
        self.speed = speed
        self.id = canvas.create_rectangle(0, 0, 4, 10, fill='yellow')
        self.canvas.move(self.id, x, y)

    def draw(self):
        self.canvas.move(self.id, 0, -self.speed)
        return self.get_pos()

    def get_pos(self):
        return self.canvas.coords(self.id)

    def delete(self):
        self.canvas.delete(self.id)


class Ball:
    def __init__(self, canvas, paddle, blocks, powerups, bullets, speed, size=15, color='red'):
        self.canvas, self.blocks = canvas, blocks
        self.paddle, self.speed = paddle, speed
        self.base_speed = speed
        self.powerups = powerups
        self.bullets = bullets
        self.x, self.y = 0, -self.speed
        self.size = size
        self.color = color
        self.id = canvas.create_oval(10, 10, size, size, fill=color)
        self.canvas.move(self.id, 245, 300)
        self.is_penetrating = False
        self.penetrate_timer = 0

    def hit_block(self, pos):
        hit_blocks = []
        for block in self.blocks[:]:
            block_pos = block.get_pos()
            if is_intersect(pos, block_pos):
                hit_blocks.append((block, block_pos))
        
        for block, block_pos in hit_blocks:
            destroyed = block.hit()
            if destroyed:
                self.canvas.delete(block.id)
                if block in self.blocks:
                    self.blocks.remove(block)
                self.paddle.score += block.score
                if random.random() < 0.3:
                    self.spawn_powerup(block_pos)
        
        if self.is_penetrating:
            return False
        
        return len(hit_blocks) > 0

    def spawn_powerup(self, block_pos):
        if not is_valid_rect(block_pos):
            return
        types = list(POWERUP_TYPES.keys())
        powerup_type = random.choice(types)
        x = (block_pos[0] + block_pos[2]) / 2
        y = block_pos[3]
        self.powerups.append(PowerUp(self.canvas, x, y, powerup_type))

    def draw(self):
        self.canvas.move(self.id, self.x, self.y)
        pos = self.canvas.coords(self.id)
        
        if not is_valid_rect(pos):
            return True
        
        if self.is_penetrating:
            self.penetrate_timer -= 1
            if self.penetrate_timer <= 0:
                self.is_penetrating = False
                self.canvas.itemconfig(self.id, fill=self.color)
        
        if pos[1] <= 0:
            self.y = abs(self.y)
        if pos[3] >= self.canvas.winfo_height():
            return False
        if pos[0] <= 0:
            self.x = abs(self.x)
        if pos[2] >= self.canvas.winfo_width():
            self.x = -abs(self.x)
        
        self.hit_block(pos)
        
        paddle_pos = self.canvas.coords(self.paddle.id)
        if is_intersect(pos, paddle_pos) and self.y > 0:
            self.y = -abs(self.y)
            
            ball_center_x = (pos[0] + pos[2]) / 2
            paddle_left = paddle_pos[0]
            paddle_right = paddle_pos[2]
            paddle_center_x = (paddle_left + paddle_right) / 2
            paddle_width = paddle_right - paddle_left
            
            offset_ratio = (ball_center_x - paddle_center_x) / (paddle_width / 2)
            offset_ratio = max(-1.0, min(1.0, offset_ratio))
            
            max_x_speed = abs(self.speed) * 1.5
            base_x_speed = offset_ratio * max_x_speed
            
            if self.paddle.direction == 'left':
                base_x_speed -= abs(self.speed) * 0.3
            elif self.paddle.direction == 'right':
                base_x_speed += abs(self.speed) * 0.3
            
            self.x = max(-max_x_speed, min(max_x_speed, base_x_speed))
            
            if abs(self.x) < 0.1:
                self.x = 0.1 if base_x_speed >= 0 else -0.1
        
        return True

    def reset(self):
        self.canvas.coords(self.id, 10, 10, 10 + self.size, 10 + self.size)
        self.canvas.move(self.id, 245, 300)
        self.x, self.y = 0, -self.base_speed
        self.speed = self.base_speed
        self.is_penetrating = False
        self.penetrate_timer = 0
        self.canvas.itemconfig(self.id, fill=self.color)


class Paddle:
    def __init__(self, canvas, speed, width=100, height=10, color='blue'):
        self.canvas, self.speed = canvas, speed
        self.base_width = width
        self.width = width
        self.height = height
        self.color = color
        self.id = canvas.create_rectangle(0, 0, width, height, fill=color)
        self.canvas.move(self.id, 200, 350)
        self.x, self.direction = 0, None
        self.score = 0
        self.lives = 3
        
        self.bullet_cooldown = 0
        self.bullet_max_cooldown = 60
        self.can_shoot = True

    def draw(self):
        pos = self.canvas.coords(self.id)
        if is_valid_rect(pos):
            if pos[0] + self.x >= 0 and pos[2] + self.x <= self.canvas.winfo_width():
                self.canvas.move(self.id, self.x, 0)
            else:
                self.x = 0
        
        if self.bullet_cooldown > 0:
            self.bullet_cooldown -= 1
            if self.bullet_cooldown <= 0:
                self.can_shoot = True

    def move_left(self, _):
        self.x = -self.speed
        self.direction = 'left'

    def move_right(self, _):
        self.x = self.speed
        self.direction = 'right'

    def stop(self, _):
        self.x = 0
        self.direction = None

    def shoot(self, bullets, blocks):
        if not self.can_shoot:
            return
        pos = self.canvas.coords(self.id)
        if not is_valid_rect(pos):
            return
        x = (pos[0] + pos[2]) / 2
        y = pos[1]
        bullets.append(Bullet(self.canvas, x, y))
        self.can_shoot = False
        self.bullet_cooldown = self.bullet_max_cooldown

    def grow(self):
        pos = self.canvas.coords(self.id)
        if not is_valid_rect(pos):
            return
        center_x = (pos[0] + pos[2]) / 2
        new_width = min(self.width + 30, 200)
        self.canvas.coords(self.id, center_x - new_width/2, pos[1], center_x + new_width/2, pos[3])
        self.width = new_width

    def shrink(self):
        pos = self.canvas.coords(self.id)
        if not is_valid_rect(pos):
            return
        center_x = (pos[0] + pos[2]) / 2
        new_width = max(self.width - 20, 50)
        self.canvas.coords(self.id, center_x - new_width/2, pos[1], center_x + new_width/2, pos[3])
        self.width = new_width

    def reset_size(self):
        pos = self.canvas.coords(self.id)
        if not is_valid_rect(pos):
            return
        center_x = (pos[0] + pos[2]) / 2
        self.width = self.base_width
        self.canvas.coords(self.id, center_x - self.width/2, pos[1], center_x + self.width/2, pos[3])

    def reset_position(self):
        self.canvas.coords(self.id, 0, 0, self.base_width, self.height)
        self.canvas.move(self.id, 200, 350)
        self.width = self.base_width


class LevelEditor:
    def __init__(self, parent, canvas_width=500, canvas_height=300, callback=None):
        self.window = tkinter.Toplevel(parent)
        self.window.title('关卡编辑器')
        self.window.grab_set()
        
        self.canvas_width = canvas_width
        self.canvas_height = canvas_height
        self.block_width = 50
        self.block_height = 20
        self.callback = callback
        
        self.current_type = 0
        self.grid = {}
        
        self.create_ui()
        
        self.window.protocol('WM_DELETE_WINDOW', self.on_close)

    def create_ui(self):
        toolbar = tkinter.Frame(self.window)
        toolbar.pack(fill=tkinter.X, padx=5, pady=5)
        
        tkinter.Label(toolbar, text='砖块类型:').pack(side=tkinter.LEFT, padx=5)
        
        self.type_buttons = []
        for i, bt in enumerate(BLOCK_TYPES):
            btn = tkinter.Button(toolbar, text=f'类型{i+1}\n(血量{bt["health"]})', 
                                 bg=bt['color'], width=8,
                                 command=lambda idx=i: self.select_type(idx))
            btn.pack(side=tkinter.LEFT, padx=2)
            self.type_buttons.append(btn)
        
        eraser_btn = tkinter.Button(toolbar, text='橡皮擦', bg='#bdc3c7', width=8,
                                     command=lambda: self.select_type(-1))
        eraser_btn.pack(side=tkinter.LEFT, padx=2)
        self.type_buttons.append(eraser_btn)
        
        clear_btn = tkinter.Button(toolbar, text='清空', command=self.clear_grid)
        clear_btn.pack(side=tkinter.LEFT, padx=5)
        
        save_btn = tkinter.Button(toolbar, text='保存并使用', command=self.save_and_use)
        save_btn.pack(side=tkinter.LEFT, padx=5)
        
        self.canvas = tkinter.Canvas(self.window, width=self.canvas_width, height=self.canvas_height, 
                                      bg='#34495e', highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)
        
        self.draw_grid_lines()
        
        self.canvas.bind('<Button-1>', self.on_click)
        self.canvas.bind('<B1-Motion>', self.on_drag)
        
        self.preview_id = None

    def select_type(self, type_idx):
        self.current_type = type_idx
        for i, btn in enumerate(self.type_buttons):
            if i == type_idx or (type_idx == -1 and i == len(self.type_buttons)-1):
                btn.config(relief=tkinter.SUNKEN)
            else:
                btn.config(relief=tkinter.RAISED)

    def draw_grid_lines(self):
        for x in range(0, self.canvas_width, self.block_width):
            self.canvas.create_line(x, 0, x, self.canvas_height, fill='#4a6278', dash=(2, 2))
        for y in range(0, self.canvas_height, self.block_height):
            self.canvas.create_line(0, y, self.canvas_width, y, fill='#4a6278', dash=(2, 2))

    def get_grid_pos(self, x, y):
        grid_x = int(x // self.block_width)
        grid_y = int(y // self.block_height)
        return grid_x, grid_y

    def on_click(self, event):
        grid_x, grid_y = self.get_grid_pos(event.x, event.y)
        key = (grid_x, grid_y)
        
        if self.current_type == -1:
            if key in self.grid:
                self.canvas.delete(self.grid[key]['id'])
                del self.grid[key]
        elif 0 <= grid_x * self.block_width < self.canvas_width and 0 <= grid_y * self.block_height < self.canvas_height:
            if key in self.grid:
                self.canvas.delete(self.grid[key]['id'])
            
            x = grid_x * self.block_width
            y = grid_y * self.block_height
            block_id = self.canvas.create_rectangle(x, y, x + self.block_width, y + self.block_height,
                                                     fill=BLOCK_TYPES[self.current_type]['color'], outline='white')
            self.grid[key] = {'type': self.current_type, 'id': block_id}

    def on_drag(self, event):
        self.on_click(event)

    def clear_grid(self):
        for key in list(self.grid.keys()):
            self.canvas.delete(self.grid[key]['id'])
            del self.grid[key]

    def save_and_use(self):
        level_data = []
        for (grid_x, grid_y), data in self.grid.items():
            x = grid_x * self.block_width
            y = grid_y * self.block_height
            level_data.append({'x': x, 'y': y, 'type': data['type']})
        
        if self.callback:
            self.callback(level_data)
        
        self.on_close()

    def on_close(self):
        self.window.grab_release()
        self.window.destroy()


class Breakout(tkinter.Tk):
    def __init__(self):
        super().__init__()
        self.title('Breakout Game | 增强版')
        self.canvas_width = 500
        self.canvas_height = 400
        self.canvas = tkinter.Canvas(self, width=self.canvas_width, height=self.canvas_height, bd=0, bg='#2c3e50')
        self.canvas.pack()
        
        self.current_level = 1
        self.game_running = False
        self.game_paused = False
        self.powerups = []
        self.bullets = []
        self.blocks = []
        
        self._last_score = None
        self._last_level = None
        self._last_lives = None
        self._last_cooldown = None
        
        self.level_layouts = self.create_level_layouts()
        
        self.create_ui()
        self.setup_controls()
        self.start_level(1)

    def create_level_layouts(self):
        layouts = []
        
        level1 = []
        for x in range(8):
            for y in range(4):
                block_type = y % 3
                level1.append({'x': x * 50 + 50, 'y': y * 20 + 20, 'type': block_type})
        layouts.append(level1)
        
        level2 = []
        for x in range(10):
            for y in range(6):
                block_type = 1 if y < 3 else 2
                level2.append({'x': x * 50, 'y': y * 20 + 20, 'type': block_type})
        layouts.append(level2)
        
        return layouts

    def create_ui(self):
        self.info_frame = tkinter.Frame(self)
        self.info_frame.pack(fill=tkinter.X, padx=5, pady=5)
        
        self.score_label = tkinter.Label(self.info_frame, text='分数: 0', font=('Arial', 12))
        self.score_label.pack(side=tkinter.LEFT, padx=10)
        
        self.level_label = tkinter.Label(self.info_frame, text='关卡: 1', font=('Arial', 12))
        self.level_label.pack(side=tkinter.LEFT, padx=10)
        
        self.lives_label = tkinter.Label(self.info_frame, text='生命: 3', font=('Arial', 12))
        self.lives_label.pack(side=tkinter.LEFT, padx=10)
        
        self.cooldown_label = tkinter.Label(self.info_frame, text='子弹: 就绪', font=('Arial', 12))
        self.cooldown_label.pack(side=tkinter.LEFT, padx=10)
        
        btn_frame = tkinter.Frame(self.info_frame)
        btn_frame.pack(side=tkinter.RIGHT, padx=5)
        
        self.editor_btn = tkinter.Button(btn_frame, text='关卡编辑', command=self.open_level_editor)
        self.editor_btn.pack(side=tkinter.LEFT, padx=2)
        
        self.pause_btn = tkinter.Button(btn_frame, text='暂停', command=self.toggle_pause)
        self.pause_btn.pack(side=tkinter.LEFT, padx=2)
        
        self.restart_btn = tkinter.Button(btn_frame, text='重开', command=self.restart_game)
        self.restart_btn.pack(side=tkinter.LEFT, padx=2)

    def setup_controls(self):
        self.canvas.bind_all('<KeyPress-Left>', self.on_key_left)
        self.canvas.bind_all('<KeyPress-Right>', self.on_key_right)
        self.canvas.bind_all('<KeyRelease-Left>', self.on_key_release)
        self.canvas.bind_all('<KeyRelease-Right>', self.on_key_release)
        self.canvas.bind_all('<KeyPress-Up>', self.on_key_up)
        self.canvas.bind_all('<KeyPress-space>', self.on_space)

    def on_key_left(self, event):
        if self.game_running and not self.game_paused and self.paddle:
            self.paddle.move_left(event)

    def on_key_right(self, event):
        if self.game_running and not self.game_paused and self.paddle:
            self.paddle.move_right(event)

    def on_key_release(self, event):
        if self.paddle:
            self.paddle.stop(event)

    def on_key_up(self, event):
        if self.game_running and not self.game_paused and self.paddle:
            self.paddle.shoot(self.bullets, self.blocks)

    def on_space(self, event):
        self.toggle_pause()

    def create_blocks(self, level_data):
        self.blocks = []
        for block_data in level_data:
            x = block_data.get('x', 0)
            y = block_data.get('y', 0)
            block_type = block_data.get('type', 0)
            self.blocks.append(Block(self.canvas, x, y, block_type))

    def start_level(self, level_num):
        self.current_level = level_num
        self.clear_powerups()
        self.clear_bullets()
        self.clear_blocks()
        
        if level_num <= len(self.level_layouts):
            level_data = self.level_layouts[level_num - 1]
        else:
            level_data = self.level_layouts[-1]
        
        self.create_blocks(level_data)
        
        base_speed = 2 + (level_num - 1) * 0.5
        
        if not hasattr(self, 'paddle') or not self.paddle:
            self.paddle = Paddle(self.canvas, base_speed * 1.5)
        else:
            self.paddle.reset_size()
            self.paddle.reset_position()
            self.paddle.lives = 3
            if level_num == 1:
                self.paddle.score = 0
        
        if not hasattr(self, 'ball') or not self.ball:
            self.ball = Ball(self.canvas, self.paddle, self.blocks, self.powerups, self.bullets, base_speed)
        else:
            self.ball.base_speed = base_speed
            self.ball.reset()
        
        self.game_running = True
        self.game_paused = False
        self.update_ui()
        self.after(10, self.loop)

    def toggle_pause(self):
        if self.game_running:
            self.game_paused = not self.game_paused
            self.pause_btn.config(text='继续' if self.game_paused else '暂停')

    def restart_game(self):
        self.game_running = False
        self.start_level(1)

    def open_level_editor(self):
        self.game_paused = True
        LevelEditor(self, self.canvas_width, 300, self.on_custom_level)

    def on_custom_level(self, level_data):
        if not level_data:
            return
        
        self.level_layouts.append(level_data)
        self.current_level = len(self.level_layouts)
        self.game_running = False
        self.clear_blocks()
        self.clear_powerups()
        self.clear_bullets()
        self.start_level(self.current_level)

    def clear_blocks(self):
        for block in self.blocks:
            self.canvas.delete(block.id)
        self.blocks = []

    def clear_powerups(self):
        for powerup in self.powerups:
            powerup.delete()
        self.powerups = []

    def clear_bullets(self):
        for bullet in self.bullets:
            bullet.delete()
        self.bullets = []

    def update_ui(self):
        if self._last_score != self.paddle.score:
            self.score_label.config(text=f'分数: {self.paddle.score}')
            self._last_score = self.paddle.score
        
        if self._last_level != self.current_level:
            self.level_label.config(text=f'关卡: {self.current_level}')
            self._last_level = self.current_level
        
        if self._last_lives != self.paddle.lives:
            self.lives_label.config(text=f'生命: {self.paddle.lives}')
            self._last_lives = self.paddle.lives
        
        current_cooldown_state = (self.paddle.can_shoot, self.paddle.bullet_cooldown)
        if self._last_cooldown != current_cooldown_state:
            if self.paddle.can_shoot:
                self.cooldown_label.config(text='子弹: 就绪')
            else:
                progress = 100 - int((self.paddle.bullet_cooldown / self.paddle.bullet_max_cooldown) * 100)
                progress = max(0, min(100, progress))
                self.cooldown_label.config(text=f'子弹: {progress}%')
            self._last_cooldown = current_cooldown_state

    def apply_powerup(self, powerup_type):
        if powerup_type == 'paddle_grow':
            self.paddle.grow()
        elif powerup_type == 'paddle_shrink':
            self.paddle.shrink()
        elif powerup_type == 'ball_speed_up':
            self.ball.speed = min(self.ball.speed * 1.3, self.ball.base_speed * 2)
        elif powerup_type == 'ball_speed_down':
            self.ball.speed = max(self.ball.speed * 0.7, self.ball.base_speed * 0.5)
        elif powerup_type == 'penetrate':
            self.ball.is_penetrating = True
            self.ball.penetrate_timer = 300
            self.canvas.itemconfig(self.ball.id, fill='#e91e63')

    def update_bullets(self):
        for bullet in self.bullets[:]:
            pos = bullet.draw()
            if not is_valid_rect(pos) or pos[1] <= 0:
                bullet.delete()
                if bullet in self.bullets:
                    self.bullets.remove(bullet)
                continue
            
            for block in self.blocks[:]:
                block_pos = block.get_pos()
                if is_intersect(pos, block_pos):
                    destroyed = block.hit()
                    if destroyed:
                        self.canvas.delete(block.id)
                        if block in self.blocks:
                            self.blocks.remove(block)
                        self.paddle.score += block.score
                        if random.random() < 0.3:
                            self.spawn_powerup_at(block_pos)
                    bullet.delete()
                    if bullet in self.bullets:
                        self.bullets.remove(bullet)
                    break

    def spawn_powerup_at(self, block_pos):
        if not is_valid_rect(block_pos):
            return
        types = list(POWERUP_TYPES.keys())
        powerup_type = random.choice(types)
        x = (block_pos[0] + block_pos[2]) / 2
        y = block_pos[3]
        self.powerups.append(PowerUp(self.canvas, x, y, powerup_type))

    def update_powerups(self):
        for powerup in self.powerups[:]:
            pos = powerup.draw()
            
            if not is_valid_rect(pos) or pos[1] >= self.canvas.winfo_height():
                powerup.delete()
                if powerup in self.powerups:
                    self.powerups.remove(powerup)
                continue
            
            paddle_pos = self.canvas.coords(self.paddle.id)
            if is_intersect(pos, paddle_pos):
                self.apply_powerup(powerup.type)
                powerup.delete()
                if powerup in self.powerups:
                    self.powerups.remove(powerup)

    def loop(self):
        if not self.game_running:
            return
        
        if self.game_paused:
            self.after(10, self.loop)
            return
        
        if len(self.blocks) == 0:
            self.show_level_complete()
            return
        
        ball_alive = self.ball.draw()
        
        if not ball_alive:
            self.paddle.lives -= 1
            if self.paddle.lives <= 0:
                self.show_game_over()
                return
            self.ball.reset()
            self.paddle.reset_size()
        
        self.paddle.draw()
        self.update_bullets()
        self.update_powerups()
        self.update_ui()
        
        self.after(10, self.loop)

    def show_level_complete(self):
        self.game_running = False
        result = tkinter.messagebox.askyesno('关卡完成!', 
            f'恭喜通过第 {self.current_level} 关!\n分数: {self.paddle.score}\n\n是否继续下一关?')
        
        if result:
            next_level = self.current_level + 1
            if next_level > len(self.level_layouts):
                next_level = 1
            self.start_level(next_level)
        else:
            self.game_running = True
            self.game_paused = True

    def show_game_over(self):
        self.game_running = False
        result = tkinter.messagebox.askyesno('游戏结束', 
            f'最终分数: {self.paddle.score}\n到达关卡: {self.current_level}\n\n是否重新开始?')
        
        if result:
            self.start_level(1)


if __name__ == '__main__':
    Breakout().mainloop()
