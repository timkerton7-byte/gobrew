----------------------------------------------------------------------
-- GOBREW :: engine/physics2d.lua
-- Простая AABB-физика для платформеров: гравитация, движение по осям
-- с развязкой коллизий по сетке тайлов (world.solidAt).
----------------------------------------------------------------------

local P = {}

function P.body(x, y, w, h, opts)
	local b = {
		x = x, y = y, w = w, h = h,
		vx = 0, vy = 0,
		onGround = false,
		maxvx = (opts and opts.maxvx) or 140,
		maxvy = (opts and opts.maxvy) or 320,
	}
	return b
end

local function solidPx(world, px, py)
	if world.solidAt then return world.solidAt(px, py) end
	return false
end

-- Проверить, пересекает ли прямоугольник тела твёрдое, стоя в (x,y)
local function collides(world, x, y, w, h)
	local step = 6
	for px = x, x + w - 1, step do
		if solidPx(world, px, y) or solidPx(world, px, y + h - 1) then return true end
	end
	if solidPx(world, x + w - 1, y) or solidPx(world, x + w - 1, y + h - 1) then return true end
	for py = y, y + h - 1, step do
		if solidPx(world, x, py) or solidPx(world, x + w - 1, py) then return true end
	end
	if solidPx(world, x, y + h - 1) or solidPx(world, x, y) then return true end
	return false
end

-- Двигать тело на dt с учётом мира. world: { solidAt(px,py) -> bool }
function P.move(b, dt, world, gravity)
	b.onGround = false
	if gravity then b.vy = b.vy + gravity * dt end
	if b.vy > b.maxvy then b.vy = b.maxvy end

	local dx = b.vx * dt
	local dy = b.vy * dt

	-- X
	if dx ~= 0 then
		local nx = b.x + dx
		if not collides(world, nx, b.y, b.w, b.h) then
			b.x = nx
		else
			-- подвинуть вплотную
			local dir = dx > 0 and 1 or -1
			while not collides(world, b.x + dir, b.y, b.w, b.h) do
				b.x = b.x + dir
			end
			b.vx = 0
		end
	end

	-- Y
	if dy ~= 0 then
		local ny = b.y + dy
		if not collides(world, b.x, ny, b.w, b.h) then
			b.y = ny
		else
			local dir = dy > 0 and 1 or -1
			while not collides(world, b.x, b.y + dir, b.w, b.h) do
				b.y = b.y + dir
			end
			if dy > 0 then b.onGround = true end
			b.vy = 0
		end
	end
end

-- Пересечение двух AABB (тело против точки-прямоугольника)
function P.overlap(ax, ay, aw, ah, bx, by, bw, bh)
	return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah
end

return P
