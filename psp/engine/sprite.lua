----------------------------------------------------------------------
-- GOBREW :: engine/sprite.lua
-- Анимированные спрайты поверх image.load(path, fw, fh) + blitsprite.
--
--   local spr = GB.sprite.load("assets/player.png", 16, 16, {
--     idle = { frames = {1},      fps = 2, loop = true  },
--     run  = { frames = {1,2,3},  fps = 10, loop = true },
--   })
--   spr:play("run"); spr:update(dt); spr:draw(cam, x, y)
----------------------------------------------------------------------

local SP = {}

-- Общий конструктор объекта-спрайта (используется load и fromImage)
function SP._new(img, fw, fh, anims)
	local self = {
		img = img, fw = fw, fh = fh,
		anims = anims or {},
		cur = nil, t = 0, idx = 1, frame = 1, finished = false,
	}

	local function framesOf(name)
		local a = self.anims[name]
		return a and a.frames or { 1 }
	end

	function self.play(name, restart)
		if self.cur == name and not restart then return end
		self.cur = name
		self.t = 0
		self.idx = 1
		self.finished = false
	end

	function self.update(dt)
		if not self.cur or not self.img then return end
		local a = self.anims[self.cur]
		if not a then return end
		local frames = a.frames or { 1 }
		self.t = self.t + dt
		local step = 1 / math.max(0.01, a.fps or 8)
		while self.t >= step do
			self.t = self.t - step
			self.idx = self.idx + 1
			if self.idx > #frames then
				if a.loop == false then
					self.idx = #frames
					self.finished = true
				else
					self.idx = 1
				end
			end
		end
		self.frame = frames[self.idx] or 1
	end

	function self.draw(cam, x, y, alpha)
		if not self.img then return end
		local g = GB.gfx
		if alpha then
			image.blitsprite(self.img, g.wx(cam, x), g.wy(cam, y), self.frame, alpha)
		else
			image.blitsprite(self.img, g.wx(cam, x), g.wy(cam, y), self.frame)
		end
	end

	function self.w() return self.fw end
	function self.h() return self.fh end

	-- дефолтная анимация
	self.play(next(anims or {}) or "idle")
	return self
end

-- Спрайт из готового IMAGE (например, процедурная заглушка)
function SP.fromImage(img, fw, fh, anims)
	return SP._new(img, fw, fh, anims)
end

-- Спрайт из файла (сетка кадров fw x fh)
function SP.load(rel, fw, fh, anims)
	local img = GB.assets.sprite(rel, fw, fh)
	return SP._new(img, fw, fh, anims)
end

return SP
