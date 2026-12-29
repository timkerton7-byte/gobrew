----------------------------------------------------------------------
-- GOBREW :: config.lua
-- Конфиг движка. Правится руками или агентом через MCP (psp_push).
----------------------------------------------------------------------

return {
	title       = "GOBREW",
	version     = "0.1.0",

	-- Разгон CPU (1..333). 333 = макс. производительность, выше жрёт батарею.
	cpu         = 333,

	-- Стартовая сцена (регистрируется в game/*.lua)
	start_scene = "menu",

	-- Мост для ИИ-агентов (MCP -> tools/gobrew_mcp.py -> WiFi -> PSP).
	-- enabled=true: движок слушает TCP-порт на PSP.
	-- Если игра фризится на старте (неожиданное поведение сокетов) —
	-- поставь enabled=false и скажи автору движка.
	bridge = {
		enabled = true,
		port    = 7777,
		-- сколько кадров ждать до повторной попытки поднять сеть/сервер
		retry   = 120,
	},

	debug_overlay = false, -- SELECT переключает оверлей в любой момент

	audio = {
		enabled = true,
		sfx_volume    = 80,   -- 0..100
		music_volume  = 60,
	},

	-- Управление (имена кнопок OneLua: cross, circle, square, triangle,
	-- up, down, left, right, l, r, start, select)
	input = {
		jump    = "cross",
		accept  = "cross",
		back    = "circle",
		pause   = "start",
		action  = "square",
	},
}
