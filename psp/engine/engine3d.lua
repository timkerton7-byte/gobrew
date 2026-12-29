----------------------------------------------------------------------
-- GOBREW :: engine/engine3d.lua
-- Обёртка над 3D-движком OneLua (amg / model3d / cam3d / texture3d).
-- После g3d.begin() ВСЕ 2D-вызовы движок заворачивает в amg.mode2d(1),
-- поэтому обычные сцены и отладочный оверлей продолжают работать.
--
-- Кадр 3D-сцены:
--   g3d.frameStart()            -- amg.begin()
--   ... model3d.render(...) ...
--   g3d.hudStart()  -- дальше 2D (HUD)
--   ... screen.print(...) ...
--   g3d.hudEnd()
--   g3d.frameEnd()              -- amg.update() (2D добьёт screen.flip в loop)
--
-- g3d.finish() в scene.exit возвращает движок в чистый 2D.
----------------------------------------------------------------------

local D = {}

D.active = false

local function has(mod)
	return type(mod) == "table"
end

-- Инициализация 3D-мира
function D.begin(opts)
	if D.active then return true end
	opts = opts or {}
	local ok, err = pcall(amg.init)
	if not ok then
		GB.log("g3d init FAIL: " .. tostring(err))
		return false
	end
	-- качество текстур (32bit), если константа доступна
	if has(amg.quality) then pcall(amg.quality, __8888) end
	-- FOV: 3D-игры обычно 35..75
	pcall(amg.perspective, opts.fov or 70)
	-- свет по умолчанию: направленный сверху
	if opts.light ~= false then
		pcall(amg.light, 1, 1)
		if __DIRECTIONAL then
			pcall(amg.typelight, 1, __DIRECTIONAL)
		end
		pcall(amg.poslight, 1, { 2, 4, 1 })
		if __WHITE and amg.colorlight then
			pcall(amg.colorlight, 1, __WHITE, color.new(40, 40, 60), __WHITE)
		end
	end
	if opts.fog then
		pcall(amg.fog, opts.fog[1], opts.fog[2], opts.fog[3])
	end
	D.active = true
	GB.in3d = true
	GB.log("g3d ON")
	return true
end

function D.finish()
	if not D.active then return end
	pcall(amg.finish)
	D.active = false
	GB.in3d = false
	GB.log("g3d OFF")
end

function D.frameStart() pcall(amg.begin) end

function D.hudStart() pcall(amg.mode2d, 1) end
function D.hudEnd()   pcall(amg.mode2d, 0) end

function D.frameEnd() pcall(amg.update) end

-- Рендер-стиль по имени: "triangles" | "lines" | "points"
function D.renderstyle(name)
	if not D.active then return end
	local consts = { triangles = __TRIANGLES, lines = __LINES, points = __POINTS }
	local c = consts[name or "triangles"]
	if c then pcall(amg.renderstyle, c) end
end

-- Загрузка OBJ (путь относительный)
function D.loadobj(rel)
	local ok, m = pcall(model3d.load, GB.join(rel))
	if ok and m then return m end
	GB.log("loadobj FAIL " .. tostring(rel))
	return nil
end

-- Камера: орбита вокруг точки
function D.orbitCam(cam, angle, dist, height, target)
	local x = math.cos(angle) * dist
	local z = math.sin(angle) * dist
	pcall(cam3d.position, cam, { x, height or 2, z })
	target = target or { 0, 0.5, 0 }
	pcall(cam3d.eye, cam, target)
	pcall(cam3d.up, cam, { 0, 1, 0 })
	pcall(cam3d.set, cam)
end

function D.newcam()
	local ok, c = pcall(cam3d.new)
	return ok and c or nil
end

return D
