# GoBrew Engine API (+ OneLua cheatsheet)

GoBrew — крошечный Lua-движок для PSP Go на OneLua v4. Всё доступно через
глобальную таблицу `GB`. Сцены лежат в `psp/game/*.lua` и **грузятся
автоматически** при старте.

Экран: **480x272**. Один кадр = `input.update() → scene.update(dt) → scene.draw() → bridge.poll() → screen.flip()`.

---

## 1. Сцены (`GB.scenes`)

```lua
local scene = {}

function scene.enter(args) end   -- при входе (args из switch/push)
function scene.exit()      end   -- при выходе
function scene.update(dt)  end   -- логика, dt в секундах (0..0.05)
function scene.draw()      end   -- рендер

GB.scenes.register("myscene", scene)
```

- `GB.scenes.switch(name, args)` — сменить сцену (стек очищается)
- `GB.scenes.push(name, args)` / `GB.scenes.pop()` — оверлей поверх (пауза)
- `GB.scenes.name()` — имя активной сцены
- Верхние update/draw идут только у вершины стека.

---

## 2. Ввод (`GB.input`)

Кнопки: `up down left right cross circle square triangle l r start select`.

```lua
GB.input.down("cross")   -- зажата
GB.input.hit("cross")    -- нажата В ЭТОМ кадре
GB.input.up("cross")     -- отпущена в этом кадре
GB.input.axis()          -- ax, ay в -1..1 (мёртвая зона 0.25)
GB.input.axisRaw()       -- -128..127
GB.input.actionHit("jump", "cross")  -- по маппингу из config.lua
```

Читай только через `GB.input` — `buttons.read()` вызывает движок.

---

## 3. 2D-графика (`GB.gfx`)

```lua
local g = GB.gfx
g.W, g.H          -- 480, 272
g.colors.bg/.white/.accent/.gold/.danger/.dark/.gray/.accent2/.blue/.player/.bg2

g.text(x, y, "txt", size, color, shadowColor)      -- size ~0.5..1.3
g.panel(x, y, w, h)                                 -- панель с рамкой
g.bar(x, y, w, h, frac, fg, bg)                     -- прогресс-бар

-- камера
local cam = g.newcamera()
g.camFollow(cam, px, py, worldW, worldH)   -- слежение с клампом
g.wx(cam, x) / g.wy(cam, y)                -- мир -> экран
g.wfillrect(cam, x, y, w, h, color)        -- прямоугольник в мире
g.camShake(cam, amount)
```

Примитивы OneLua напрямую: `draw.fillrect(x,y,w,h,c)`, `draw.rect`,
`draw.line(x1,y1,x2,y2,c)`, `draw.filltriangle(...)`, `draw.gradrect(x,y,w,h,c1,c2,mode)` (`mode`: 0=H, 1=V, 2=диагональ), `draw.circle(x,y,r,c,30)`.

Текст: `screen.print(x, y, txt, size, face, shadow)`; выравнивание:
`__ACENTER`, `__ARIGHT`, `__ALEFT` (OneLua-константы).

Очистка кадра: `screen.clear(color)` или не звать вовсе (flip чистит чёрным).

---

## 4. Спрайты (`GB.sprite`) и ассеты (`GB.assets`)

```lua
local spr = GB.sprite.load("assets/player.png", 16, 16, {
	idle = { frames = {1},      fps = 2  },          -- loop по умолчанию
	run  = { frames = {1,2,3},  fps = 10, loop = false },
})
spr:play("run"); spr:update(dt)
spr:draw(cam, x, y)          -- blitsprite в мировых координатах
spr.finished                 -- доиграла ли нецикличная анимация
GB.sprite.fromImage(img, w, h, anims)  -- из готового IMAGE
```

Кэш ассетов: `GB.assets.image("...")`, `.sprite(path,fw,fh)`, `.sound("...")`,
`GB.assets.flush()` — сброс кэша. Пути относительные корня приложения.
**PNG максимум 512x512.** Нет файла — вернётся nil, игра не упадёт.

---

## 5. Тайловые карты (`GB.tilemap`)

```lua
local map = GB.tilemap.load{
	tile    = 16,
	rows    = LEVEL,             -- массив строк-символов
	solid   = { ["1"]=true, ["2"]=true, ["3"]=true },
	tileset = "assets/tiles.png", -- или nil: процедурная заглушка
}
```

Символы в `rows`: `0/./space` — пусто; цифры — id тайла (индекс в тайлсете
слева направо, 1-based); `o` — монетка; `F` — финиш; `P` — спавн.
Сущности попадают в `map.entities` (kind, x, y в пикселях), спавн — `map.spawn`.

- `map.pw, map.ph` — размер мира в пикселях
- `map.solidAt(px, py)` — твёрдый ли пиксель
- `map.solidTile(tx, ty)` — по координатам сетки (1-based)
- `map.draw(cam)` — рендер (нативный map OneLua либо ручной фоллбек)

---

## 6. Физика 2D (`GB.physics`) — AABB

```lua
local b = GB.physics.body(x, y, w, h, { maxvx=150, maxvy=320 })
b.vx, b.vy, b.onGround
GB.physics.move(b, dt, map, GRAV)     -- гравитация ~520, прыжок ~-200
GB.physics.overlap(ax,ay,aw,ah, bx,by,bw,bh)  -- пересечение AABB
```

`move` развязывает оси: сначала X, потом Y, упор в тайлы через `map.solidAt`.

---

## 7. Звук (`GB.audio`)

Форматы: **wav, mp3, s3m, bgm**.

```lua
GB.audio.sfx("jump")        -- assets/sfx/jump.wav
GB.audio.music("loop")      -- assets/music/loop.wav, зациклится
GB.audio.stopAll()          -- при выходе из сцены
```

Отсутствующий файл = тихий no-op.

---

## 8. 3D (`GB.g3d`, нативный amg OneLua)

OBJ-модели: `psp/assets/models/*.obj` (формат: v/f, треугольники надёжнее).

```lua
-- enter:
if not GB.g3d.begin{ fov=70 } then return end   -- init + свет
local m = GB.g3d.loadobj("assets/models/cube.obj")
model3d.scaling(m, 1, {2,2,2})
model3d.rotation(m, 1, {rx, ry, rz})   -- градусы
model3d.position(m, 1, {x, y, z})
local cam = GB.g3d.newcam()
GB.g3d.orbitCam(cam, angle, dist, height, {tx,ty,tz})

-- каждый кадр:
GB.g3d.frameStart()
GB.g3d.renderstyle("triangles"|"lines"|"points")
model3d.render(m, 0)   -- 0=FRONT(быстро), 1=TRANS, 2=ALL
GB.g3d.hudStart()      -- дальше 2D (HUD)
... screen.print(...) ...
GB.g3d.hudEnd()
GB.g3d.frameEnd()      -- amg.update(); screen.flip() делает loop

-- exit: GB.g3d.finish()
```

Доп. возможности amg (зывайте напрямую через pcall): 4 источника света
(`amg.light/typelight/poslight/colorlight`), туман `amg.fog(near,far,color)`,
cel-shading `model3d.shading`, физика `model3d.initphysics/updatephysics/setphysics`
(фигуры `__BOX/__SPHERE/__CONVEX`...), гравитация `amg.gravity(x,y,z)`,
лучи `amg.raytracing(pos, dir)`, хайтмапы `model3d.newmap("gray.png")`,
render-to-texture `texture3d.render`, анимированные текстуры `texture3d.setframes`.

В 3D-сценах ЛЮБОЙ 2D-вызов должен быть внутри `amg.mode2d(1)` — `hudStart/hudEnd`.

---

## 9. Прочее

- `GB.log("msg")` / `GB.logtail(n)` — лог (виден агенту и в оверлее)
- `GB.serialize(v)` — таблицы/значения -> строка
- `GB.join(rel)`, `GB.exists(rel)`, `GB.readfile`, `GB.writefile`
- `GB.config` — содержимое psp/config.lua
- `GB.isemu` — true в PPSSPP
- Отладочный оверлей: **SELECT** (fps, ram, сцена, мост)
- Аварийный выход: **L+R+START**
- Краш → recovery-экран: мост жив, агент может PUSH фикс + RELOAD

## 10. OneLua API (шпаргалка, используется напрямую)

```lua
os.cpu(333)            os.ram()             os.getdate()      os.exit()
screen.print(x,y,txt,size,color,shadow[,align])
screen.clear(color)    screen.flip()        screen.fps()
screen.textwidth(txt[,size])  screen.textheight()
screen.shot("path.png")                       -- скриншот в файл
color.new(r,g,b[,a])   color.loadpalette()
image.load("f.png")    image.load("f.png",fw,fh)  -- спрайт
img:blit(x,y[,alpha])  img:blit(x,y,sx,sy,w,h,alpha)  -- подрегион
image.blitsprite(img,x,y,frame[,alpha])
image.new(w,h,color)   image.pixel(img,x,y,color)     image.getw/geth(img)
image.rotate(img,angle) image.scale(img,percent)  image.resize(img,w,h)
map.new(tilesetImg, grid2D, tileW, tileH)   map.blit(map,x,y)
sound.load(path) sound.play(s[,ch]) sound.loop(s) sound.stop(s) sound.vol(s,50)
timer.new() -> t; timer.time()  -- миллисекунды
wlan.isconnected() wlan.getip() wlan.connect(1)
socket.server(port) socket.accept(srv) socket.connect(ip,port)
socket.send(s,data) socket.recv(s,size) socket.close(s)
files.exists(path) files.list(dir) files.mkdir(p) files.delete(p) files.size(p)
```

Бинарная заметка: `socket.recv` возвращает `(data, n)`; PNG/звук ходят строками
Lua без проблем (байтовые строки).

## 11. Именование и стиль

- Файлы сцен: `game/имя.lua`, сцена регистрирует себя через `GB.scenes.register`
- Все внешние вызовы OneLua, чей результат не гарантирован — в `pcall`
- Никаких `os.exit` в сценах: навигация через `GB.scenes.switch`
- Русские комментарии — норма проекта
