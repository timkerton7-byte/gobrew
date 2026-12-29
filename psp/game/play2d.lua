----------------------------------------------------------------------
-- GOBREW :: game/play2d.lua
-- Демо: 2D-платформер на движке. Тайловая карта, AABB-физика,
-- монетки, финиш, камера, HUD, звуки (если есть wav-ассеты).
-- Работает даже БЕЗ PNG-ассетов (процедурные заглушки).
----------------------------------------------------------------------

local g = GB.gfx
local c = g.colors
local P = GB.physics

local scene = {}

-- '#': берег: 1=трава 2=земля 3=кирпич; 'o' монета, 'F' финиш, 'P' спавн
local LEVEL = {
	"............................................",
	"............................................",
	".........................................F.",
	".......................................3333",
	"...........................................",
	".................o..............o..........",
	"................333............333.........",
	"...........................................",
	".......o.....o.....................o.......",
	".....3333...333................3333........",
	"...........................................",
	"..o......................o.................",
	".333.............333....333................",
	"...........................................",
	".P.........o...............................",
	"2222222222222222222222222222222222222222222",
	"2222222222222222222222222222222222222222222",
}

local T = 16
local GRAV, JUMPV, RUNV = 520, -200, 150

local map, player, cam, coins, got, msg, mt, t, sprite

local function makePlayerArt()
	-- пробуем настоящий ассет
	sprite = GB.sprite.load("assets/player.png", T, T, {
		idle = { frames = { 1 }, fps = 2 },
		run  = { frames = { 1, 2 }, fps = 10 },
	})
	if sprite.img then return end
	-- процедурный человечек 12x14, 2 кадра (шаг ногой)
	local art = g.placeholderSprite(12, 14, 2, function(xx, yy, f)
		if xx >= 2 and xx <= 9 and yy >= 1 and yy <= 4 then
			return c.player                      -- голова
		end
		if yy == 2 and (xx == 3 or xx == 8) then
			return c.white                       -- глаза
		end
		if xx >= 3 and xx <= 8 and yy >= 5 and yy <= 10 then
			return c.blue                        -- тело
		end
		local leg = (f == 2) and (yy >= 11) and ((xx <= 4 and yy <= 13) or (xx >= 7 and yy >= 12))
		local leg1 = (f == 1) and (yy >= 11 and yy <= 13) and (xx >= 4 and xx <= 7)
		if leg or leg1 then return c.accent2 end
		return nil
	end)
	if art then
		sprite = GB.sprite.fromImage(art, 12, 14, {
			idle = { frames = { 1 }, fps = 2 },
			run  = { frames = { 1, 2 }, fps = 10 },
		})
	end
end

function scene.enter()
	map = GB.tilemap.load({
		tile = T,
		rows = LEVEL,
		solid = { ["1"] = true, ["2"] = true, ["3"] = true },
		tileset = "assets/tiles.png",
	})
	cam = g.newcamera()
	coins, got, msg, mt, t = {}, 0, nil, 0, 0
	local spawn = map.spawn or { x = 32, y = 32 }
	player = P.body(spawn.x, spawn.y, 12, 14, { maxvy = 320 })
	makePlayerArt()
	GB.log(("play2d: world %dx%d, coins %d"):format(map.pw, map.ph, #map.entities))
end

function scene.update(dt)
	t = t + dt
	if msg then
		mt = mt + dt
		if mt > 2.5 then msg = nil end
	end

	-- выход в меню
	if GB.input.hit("circle") then
		GB.scenes.switch("menu")
		return
	end

	-- движение
	local ax, ay = GB.input.axis()
	local dir = 0
	if GB.input.down("left") or ax < 0 then dir = -1 end
	if GB.input.down("right") or ax > 0 then dir = 1 end
	player.vx = dir * RUNV
	if dir ~= 0 and player.onGround and sprite then sprite.play("run")
	elseif sprite then sprite.play("idle") end

	-- прыжок
	if GB.input.actionHit("jump", "cross") and player.onGround then
		player.vy = JUMPV
		GB.audio.sfx("jump")
	end

	P.move(player, dt, map, GRAV)

	-- падение в яму
	if player.y > map.ph + 40 then
		local spawn = map.spawn or { x = 32, y = 32 }
		player.x, player.y, player.vx, player.vy = spawn.x, spawn.y, 0, 0
		msg, mt = "ouch! respawned", 0
		GB.audio.sfx("clear")
	end

	-- монетки
	for _, e in ipairs(map.entities) do
		if e.kind == "coin" and not e.taken then
			if P.overlap(player.x, player.y, player.w, player.h, e.x, e.y, T, T) then
				e.taken = true
				got = got + 1
				GB.audio.sfx("coin")
			end
		end
	end

	-- финиш
	for _, e in ipairs(map.entities) do
		if e.kind == "flag" and not e.done then
			if P.overlap(player.x, player.y, player.w, player.h, e.x, e.y - 16, T, T * 2) then
				e.done = true
				msg, mt = ("LEVEL CLEAR! coins %d/%d"):format(got, #map.entities), 0
				GB.audio.sfx("clear")
			end
		end
	end

	if sprite then sprite.update(dt) end
	g.camFollow(cam, player.x + player.w / 2, player.y + player.h / 2, map.pw, map.ph)
end

function scene.draw()
	screen.clear(c.bg)
	map.draw(cam)

	-- сущности
	for _, e in ipairs(map.entities) do
		if e.kind == "coin" and not e.taken then
			local bob = math.floor(math.sin(t * 5 + e.x) * 2)
			g.wfillrect(cam, e.x + 5, e.y + 4 + bob, 6, 6, c.gold)
			g.wfillrect(cam, e.x + 6, e.y + 5 + bob, 4, 4, c.bg2)
		elseif e.kind == "flag" and not e.done then
			g.wfillrect(cam, e.x + 6, e.y - 8, 3, 24, c.gray)
			g.wfillrect(cam, e.x + 9, e.y - 8, 12, 8, c.gold)
		end
	end

	-- игрок
	if sprite and sprite.img then
		sprite.draw(cam, player.x - 2, player.y - 2)
	else
		g.wfillrect(cam, player.x, player.y, player.w, player.h, c.player)
	end

	-- HUD
	g.text(6, 4, ("coins %d/%d"):format(got, #map.entities), 0.7, c.gold)
	g.text(6, 18, ("fps %d  |  O: menu  |  SELECT: debug"):format(screen.fps() or 0), 0.55, c.gray)
	if msg then
		g.text(g.W / 2, 100, msg, 0.9, c.accent, nil, __ACENTER or 1)
	end
end

GB.scenes.register("play2d", scene)
