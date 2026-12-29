----------------------------------------------------------------------
-- GOBREW :: engine/input.lua
-- Ввод: нормализованные состояния кнопок + аналоговый стик.
-- buttons.read() вызывается ТОЛЬКО здесь (один раз за кадр, из loop).
--
-- API:
--   GB.input.update()                 -- вызывается движком
--   GB.input.down("cross")            -- зажата
--   GB.input.hit("cross")             -- нажата в этом кадре
--   GB.input.up("cross")              -- отпущена в этом кадре
--   GB.input.axis()                   -- ax, ay  (-1..1, с мёртвой зоной)
--   GB.input.axisRaw()                -- -128..127 без обработки
--   GB.input.any()                    -- нажата хоть какая-то кнопка
----------------------------------------------------------------------

local I = {}

I._list = {
	"select","start","up","down","left","right","l","r",
	"triangle","circle","cross","square",
}
I._held     = {}
I._pressed  = {}
I._released = {}
I._prev     = {}
I._ax, I._ay = 0, 0
I._deadzone  = 0.25

function I.init()
	for _, b in ipairs(I._list) do
		I._held[b], I._pressed[b], I._released[b], I._prev[b] = false, false, false, false
	end
	return I
end

function I.update()
	buttons.read()
	for _, b in ipairs(I._list) do
		I._prev[b]    = I._held[b]
		I._held[b]    = (buttons[b] == true)
		I._pressed[b]  = I._held[b] and not I._prev[b]
		I._released[b] = (not I._held[b]) and I._prev[b]
	end
	I._ax = (buttons.analogx or 0) / 128
	I._ay = (buttons.analogy or 0) / 128
	-- мёртвая зона
	if math.abs(I._ax) < I._deadzone then I._ax = 0 end
	if math.abs(I._ay) < I._deadzone then I._ay = 0 end
end

function I.down(b)   return I._held[b]     == true end
function I.hit(b)    return I._pressed[b]  == true end
function I.up(b)     return I._released[b] == true end
function I.axisRaw() return buttons.analogx or 0, buttons.analogy or 0 end
function I.axis()    return I._ax, I._ay end

function I.any()
	for _, b in ipairs(I._list) do
		if I._pressed[b] then return true end
	end
	return false
end

-- Удобные составные действия (по конфигу)
function I.actionDown(name, fallback)
	local map = (GB and GB.config and GB.config.input) or {}
	return I.down(map[name] or fallback or name)
end
function I.actionHit(name, fallback)
	local map = (GB and GB.config and GB.config.input) or {}
	return I.hit(map[name] or fallback or name)
end

return I
