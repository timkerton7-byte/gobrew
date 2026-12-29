----------------------------------------------------------------------
-- GOBREW :: main.lua  (точка входа на PSP, запускается OneLua v4)
-- Порядок: ядро -> конфиг -> модули -> мост -> сцены -> цикл.
-- Все game/*.lua подхватываются автоматически (сцены регистрируют себя).
----------------------------------------------------------------------

local root = files.cdir()
if string.sub(root, -1) ~= "/" then root = root .. "/" end

-- 1) Ядро -> глобальный GB
GB = dofile(root .. "engine/core.lua")
GB.init(root)

-- 2) Конфиг
GB.config = dofile(root .. "config.lua")
pcall(os.cpu, GB.config.cpu or 333)
color.loadpalette()

-- 3) Модули движка
GB.input   = dofile(root .. "engine/input.lua").init()
GB.gfx     = dofile(root .. "engine/gfx.lua").init()
GB.assets  = dofile(root .. "engine/assets.lua").init()
GB.audio   = dofile(root .. "engine/audio.lua").init()
GB.tilemap = dofile(root .. "engine/tilemap.lua")
GB.sprite  = dofile(root .. "engine/sprite.lua")
GB.physics = dofile(root .. "engine/physics2d.lua")
GB.scenes  = dofile(root .. "engine/scenes.lua").init()
GB.g3d     = dofile(root .. "engine/engine3d.lua")
GB.loop    = dofile(root .. "engine/loop.lua")

-- 4) Мост агентов (MCP -> gobrew_bridge.py -> WiFi -> сюда)
GB.bridge = dofile(root .. "bridge/agent.lua")
GB.bridge.start()

-- 5) Сцены игры: все файлы game/*.lua грузятся автоматически
local ok, list = pcall(files.listfiles, root .. "game")
if ok and type(list) == "table" then
	for _, it in ipairs(list) do
		if string.lower(tostring(it.ext or "")) == "lua" then
			GB.log("load game: " .. tostring(it.name))
			dofile(tostring(it.path))
		end
	end
else
	GB.log("game/ folder not found, booting bare engine")
end

-- 6) Старт
GB.scenes.switch(GB.config.start_scene or "menu")
GB.log(("ready: %s v%s | scene=%s"):format(GB.name, GB.version, GB.scenes.name()))
GB.loop.start()
