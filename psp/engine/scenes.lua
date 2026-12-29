----------------------------------------------------------------------
-- GOBREW :: engine/scenes.lua
-- Менеджер сцен/стейтов. Сцена = таблица:
--   { name=, enter(args), exit(), update(dt), draw() }
-- Стек для оверлеев (пауза поверх игры) + прямой свитч.
----------------------------------------------------------------------
-- API:
--   GB.scenes.register("menu", {...})
--   GB.scenes.switch("play2d", {level=1})
--   GB.scenes.push("pause") / GB.scenes.pop()
--   GB.scenes.name()  -> имя активной сцены
----------------------------------------------------------------------

local S = {}

S.registry = {}
S.stack = {}      -- стек оверлеев
S.current = nil   -- активная сцена

function S.init()
	return S
end

function S.register(name, scene)
	scene.name = name
	S.registry[name] = scene
end

local function activate(scene, args)
	if scene.enter then
		local ok, err = pcall(scene.enter, scene, args)
		if not ok then GB.log(("enter(%s) err: %s"):format(tostring(scene.name), tostring(err))) end
	end
end

local function deactivate(scene)
	if scene.exit then
		pcall(scene.exit, scene)
	end
end

function S.switch(name, args)
	local next = S.registry[name]
	if not next then
		GB.log("scene NOT FOUND: " .. tostring(name))
		return false
	end
	if S.current then deactivate(S.current) end
	S.stack = {}
	S.current = next
	activate(next, args)
	GB.log("scene -> " .. tostring(name))
	return true
end

-- Пуш оверлея поверх (пауза, диалог). update/draw идут с вершины стека.
function S.push(name, args)
	local scene = S.registry[name]
	if not scene then return false end
	table.insert(S.stack, scene)
	activate(scene, args)
	GB.log("scene push " .. tostring(name))
	return true
end

function S.pop()
	local scene = table.remove(S.stack)
	if scene then deactivate(scene) end
	return scene ~= nil
end

function S.active()
	return S.stack[#S.stack] or S.current
end

function S.name()
	local a = S.active()
	return a and a.name or "?"
end

function S.update(dt)
	local a = S.active()
	if a and a.update then pcall(a.update, a, dt) end
end

function S.draw()
	local a = S.active()
	if a and a.draw then pcall(a.draw, a) end
end

return S
