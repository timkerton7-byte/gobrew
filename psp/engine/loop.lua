----------------------------------------------------------------------
-- GOBREW :: engine/loop.lua
-- Главный цикл: ввод -> update -> draw -> мост агента -> flip.
-- Плюс аварийный режим: при фатальной ошибке игра остаётся на связи,
-- агент может залить фикс и отправить RELOAD (os.restart).
----------------------------------------------------------------------

local L = {}
L.running = false
L.showdebug = false
L.frames = 0

function L.debugOverlay()
	local g = GB.gfx
	local in3d = (GB.in3d == true)
	if in3d then GB.g3d.hudStart() end
	draw.fillrect(0, 0, 190, 60, g.colors.dark)
	g.text(6, 4,  ("fps %d | scene %s"):format(screen.fps() or 0, GB.scenes.name()), 0.6, g.colors.accent)
	g.text(6, 18, ("ram %dK free | cpu %d"):format(math.floor((os.ram() or 0) / 1024), os.cpu() or 0), 0.6)
	g.text(6, 32, ("frame %d | 3d %s | bridge %s"):format(L.frames, tostring(GB.in3d), GB.bridge.status()), 0.6, g.colors.gray)
	if in3d then GB.g3d.hudEnd() end
end

function L.run()
	local last = timer.time()
	L.running = true
	while L.running do
		local now = timer.time()
		local dt = (now - last) / 1000
		last = now
		if dt > 0.05 then dt = 0.05 end   -- кламп после лагов/сна

		GB.input.update()
		L.frames = L.frames + 1

		-- глобальные хоткеи
		if GB.input.hit("select") then
			L.showdebug = not L.showdebug
		end

		GB.scenes.update(dt)
		GB.scenes.draw()
		if L.showdebug or (GB.config and GB.config.debug_overlay) then
			L.debugOverlay()
		end

		GB.bridge.poll()        -- одна команда агента за кадр
		screen.flip()

		if GB.input.hit("start") and GB.input.down("l") and GB.input.down("r") then
			L.running = false   -- L+R+Start = выход (аварийный люк)
		end
	end
end

-- Точка старта: гоняем цикл под xpcall, при ошибке включаем recovery
function L.start()
	local handler = tostring
	if debug and debug.traceback then handler = debug.traceback end
	local ok, err = xpcall(L.run, handler)
	if not ok then
		GB.log("FATAL: " .. tostring(err))
		L.recovery(tostring(err))
	end
end

-- Аварийный цикл: экран ошибки + мост жив (PUSH фикса + RELOAD)
function L.recovery(err)
	local g = GB.gfx
	GB.log("entering recovery mode")
	while true do
		GB.input.update()
		screen.clear(color.new(30, 8, 10))
		g.text(10, 6, "GOBREW :: CRASH", 1, g.colors.danger)
		g.text(10, 26, tostring(err), 0.55, g.colors.white)
		-- хвост лога
		local lines = {}
		for line in string.gmatch(GB.logtail(12), "([^\n]+)") do
			table.insert(lines, line)
		end
		for i = 1, math.min(#lines, 12) do
			g.text(10, 48 + i * 13, lines[i], 0.5, g.colors.gray)
		end
		g.text(10, 230, "agent: PUSH fix -> RELOAD   |   SELECT = exit", 0.6, g.colors.gold)
		GB.bridge.poll(true)    -- recovery-режим: приоритет мосту
		screen.flip()
		if GB.input.hit("select") then
			os.exit()
		end
	end
end

return L
