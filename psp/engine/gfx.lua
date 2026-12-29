----------------------------------------------------------------------
-- GOBREW :: engine/gfx.lua
-- 2D-графика: экран, цвета, камера, примитивы-помощники,
-- процедурные заглушки (спрайты/тайлсеты без PNG-ассетов).
----------------------------------------------------------------------

local G = {}

G.W, G.H = 480, 272              -- разрешение PSP

-- Создание цвета с fallback (файл-локальный хелпер)
local function col(r, g, b, a)
	local ok, v = pcall(color.new, r, g, b, a)
	if ok and v then return v end
	return color.new(r, g, b)
end

-- Палитра движка (создаётся в init)
G.colors = {}

function G.init()
	local c = G.colors
	c.bg       = col(12, 14, 22)
	c.bg2      = col(24, 28, 44)
	c.white    = col(240, 240, 245)
	c.gray     = col(130, 134, 150)
	c.dark     = col(30, 32, 40, 190)
	c.accent   = col(64, 220, 160)   -- мятно-зелёный
	c.accent2  = col(255, 170, 60)   -- оранжевый
	c.danger   = col(255, 80, 80)
	c.gold     = col(255, 214, 64)
	c.blue     = col(90, 160, 255)
	c.player   = col(80, 220, 255)
	G.screenbg = c.bg
	return G
end

----------------------------------------------------------------------
-- КАМЕРА (2D): мир -> экран.
----------------------------------------------------------------------
function G.newcamera(x, y)
	return { x = x or 0, y = y or 0, sx = 0, sy = 0 } -- sx/sy = тряска
end

-- Плавное слежение за точкой (центр экрана), с клампом в границы мира
function G.camFollow(cam, tx, ty, worldw, worldh, lerp)
	lerp = lerp or 0.15
	local tx2 = tx - G.W / 2
	local ty2 = ty - G.H / 2
	if worldw and worldw > G.W then
		tx2 = math.max(0, math.min(tx2, worldw - G.W))
	else
		tx2 = 0
	end
	if worldh and worldh > G.H then
		ty2 = math.max(0, math.min(ty2, worldh - G.H))
	else
		ty2 = 0
	end
	cam.x = cam.x + (tx2 - cam.x) * lerp
	cam.y = cam.y + (ty2 - cam.y) * lerp
end

function G.camShake(cam, amount)
	cam.sx = (math.random() * 2 - 1) * amount
	cam.sy = (math.random() * 2 - 1) * amount
end

function G.wx(cam, x) return math.floor(x - cam.x + cam.sx) end
function G.wy(cam, y) return math.floor(y - cam.y + cam.sy) end

----------------------------------------------------------------------
-- ПРИМИТИВЫ
----------------------------------------------------------------------

-- Текст с тенью по умолчанию
function G.text(x, y, txt, size, face, shadow, align)
	screen.print(x, y, tostring(txt), size or 0.7,
		face or G.colors.white, shadow or G.colors.dark, align)
end

-- Полупрозрачная панель
function G.panel(x, y, w, h)
	draw.fillrect(x, y, w, h, G.colors.dark)
	draw.rect(x, y, w, h, G.colors.accent)
end

-- Прогресс-бар
function G.bar(x, y, w, h, frac, fg, bg)
	frac = math.max(0, math.min(1, frac or 0))
	draw.fillrect(x, y, w, h, bg or G.colors.bg2)
	if frac > 0 then
		draw.fillrect(x, y, math.floor(w * frac), h, fg or G.colors.accent)
	end
	draw.rect(x, y, w, h, G.colors.gray)
end

-- Квадрат/прямоугольник в мировых координатах
function G.wfillrect(cam, x, y, w, h, color)
	draw.fillrect(G.wx(cam, x), G.wy(cam, y), w, h, color)
end
function G.wrect(cam, x, y, w, h, color)
	draw.rect(G.wx(cam, x), G.wy(cam, y), w, h, color)
end

----------------------------------------------------------------------
-- ПРОЦЕДУРНЫЕ ЗАГЛУШКИ (чтобы игра работала вообще без ассетов)
-- Рисование примитивов в OneLua идёт на экран, поэтому изображения
-- собираются потыкательно через image.pixel — только на старте.
----------------------------------------------------------------------

-- Тайлсет 4x1 тайлов по `tile` px: 1 трава, 2 земля, 3 кирпич, 4 флаг
function G.placeholderTileset(tile)
	tile = tile or 16
	local img = image.new(tile * 4, tile, G.colors.white)
	if not img then return nil end
	local c = G.colors
	local function fillTile(idx, fn)
		local ox = (idx - 1) * tile
		for yy = 0, tile - 1 do
			for xx = 0, tile - 1 do
				local col = fn(xx, yy)
				if col then image.pixel(img, ox + xx, yy, col) end
			end
		end
	end
	fillTile(1, function(xx, yy)                       -- трава
		if yy < 4 then return c.accent end
		if yy < 6 then return col(46, 160, 120) end
		return col(96, 66, 46)
	end)
	fillTile(2, function(xx, yy)                       -- земля
		if (xx * 7 + yy * 13) % 11 == 0 then return col(70, 48, 34) end
		return col(96, 66, 46)
	end)
	fillTile(3, function(xx, yy)                       -- кирпич
		local row = math.floor(yy / 4)
		if yy % 4 == 0 then return col(180, 90, 70) end
		if (xx + row * 4) % 8 == 0 then return col(180, 90, 70) end
		return col(210, 120, 95)
	end)
	fillTile(4, function(xx, yy)                       -- флаг (финиш)
		if xx < 2 then return col(120, 120, 130) end
		if xx < tile - 1 and yy < tile / 2 then return c.gold end
		return nil
	end)
	return img
end

-- Спрайт-заглушка: сетка кадров w*h, painter(xx,yy,frame)->color|nil
function G.placeholderSprite(w, h, frames, painter)
	frames = frames or 1
	local img = image.new(w * frames, h, G.colors.white)
	if not img then return nil end
	for f = 1, frames do
		local ox = (f - 1) * w
		for yy = 0, h - 1 do
			for xx = 0, w - 1 do
				local col = painter(xx, yy, f)
				if col then image.pixel(img, ox + xx, yy, col) end
			end
		end
	end
	return img
end

return G
