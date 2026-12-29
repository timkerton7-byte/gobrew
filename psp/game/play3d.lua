----------------------------------------------------------------------
-- GOBREW :: game/play3d.lua
-- Демо: 3D-сцена на amg (нативный 3D OneLua). Крутящийся куб на полу,
-- орбитальная камера на стике, переключение рендер-стиля.
-- Нужен assets/models/cube.obj (в комплекте).
----------------------------------------------------------------------

local g = GB.gfx
local c = g.colors
local D = GB.g3d

local scene = {}
local model, floor, cam, t, styleIdx
local styles = { "triangles", "lines", "points" }

function scene.enter()
	if not D.begin() then
		GB.log("3D unavailable -> back to menu")
		GB.scenes.switch("menu")
		return
	end
	model = D.loadobj("assets/models/cube.obj")
	floor = D.loadobj("assets/models/cube.obj")
	if floor then
		pcall(model3d.scaling, floor, 1, { 12, 0.15, 12 })
		pcall(model3d.position, floor, 1, { 0, -1.7, 0 })
	end
	cam = D.newcam()
	t, styleIdx = 0, 1
	GB.audio.music("loop", "wav")
	GB.log("play3d entered")
end

function scene.exit()
	GB.audio.stopAll()
	D.finish()
end

function scene.update(dt)
	t = t + dt
	-- назад в меню
	if GB.input.hit("circle") then
		GB.scenes.switch("menu")
		return
	end
	-- стиль рендера
	if GB.input.hit("square") then
		styleIdx = styleIdx % #styles + 1
		GB.audio.sfx("coin")
	end
	-- вращение куба
	if model then
		pcall(model3d.rotation, model, 1, { t * 50, t * 35, t * 12 })
	end
	-- орбита камеры: стик X крутит, стик Y высота
	local ax, ay = GB.input.axis()
	local ang = t * 0.5 + ax * 2
	local h = 2 - ay * 1.5
	D.orbitCam(cam, ang, 5, h, { 0, 0.2, 0 })
end

function scene.draw()
	D.frameStart()
	D.renderstyle(styles[styleIdx])
	if floor then pcall(model3d.render, floor, 2) end  -- 2 = ALL faces
	if model then pcall(model3d.render, model, 2) end

	-- HUD (2D поверх 3D)
	D.hudStart()
	draw.gradrect(0, 0, g.W, 26, c.dark, c.dark, 0)
	g.text(8, 6, "3D DEMO - amg engine", 0.7, c.accent)
	g.text(g.W - 8, 6, ("style: %s"):format(styles[styleIdx]), 0.7, c.gold, nil, __ARIGHT or 3)
	g.text(8, g.H - 16, "analog: orbit | SQUARE: style | O: menu | SELECT: debug", 0.55, c.white)
	g.text(8, g.H - 28, ("fps %d"):format(screen.fps() or 0), 0.55, c.gray)
	D.hudEnd()

	D.frameEnd()
end

GB.scenes.register("play3d", scene)
