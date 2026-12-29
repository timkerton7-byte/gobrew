----------------------------------------------------------------------
-- GOBREW :: bridge/agent.lua
-- Мост для ИИ-агентов: PSP слушает TCP-порт, PC-стор (MCP-сервер)
-- подключается one-shot: одна команда = одно соединение.
-- Обрабатывается МАКСИМУМ одна команда за кадр -> игра не фризится.
--
-- Протокол (ASCII-заголовок '\n', дальше опциональный payload):
--   PING                    -> OK <status-line>
--   LOGS [n]                -> OK <log tail>
--   EVAL <len>\n<code>      -> RET <len>\n<result>
--   PUSH <path> <len>\n<>   -> OK <path> <bytes>
--   PULL <path>             -> OK <len>\n<bytes> | ERR ...
--   LIST <dir>              -> OK <listing>
--   SHOT                    -> OK <len>\n<png bytes>
--   RELOAD                  -> OK restarting (потом os.restart())
--   EXIT                    -> OK bye
-- Ошибки: ERR <message>
--
-- Путь в PUSH/PULL — относительный корню приложения, '..' запрещён.
----------------------------------------------------------------------

local B = {}

B.enabled = false
B.port = 7777
B.srv = nil
B.frames = 0
B.served = 0
B.lasterr = ""
B.ip = "-"
B.mode = "off"
B._pending_reload = false

function B.status()
	if not B.enabled then return "off" end
	if B.mode == "recovery" then return "recovery:" .. tostring(B.port) end
	if B.srv then return "listening:" .. tostring(B.port) .. " @" .. B.ip end
	return "starting"
end

----------------------------------------------------------------------
-- сеть
----------------------------------------------------------------------

local function ensureNet()
	if GB.isemu then return false end
	local ok, conn = pcall(wlan.isconnected)
	if ok and conn then
		local ok2, ip = pcall(wlan.getip)
		if ok2 and ip then B.ip = tostring(ip) end
		return true
	end
	-- пробуем первую сохранённую сеть (без диалога)
	pcall(wlan.connect, 1)
	return false
end

function B.start()
	local cfg = (GB.config and GB.config.bridge) or {}
	B.port = cfg.port or 7777
	B.enabled = cfg.enabled ~= false
	B.frames = 0
	if not B.enabled then B.mode = "off" return end
	if GB.isemu then
		GB.log("bridge: PPSSPP detected, wlan unavailable -> bridge off")
		B.enabled = false
		B.mode = "off"
		return
	end
	if not ensureNet() then
		GB.log("bridge: wlan not connected yet, will retry")
		return
	end
	if not B.srv then
		local ok, srv = pcall(socket.server, B.port)
		if ok and srv then
			B.srv = srv
			B.mode = "listening"
			GB.log("bridge: TCP server on port " .. tostring(B.port) .. " ip " .. B.ip)
		else
			B.lasterr = tostring(srv)
			GB.log("bridge: server FAIL " .. B.lasterr)
		end
	end
end

----------------------------------------------------------------------
-- приём данных
----------------------------------------------------------------------

-- Принять заголовок (до '\n', максимум 1024 байта)
local function recvline(cl)
	local buf = ""
	local idle = 0
	while string.find(buf, "\n", 1, true) == nil and #buf < 1024 do
		local data, n = socket.recv(cl, 256)
		if data and n and n > 0 then
			buf = buf .. string.sub(data, 1, n)
			idle = 0
		else
			-- nil или пусто: либо конец, либо странность — не зацикливаемся
			idle = idle + 1
			if idle > 30 then break end
			if data == nil and #buf == 0 then return nil end
		end
	end
	local pos = string.find(buf, "\n", 1, true)
	if not pos then return buf end
	return string.sub(buf, 1, pos - 1), string.sub(buf, pos + 1)
end

-- Принять ровно n байт payload (с учётом уже прочитанного)
local function recvn(cl, n, rest)
	rest = rest or ""
	local parts = { rest }
	local have = #rest
	local idle = 0
	while have < n do
		local data, got = socket.recv(cl, math.min(n - have, 4096))
		if data and got and got > 0 then
			table.insert(parts, string.sub(data, 1, got))
			have = have + got
			idle = 0
		else
			idle = idle + 1
			if idle > 60 then break end
		end
	end
	return table.concat(parts)
end

local function reply(cl, text)
	pcall(socket.send, cl, tostring(text) .. "\n")
end

local function replyData(cl, header, data)
	pcall(socket.send, cl, tostring(header) .. "\n")
	if data and #data > 0 then pcall(socket.send, cl, data) end
end

----------------------------------------------------------------------
-- обработка команд
----------------------------------------------------------------------

local function safePath(rel)
	local p = tostring(rel or "")
	p = string.gsub(p, "\\", "/")
	if string.find(p, "..", 1, true) then return nil end
	if string.sub(p, 1, 1) == "/" then p = string.sub(p, 2) end
	if p == "" then return nil end
	return p
end

local function doEval(code)
	local chunk, err = loadstring(code)
	if not chunk then return "compile error: " .. tostring(err) end
	local results = table.pack and table.pack(pcall(chunk)) or { pcall(chunk) }
	local out = {}
	for i = 2, #results do
		table.insert(out, GB.serialize(results[i], 3))
	end
	if not results[1] then
		return "runtime error: " .. tostring(out[1] ~= nil and out[1] or "?")
	end
	if #out == 0 then return "ok (nil)" end
	return table.concat(out, "  |  ")
end

local function doList(dir)
	local p = safePath(dir) or ""
	local full = GB.join(p)
	local items = {}
	local ok, list = pcall(files.list, full)
	if ok and type(list) == "table" then
		for _, it in ipairs(list) do
			table.insert(items, string.format("%s\t%s\t%s",
				tostring(it.name), it.directory and "dir" or tostring(it.size or 0),
				tostring(it.ext or "")))
		end
		return table.concat(items, "\n")
	end
	return "(empty or unreadable)"
end

function B.service(cl, recovery)
	local header, rest = recvline(cl)
	if not header or header == "" then return end
	local cmd, a, b2 = string.match(header, "^(%S+)%s*(%S*)%s*(%S*)")

	if cmd == "PING" then
		local st = ("gobrew %s v%s | scene=%s | fps=%d | ram=%dK | ip=%s | recovery=%s"):
			format(GB.name, GB.version, GB.scenes.name(), screen.fps() or 0,
				math.floor((os.ram() or 0) / 1024), B.ip, tostring(recovery))
		reply(cl, "OK " .. st)

	elseif cmd == "LOGS" then
		local n = tonumber(a) or 40
		local tail = GB.logtail(n)
		replyData(cl, "OK " .. #tail, tail)

	elseif cmd == "EVAL" then
		local len = tonumber(a) or 0
		local code = recvn(cl, len, rest)
		local res = doEval(code)
		replyData(cl, "RET " .. #res, res)

	elseif cmd == "PUSH" then
		-- PUSH <path> <len>
		local path, len = string.match(header, "^PUSH%s+(%S+)%s+(%d+)")
		len = tonumber(len) or 0
		local p = safePath(path)
		if not p then
			reply(cl, "ERR bad path")
			return
		end
		local data = recvn(cl, len, rest)
		if GB.writefile(p, data) then
			GB.log(("agent PUSH %s (%d bytes)"):format(p, #data))
			reply(cl, "OK saved " .. p .. " " .. tostring(#data))
		else
			reply(cl, "ERR write failed " .. p)
		end

	elseif cmd == "PULL" then
		local p = safePath(a)
		if not p then reply(cl, "ERR bad path") return end
		local data = GB.readfile(p)
		if data then
			replyData(cl, "OK " .. #data, data)
		else
			reply(cl, "ERR not found " .. p)
		end

	elseif cmd == "LIST" then
		local text = doList(a)
		replyData(cl, "OK " .. #text, text)

	elseif cmd == "SHOT" then
		local tmp = "tmp_shot.png"
		pcall(files.delete, GB.join(tmp))
		local ok = pcall(screen.shot, GB.join(tmp))
		local data = GB.readfile(tmp)
		if data then
			replyData(cl, "OK " .. #data, data)
		else
			reply(cl, "ERR screenshot failed")
		end

	elseif cmd == "RELOAD" then
		reply(cl, "OK restarting homebrew")
		B._pending_reload = true

	elseif cmd == "EXIT" then
		reply(cl, "OK bye")

	else
		reply(cl, "ERR unknown command: " .. tostring(cmd))
	end
end

----------------------------------------------------------------------
-- poll: вызывается из цикла (или из recovery)
----------------------------------------------------------------------

function B.poll(recovery)
	if not B.enabled then return end
	if B._pending_reload then
		B._pending_reload = false
		os.restart()
		return
	end
	B.frames = B.frames + 1

	if not B.srv then
		if B.frames % ((GB.config.bridge and GB.config.bridge.retry) or 120) == 0 then
			B.start()
		end
		return
	end

	-- максимум одно соединение за кадр
	local ok, cl = pcall(socket.accept, B.srv)
	if ok and cl then
		B.served = B.served + 1
		pcall(B.service, cl, recovery)
		pcall(socket.close, cl)
	elseif not ok then
		B.lasterr = tostring(cl)
	end
end

return B
