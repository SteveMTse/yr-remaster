--[[
   The interface in Chinese (engine patch 0144, D-423). The map's launch.settings starts the game with
   Player.Language=zh, so the interface's messages come from the Chinese files that mod.yaml names. Cases:
     ours       a message of the mod's own interface is Chinese, not its English
     upstream   a message of upstream's common interface is Chinese as well
     values     a message with a value fills it into its Chinese text
]]

-- UTF-8 writes every CJK character with a lead byte from 0xE3 to 0xED: English text has none.
local function IsChinese(text)
	for i = 1, #text do
		local byte = text:byte(i)
		if byte >= 0xE3 and byte <= 0xED then
			return true
		end
	end
	return false
end

local function ReportChinese(case, key, english, args)
	local text = UserInterface.GetFluentMessage(key, args)
	TestMap.Report(case, text ~= english and IsChinese(text), key .. " read " .. text)
	return text
end

WorldLoaded = function()
	TestMap.Start("chinese-interface", { "ours", "upstream", "values" })

	ReportChinese("ours", "label-language-dropdown", "Language:")
	ReportChinese("upstream", "notification-unknown-server-command", "Unknown server command: .",
		{ command = "" })

	local text = UserInterface.GetFluentMessage("notification-player-disconnected", { player = "Tester" })
	TestMap.Report("values", IsChinese(text) and text:find("Tester", 1, true) ~= nil,
		"notification-player-disconnected read " .. text)
end
