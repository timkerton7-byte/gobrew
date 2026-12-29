----------------------------------------------------------------------
-- GOBREW :: engine/assets.lua
-- Кэш ассетов: картинки, спрайты, звуки, тайлсеты.
-- Все пути — относительные корня приложения ("assets/...").
----------------------------------------------------------------------

local A = {}

A.images = {}
A.sounds = {}
A.sprites = {}

function A.image(rel)
	if A.images[rel] ~= nil then return A.images[rel] end
	local img = nil
	if GB.exists(rel) then
		local ok, res = pcall(image.load, GB.join(rel))
		if ok then img = res end
	end
	if not img then GB.log("asset image MISS " .. tostring(rel)) end
	A.images[rel] = img
	return img
end

-- Спрайт: image.load(path, fw, fh) — сетка кадров
function A.sprite(rel, fw, fh)
	local key = rel .. "#" .. tostring(fw) .. "x" .. tostring(fh)
	if A.sprites[key] ~= nil then return A.sprites[key] end
	local img = nil
	if GB.exists(rel) then
		local ok, res = pcall(image.load, GB.join(rel), fw, fh)
		if ok then img = res end
	end
	if not img then GB.log("asset sprite MISS " .. tostring(rel)) end
	A.sprites[key] = img
	return img
end

function A.sound(rel)
	if A.sounds[rel] ~= nil then return A.sounds[rel] end
	local snd = nil
	if GB.exists(rel) then
		local ok, res = pcall(sound.load, GB.join(rel))
		if ok then snd = res end
	end
	A.sounds[rel] = snd
	return snd
end

-- Выгрузить всё (при переходе между большими сценами)
function A.flush()
	for _, s in pairs(A.sounds) do pcall(sound.stop, s) end
	A.images, A.sounds, A.sprites = {}, {}, {}
	collectgarbage("collect")
	GB.log("assets flushed")
end

return A
