----------------------------------------------------------------------
-- GOBREW :: engine/core.lua
-- Ядро движка: версии, лог, пути, файловый I/O, загрузка модулей,
-- сериализация для EVAL. Создаётся первым, кладётся в глобал GB.
-- Под OneLua v4 (PSP / PSP Go), Lua 5.1.
----------------------------------------------------------------------

local GB = {}

GB.name    = "GoBrew"
GB.version = "0.2.0"
GB.APP     = ""            -- корень приложения (со слэшем на конце)
GB.isemu   = false         -- true, если запущено в PPSSPP

-- Лог в памяти (кольцевой буфер). Агент читает через команду LOGS.
GB._log    = {}
GB._logmax = 200

function GB.init(approot)
	GB.APP = tostring(approot or "")
	if string.sub(GB.APP, -1) ~= "/" then GB.APP = GB.APP .. "/" end
	GB._log = {}
	local cfw = "?"
	pcall(function() cfw = tostring(os.cfw()) end)
	GB.isemu = (cfw == "PPSSPP")
	GB.log(("boot %s v%s | cfw=%s | root=%s"):format(GB.name, GB.version, cfw, GB.APP))
	return GB
end

-- Путь относительно корня приложения (запрещаем выход за корень)
function GB.join(rel)
	local p = tostring(rel or "")
	p = string.gsub(p, "\\", "/")
	while string.sub(p, 1, 3) == "../" do p = string.sub(p, 4) end
	if string.sub(p, 1, 1) == "/" then p = string.sub(p, 2) end
	return GB.APP .. p
end

function GB.exists(rel)
	local ok, res = pcall(files.exists, GB.join(rel))
	return ok and res == true
end

-- Чтение файла целиком (текст или байты). nil если нет/ошибка.
function GB.readfile(rel, mode)
	local path = GB.join(rel)
	local f = io.open(path, mode or "rb")
	if not f then return nil end
	local data = f:read("*a")
	f:close()
	return data
end

-- Запись файла (создаёт папки при необходимости). true/false
function GB.writefile(rel, data)
	local path = GB.join(rel)
	local dir = files.nopath and files.nopath(path) or path
	if dir and dir ~= "" and dir ~= path then
		pcall(files.mkdir, dir)
	end
	local f = io.open(path, "wb")
	if not f then
		GB.log("write FAIL " .. tostring(rel))
		return false
	end
	f:write(data)
	f:close()
	return true
end

-- Удаление файла (не папки) с проверкой
function GB.delfile(rel)
	local path = GB.join(rel)
	if files.exists(path) then
		pcall(files.delete, path)
		return true
	end
	return false
end

-- Лог: строка в буфер + консольный вывод отладки OneLua (безопасно)
function GB.log(msg)
	local line = os and os.getdate and ("[" .. tostring(os.getdate()) .. "] ") or ""
	line = line .. tostring(msg)
	table.insert(GB._log, line)
	if #GB._log > GB._logmax then table.remove(GB._log, 1) end
	pcall(function() print(line) end)
	return line
end

-- Последние n строк лога одной строкой
function GB.logtail(n)
	n = n or 30
	local t = {}
	local from = math.max(1, #GB._log - n + 1)
	for i = from, #GB._log do table.insert(t, GB._log[i]) end
	return table.concat(t, "\n")
end

-- Загрузка модуля через dofile с реестром (нужно для хот-релоада).
-- Файл должен возвращать таблицу.
GB._mods = {}
function GB.loadmodule(rel)
	local path = GB.join(rel)
	local chunk, err = loadfile(path)
	if not chunk then
		GB.log("loadmodule FAIL " .. tostring(rel) .. ": " .. tostring(err))
		return nil, err
	end
	local ok, mod = pcall(chunk)
	if not ok or type(mod) ~= "table" then
		GB.log("loadmodule RUN FAIL " .. tostring(rel) .. ": " .. tostring(mod))
		return nil, mod
	end
	GB._mods[rel] = mod
	return mod
end

-- Горячая перезагрузка одного модуля (без перезапуска хоумбрю)
function GB.reloadmodule(rel)
	GB._mods[rel] = nil
	return GB.loadmodule(rel)
end

-- Сериализация значения в строку (для EVAL и отладки). depth по умолчанию 3.
function GB.serialize(v, depth, seen)
	depth = depth or 3
	seen = seen or {}
	local t = type(v)
	if t == "string" then
		return string.format("%q", v)
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "number" then
		return tostring(v)
	elseif t == "table" then
		if seen[v] or depth <= 0 then return "{...}" end
		seen[v] = true
		local parts, n = {}, 0
		for k, val in pairs(v) do
			n = n + 1
			if n > 40 then table.insert(parts, "...") break end
			local key
			if type(k) == "string" and string.match(k, "^[%a_][%w_]*$") then
				key = k
			else
				key = "[" .. GB.serialize(k, 1, {}) .. "]"
			end
			table.insert(parts, key .. " = " .. GB.serialize(val, depth - 1, seen))
		end
		return "{" .. table.concat(parts, ", ") .. "}"
	end
	return tostring(v)
end

-- Безопасный вызов с логом ошибки
function GB.safe(fn, ...)
	local ok, a, b = pcall(fn, ...)
	if not ok then GB.log("safe() " .. tostring(a)) end
	return ok, a, b
end

return GB
