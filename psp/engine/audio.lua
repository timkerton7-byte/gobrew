----------------------------------------------------------------------
-- GOBREW :: engine/audio.lua
-- Звук: sfx по имени + музыка. Всё в pcall — отсутствие файлов
-- или проблемный канал не роняют игру.
-- Форматы OneLua: wav, mp3, s3m, bgm.
----------------------------------------------------------------------

local S = {}

S.enabled = true
S._music  = nil
S._chan   = 1

function S.init()
	local cfg = (GB and GB.config and GB.config.audio) or {}
	S.enabled = cfg.enabled ~= false
	return S
end

local function vol(snd, percent)
	local cfg = (GB and GB.config and GB.config.audio) or {}
	pcall(sound.vol, snd, percent or cfg.sfx_volume or 80)
end

-- Короткий эффект: assets/sfx/<name>.wav
function S.sfx(name)
	if not S.enabled then return end
	local rel = "assets/sfx/" .. tostring(name) .. ".wav"
	local snd = GB.assets.sound(rel)
	if not snd then return end
	S._chan = (S._chan % 6) + 1   -- каналы 1..6 для эффектов
	pcall(sound.play, snd, S._chan)
	vol(snd)
end

-- Музыка: assets/music/<name>.<ext>, зацикливается
function S.music(name, ext)
	if not S.enabled then return end
	S.stopMusic()
	local rel = "assets/music/" .. tostring(name) .. "." .. (ext or "wav")
	local snd = GB.assets.sound(rel)
	if not snd then return end
	pcall(sound.loop, snd)
	pcall(sound.play, snd, 7)
	vol(snd, (GB.config.audio.music_volume or 60))
	S._music = snd
	GB.log("music ON " .. rel)
end

function S.stopMusic()
	if S._music then
		pcall(sound.stop, S._music)
		S._music = nil
	end
end

-- Вызывается при смене сцены
function S.stopAll()
	S.stopMusic()
end

return S
