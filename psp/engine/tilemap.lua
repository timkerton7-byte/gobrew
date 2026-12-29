----------------------------------------------------------------------
-- GOBREW :: engine/tilemap.lua
-- Тайловые карты. Обёртка над нативным map OneLua + свой рендер-фоллбек
-- (если map.new не принял формат данных) + коллизии по сетке.
--
-- Определение карты (def):
--   tile    = 16,                       -- размер тайла
--   rows    = { "1100", "1oo1", ... },  -- строки символов ИЛИ вложенные числа
--   solid   = { ["1"]=true, ["2"]=true, ["3"]=true }, -- какие тайлы твёрдые
--   tileset = "assets/tiles.png",       -- PNG (или nil -> процедурная заглушка)
--
-- Символы-сущности ('o' монетка, 'F' финиш, 'P' спавн) вынимаются из сетки
-- и возвращаются в self.entities = { {kind="coin", x=, y=}, ... }.
----------------------------------------------------------------------

local T = {}
T._id = 0

-- Преобразовать def.rows в числовую сетку + список сущностей
function T._parse(def)
	local tile = def.tile or 16
	local grid, entities = {}, {}
	local function charToId(ch)
		if ch == "." or ch == " " or ch == "0" then return 0 end
		-- цифры — id тайла сами по себе
		if tonumber(ch) then return tonumber(ch) end
		-- буквы — сущности (в сетку не попадают)
		if ch == "o" then return nil, "coin" end
		if ch == "F" then return nil, "flag" end
		if ch == "P" then return nil, "spawn" end
		return nil
	end
	local spawn
	for r = 1, #def.rows do
		local row = def.rows[r]
		grid[r] = {}
		if type(row) == "table" then
			for c = 1, #row do grid[r][c] = tonumber(row[c]) or 0 end
		else
			for c = 1, #row do
				local ch = string.sub(row, c, c)
				local id, ent = charToId(ch)
				if ent then
					local ex, ey = (c - 1) * tile, (r - 1) * tile
					if ent == "spawn" then
						spawn = { x = ex, y = ey }
					else
						table.insert(entities, { kind = ent, x = ex, y = ey })
					end
					id = 0
				end
				grid[r][c] = id or 0
			end
		end
	end
	return grid, entities, spawn
end

function T.load(def)
	local tile = def.tile or 16
	local grid, entities, spawn = T._parse(def)
	local w = 0
	for r = 1, #grid do if #grid[r] > w then w = #grid[r] end end
	-- выровнять строки по ширине
	for r = 1, #grid do
		for c = #grid[r] + 1, w do grid[r][c] = 0 end
	end

	-- тайлсет: файл или процедурная заглушка
	local ts = nil
	if def.tileset and GB.exists(def.tileset) then
		ts = GB.assets.image(def.tileset)
	end
	if not ts then
		ts = GB.gfx.placeholderTileset(tile)
		GB.log("tilemap: using placeholder tileset")
	end

	local self = {
		tile = tile, grid = grid, entities = entities, spawn = spawn,
		cols = w, rows = #grid,
		pw = w * tile, ph = #grid * tile,
		solid = def.solid or {},
		_solidids = {},
		tileset = ts,
	}

	-- карта id->solid: цифры из def.solid
	for ch, is in pairs(self.solid) do
		if is and tonumber(ch) then self._solidids[tonumber(ch)] = true end
	end

	-- нативная карта OneLua (если получится)
	self.native = nil
	if ts then
		pcall(function()
			self.native = map.new(ts, grid, tile, tile)
			if self.native and map.sizex(self.native) < 1 then
				self.native = nil  -- формат не принят
			end
		end)
		if self.native then GB.log("tilemap: native map ok") end
	end

	---------------------------------------------------------------
	function self.solidTile(tx, ty)
		if tx < 1 or tx > self.cols then return true end  -- стены по бокам
		if ty > self.rows then return true end            -- пол снизу
		if ty < 1 then return false end                   -- сверху открыто
		local id = self.grid[ty][tx]
		return self._solidids[id] == true
	end

	function self.solidAt(px, py)
		return self.solidTile(math.floor(px / self.tile) + 1,
			math.floor(py / self.tile) + 1)
	end

	function self.draw(cam)
		local g = GB.gfx
		if self.native then
			map.blit(self.native, g.wx(cam, 0), g.wy(cam, 0))
		else
			self._drawManual(cam)
		end
	end

	-- Ручной рендер через blit подрегионов тайлсета
	function self._drawManual(cam)
		local g = GB.gfx
		local t = self.tile
		local ts = self.tileset
		local x0 = math.max(1, math.floor(cam.x / t))
		local y0 = math.max(1, math.floor(cam.y / t))
		local x1 = math.min(self.cols, math.ceil((cam.x + g.W) / t) + 1)
		local y1 = math.min(self.rows, math.ceil((cam.y + g.H) / t) + 1)
		for r = y0, y1 do
			for c = x0, x1 do
				local id = self.grid[r][c]
				if id and id > 0 then
					image.blit(ts, g.wx(cam, (c-1)*t), g.wy(cam, (r-1)*t),
						(id-1)*t, 0, t, t)
				end
			end
		end
	end

	return self
end

return T
