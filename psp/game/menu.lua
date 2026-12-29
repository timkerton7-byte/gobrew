----------------------------------------------------------------------
-- GOBREW :: game/menu.lua
-- Демо: главное меню. Показывает сцены, ввод, анимацию и статус моста.
----------------------------------------------------------------------

local g = GB.gfx
local c = g.colors

local scene = {}
local items, sel, t, logo
local W, H = g.W, g.H

function scene.enter()
	items = {
		{ label = "Play 2D Demo",   act = function() GB.scenes.switch("play2d") end },
		{ label = "Play 3D Demo",   act = function() GB.scenes.switch("play3d") end },
		{ label = "About",          act = function() GB.scenes.push("menu_about") end },
	}
	sel, t = 1, 0
	logo = GB.gfx.placeholderSprite(24, 24, 1, function(xx, yy)
		local d = math.abs(xx - 12) + math.abs(yy - 12)
		if d < 10 then return d < 6 and c.accent or c.bg2 end
		return nil
	end)
end

function scene.update(dt)
	t = t + dt
	if GB.input.hit("down") then sel = sel % #items + 1 end
	if GB.input.hit("up") then sel = (sel - 2) % #items + 1 end
	if GB.input.hit("cross") then
		GB.audio.sfx("coin")
		items[sel].act()
	end
	if t > 6 then t = 0 end
end

function scene.draw()
	-- фон: градиент + сетка
	draw.gradrect(0, 0, W, H, c.bg2, c.bg, 1)
	for x = 0, W, 24 do
		draw.line(x, 0, x, H, c.bg2)
	end
	for y = 0, H, 24 do
		draw.line(0, y, W, y, c.bg2)
	end

	-- прыгающий лого-куб
	local bounce = math.abs(math.sin(t * 3)) * 18
	if logo then
		image.blit(logo, W / 2 - 12, 60 - bounce)
	end

	g.text(W / 2, 24, "G O B R E W", 1.3, c.white, nil, __ACENTER or 1)
	g.text(W / 2, 44, "tiny lua engine for PSP Go", 0.6, c.accent, nil, __ACENTER or 1)

	for i, it in ipairs(items) do
		local y = 130 + i * 22
		local color = (i == sel) and c.gold or c.white
		if i == sel then
			draw.fillrect(W / 2 - 90, y - 4, 180, 18, c.dark)
			g.text(W / 2 - 96, y, ">", 0.8, c.accent2)
		end
		g.text(W / 2, y, it.label, 0.8, color, nil, __ACENTER or 1)
	end

	-- футер: статус
	g.text(8, H - 26, ("bridge: %s"):format(GB.bridge.status()), 0.55, c.gray)
	g.text(8, H - 14, ("fps %d | %s v%s"):format(screen.fps() or 0, GB.name, GB.version), 0.55, c.gray)
	g.text(W - 8, H - 14, "SELECT: debug", 0.55, c.gray, nil, __ARIGHT or 3)
end

-- Оверлей "About" поверх меню (демонстрация scenes.push/pop)
local about = {}
function about.enter() end
function about.update()
	if GB.input.hit("cross") or GB.input.hit("circle") then GB.scenes.pop() end
end
function about.draw()
	g.panel(70, 60, W - 140, 150)
	g.text(W / 2, 70, "GOBREW", 1, c.accent, nil, __ACENTER or 1)
	local lines = {
		"Engine: scenes, 2D, 3D (amg), physics,",
		"tilemaps, sprites, sound, assets.",
		"",
		"Agent bridge: TCP on PSP + MCP server on PC,",
		"so AI agents can push scripts, grab",
		"screenshots and hot-reload the game.",
	}
	for i, l in ipairs(lines) do
		g.text(W / 2, 96 + i * 15, l, 0.6, c.white, nil, __ACENTER or 1)
	end
	g.text(W / 2, 190, "X / O - close", 0.6, c.gold, nil, __ACENTER or 1)
end

GB.scenes.register("menu", scene)
GB.scenes.register("menu_about", about)
