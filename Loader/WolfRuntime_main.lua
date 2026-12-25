-- WolfRuntime 2.4 — Copyright (c) 2026 Minekcio (Wolf Mod Ecosystem)
-- Native text is mounted with WolfMedia at startup.
-- Set liveTextFallback=true in runtime_rules.lua before launch for dynamic UI.
-- F8/F9 affect runtime changes only. Native changes require rebuild and restart.
local ModDir = "ue4ss/Mods/WolfRuntime/"
local MoviesRoot = ModDir .. "Movies/"
local TexturesRoot = ModDir .. "Textures/"
local AudioRoot = ModDir .. "Audio/"

local Enabled = true
local GameTickCounter = 0

local LoadedTextures = {}
local SwappedMovies = {}
local LoggedAssets = {}
local LoggedTexts = {}
local PendingLogTexts = {}

local OriginalTexts = {}
local AppliedTexts = {}
local LastSeenText = {}
local LastSeenCount = 0
local DefaultSkip = {}
local DefaultSkipCount = 0
local PendingPostFix = {}

local TextResultCache = {}
local TextResultCacheCount = 0

local AbsMoviesRoot = nil
local SuppressTextHook = false
local InstalledHooks = {}
local HasOverrides = false
local HasMovieFiles = nil

local TextOverrides = {
    exact = {},
    rules = {},
}
local CompiledRules = {}

local Rules = {
    tickMs = 350,
    scanIntervalMs = 2100,
    toggleKey = "F8",
    reloadKey = "F9",
    rescanKey = "F11",
    logDiscoveredAssets = false,
    barOwnerPatterns = { "SearchMode_Fam.*LookPlayerCamera", "SearchMode.*LookPlayerCamera", "BP_Bar.*Fam" },
    barComponentPatterns = { "Plane", "Sprite" },
    barParamNames = { "Texture", "BaseTexture", "Texture00" },
    gameOwnerPatterns = { "BP_BT0000", "BP_BT", "BP_Table.*Fam" },
    gameComponentPatterns = { "PlaneMovie", "MoviePlane", "VideoPlane" },
    gameMaterialPatterns = { "MI_Fam_Movie", "MI_Movie" },
    gameParamNames = { "Texture00", "MovieTexture", "Texture" },
}

local Manifest = {
    gameMode = "idle",
    hideFlipbooks = true,
    textures = {},
    audio = {},
}

local function Log(msg)
    print("[WolfRuntime] " .. tostring(msg) .. "\n")
end

local function FileExists(path)
    local f = io.open(path, "rb")
    if f then f:close() return true end
    return false
end

local function MatchAnyPattern(text, patterns)
    if not text or not patterns then return false end
    for i = 1, #patterns do
        local pat = patterns[i]
        if type(pat) == "string" and pat ~= "" then
            local ok, matched = pcall(string.find, text, pat)
            if ok and matched then return true end
        end
    end
    return false
end

local function RecordDiscovered(kind, value)
    if not Rules.logDiscoveredAssets or not value or value == "" then return end
    local key = kind .. ":" .. value
    if LoggedAssets[key] then return end
    LoggedAssets[key] = true
    local f = io.open(ModDir .. "discovered_assets.txt", "a")
    if f then
        f:write(key .. "\n")
        f:close()
    end
    if kind == "MOVIE" then
        local mf = io.open(ModDir .. "discovered_videos.txt", "a")
        if mf then
            mf:write(value .. "\n")
            mf:close()
        end
    end
end

local function QueueDiscoveredText(val)
    if not Rules.logDiscoveredAssets or not val or val == "" then return end
    local trimmed = val:gsub("^%s+", ""):gsub("%s+$", "")
    if trimmed == "" or #trimmed > 600 then return end
    if LoggedTexts[trimmed] then return end
    LoggedTexts[trimmed] = true
    PendingLogTexts[#PendingLogTexts + 1] = (trimmed:gsub("\r\n", "\n"):gsub("\n", "\\n"))
end

local function FlushDiscoveredTexts()
    if #PendingLogTexts == 0 then return end
    local f = io.open(ModDir .. "discovered_texts.txt", "a")
    if f then
        f:write(table.concat(PendingLogTexts, "\n") .. "\n")
        f:close()
    end
    PendingLogTexts = {}
end

local function EscapeLuaPattern(s)
    return (s:gsub("([%(%)%.%%%+%-%*%?%[%]%^%$])", "%%%1"))
end

local function EscapeLuaReplacement(s)
    return (s:gsub("%%", "%%%%"))
end

local Utf8FoldList = {
    { "ą", "Ą" }, { "ć", "Ć" }, { "ę", "Ę" }, { "ł", "Ł" }, { "ń", "Ń" },
    { "ó", "Ó" }, { "ś", "Ś" }, { "ź", "Ź" }, { "ż", "Ż" },
}

local function BuildInsensitivePattern(s)
    local out = {}
    local len = #s
    for i = 1, len do
        local ch = s:sub(i, i)
        if ch:match("%a") then
            out[#out + 1] = "[" .. ch:lower() .. ch:upper() .. "]"
        else
            out[#out + 1] = EscapeLuaPattern(ch)
        end
    end
    return table.concat(out)
end

local function ExpandPolishCaseVariants(findStr)
    local variants = { findStr }
    for _, pair in ipairs(Utf8FoldList) do
        local lo, hi = pair[1], pair[2]
        if findStr:find(lo, 1, true) or findStr:find(hi, 1, true) then
            local nextV = {}
            for _, v in ipairs(variants) do
                nextV[#nextV + 1] = v
                if #nextV < 16 then
                    local swapped = v:gsub(EscapeLuaPattern(lo), hi)
                    if swapped ~= v then nextV[#nextV + 1] = swapped end
                    local swapped2 = v:gsub(EscapeLuaPattern(hi), lo)
                    if swapped2 ~= v and swapped2 ~= swapped then nextV[#nextV + 1] = swapped2 end
                end
            end
            variants = nextV
        end
    end
    return variants
end

-- Extracts the longest contiguous ASCII run (>= 3 chars) for ultra-fast C-level pre-filtering.
local function ExtractLongestAsciiAnchor(s)
    local best = ""
    local curStart = nil
    local len = #s
    for i = 1, len + 1 do
        local b = i <= len and s:byte(i) or nil
        local isAscii = b and b >= 32 and b <= 126
        if isAscii then
            if not curStart then curStart = i end
        else
            if curStart then
                local sub = s:sub(curStart, i - 1)
                if #sub > #best then best = sub end
                curStart = nil
            end
        end
    end
    if #best >= 3 then
        return best:lower()
    end
    return nil
end

local function CompileTextRules()
    CompiledRules = {}
    local rawRules = TextOverrides.rules or {}
    for i = 1, #rawRules do
        local rule = rawRules[i]
        if type(rule) == "table" and type(rule.find) == "string" and rule.find ~= "" then
            local findStr = rule.find
            local repStr = rule.replace or ""
            local escRep = EscapeLuaReplacement(repStr)
            local wholeWord = rule.wholeWord == true
            local caseSensitive = rule.caseSensitive == true
            local patterns = {}
            local plainFind = nil
            local anchorLower = nil

            if caseSensitive then
                plainFind = findStr
                patterns[1] = EscapeLuaPattern(findStr)
            else
                anchorLower = ExtractLongestAsciiAnchor(findStr)
                local variants = ExpandPolishCaseVariants(findStr)
                for j = 1, #variants do
                    patterns[#patterns + 1] = BuildInsensitivePattern(variants[j])
                end
            end

            CompiledRules[#CompiledRules + 1] = {
                plainFind = plainFind,
                anchorLower = anchorLower,
                patterns = patterns,
                repStr = repStr,
                escRep = escRep,
                wholeWord = wholeWord,
            }
        end
    end

    HasOverrides = (#CompiledRules > 0) or (type(TextOverrides.exact) == "table" and next(TextOverrides.exact) ~= nil)
    TextResultCache = {}
    TextResultCacheCount = 0
end

local function ResetWidgetTextCaches()
    LastSeenText = {}
    LastSeenCount = 0
    DefaultSkip = {}
    DefaultSkipCount = 0
    AppliedTexts = {}
    PendingPostFix = {}
    TextResultCache = {}
    TextResultCacheCount = 0
end

-- Lightweight Lua-native config loaders (generated alongside JSON by Wolf Mod Loader)
local function LoadExternalConfig()
    local okR, extRules = pcall(dofile, ModDir .. "runtime_rules.lua")
    if okR and type(extRules) == "table" then
        for k, v in pairs(extRules) do
            Rules[k] = v
        end
    end
    local okM, extMan = pcall(dofile, ModDir .. "active_manifest.lua")
    if okM and type(extMan) == "table" then
        for k, v in pairs(extMan) do
            Manifest[k] = v
        end
    end
    TextOverrides = { exact = {}, rules = {} }
    local okT, extTxt = pcall(dofile, ModDir .. "text_overrides.lua")
    if okT and type(extTxt) == "table" then
        if type(extTxt.exact) == "table" then TextOverrides.exact = extTxt.exact end
        if type(extTxt.rules) == "table" then TextOverrides.rules = extTxt.rules end
    end
    CompileTextRules()
end

LoadExternalConfig()

-- Decide once per launch, since hot reload does not remount the container.
local NativeText = Manifest.nativeMedia and Manifest.nativeMedia.nativeTextComplete == true
    and Rules.liveTextFallback ~= true

local function LoadTexture(path)
    if LoadedTextures[path] and LoadedTextures[path]:IsValid() then
        return LoadedTextures[path]
    end
    if not FileExists(path) then return nil end
    local ok, tex = pcall(function()
        local lib = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
        return lib:ImportFileAsTexture2D(nil, path)
    end)
    if ok and tex and tex:IsValid() then
        LoadedTextures[path] = tex
        return tex
    end
    return nil
end

local function ApplyTextureToComponent(comp, paramNames, tex)
    if not comp or not comp:IsValid() or not tex or not tex:IsValid() then return end
    pcall(function()
        local mat = comp:GetMaterial(0)
        if mat and mat:IsValid() then
            local dyn = comp:CreateDynamicMaterialInstance(0, mat)
            if dyn and dyn:IsValid() then
                for _, pname in ipairs(paramNames) do
                    pcall(function() dyn:SetTextureParameterValue(FName(pname), tex) end)
                end
            end
        end
    end)
end

local function RefreshTextures()
    if not Enabled then return end
    local barPath = TexturesRoot .. "bar.png"
    local gamePath = TexturesRoot .. "game.png"
    local hasBar = FileExists(barPath)
    local hasGame = FileExists(gamePath)
    local customList = Manifest.textures or {}

    if not hasBar and not hasGame and #customList == 0 then return end

    local comps = FindAllOf("StaticMeshComponent") or {}
    for _, comp in ipairs(comps) do
        if comp:IsValid() then
            local full = comp:GetFullName()
            if hasBar and MatchAnyPattern(full, Rules.barOwnerPatterns) and MatchAnyPattern(full, Rules.barComponentPatterns) then
                local tex = LoadTexture(barPath)
                ApplyTextureToComponent(comp, Rules.barParamNames, tex)
            elseif hasGame and MatchAnyPattern(full, Rules.gameOwnerPatterns) and MatchAnyPattern(full, Rules.gameComponentPatterns) then
                local tex = LoadTexture(gamePath)
                ApplyTextureToComponent(comp, Rules.gameParamNames, tex)
            end
            for _, slot in ipairs(customList) do
                if slot.file and slot.targetPattern and slot.targetPattern ~= "" then
                    local okMatch, matched = pcall(string.find, full, slot.targetPattern)
                    if okMatch and matched then
                        local ctex = LoadTexture(TexturesRoot .. slot.file)
                        ApplyTextureToComponent(comp, { slot.paramName or "Texture", "Texture00" }, ctex)
                    end
                end
            end
        end
    end

    if hasGame and Manifest.gameMode == "always" then
        local tex = LoadTexture(gamePath)
        local mats = FindAllOf("MaterialInstanceDynamic") or {}
        for _, m in ipairs(mats) do
            if m:IsValid() and MatchAnyPattern(m:GetFullName(), Rules.gameMaterialPatterns) then
                for _, pname in ipairs(Rules.gameParamNames) do
                    pcall(function() m:SetTextureParameterValue(FName(pname), tex) end)
                end
            end
        end
    end

    if #customList > 0 then
        local mats = FindAllOf("MaterialInstanceDynamic") or {}
        for _, m in ipairs(mats) do
            if m:IsValid() then
                local full = m:GetFullName()
                for _, slot in ipairs(customList) do
                    if slot.file and slot.targetPattern and slot.targetPattern ~= "" then
                        local okMatch, matched = pcall(string.find, full, slot.targetPattern)
                        if okMatch and matched then
                            local ctex = LoadTexture(TexturesRoot .. slot.file)
                            if ctex then
                                pcall(function() m:SetTextureParameterValue(FName(slot.paramName or "Texture"), ctex) end)
                            end
                        end
                    end
                end
            end
        end
    end
end

local function GetAbsMoviesRoot()
    if AbsMoviesRoot then return AbsMoviesRoot end
    local ok, full = pcall(function()
        local lib = StaticFindObject("/Script/Engine.Default__BlueprintPathsLibrary")
        return lib:ConvertRelativePathToFull(MoviesRoot, ""):ToString()
    end)
    if ok and full and full ~= "" then
        AbsMoviesRoot = full:gsub("\\", "/")
        if not AbsMoviesRoot:find("/$") then AbsMoviesRoot = AbsMoviesRoot .. "/" end
        Log("Movies root: " .. AbsMoviesRoot)
    end
    return AbsMoviesRoot
end

local function ScanMoviesAndAudio(verbose, scanAudio)
    if not Enabled then return end
    if HasMovieFiles == nil then
        HasMovieFiles = (type(Manifest.movieIndex) == "table" and next(Manifest.movieIndex) ~= nil)
    end
    if HasMovieFiles then
        local root = GetAbsMoviesRoot()
        if root then
            local sources = FindAllOf("FileMediaSource") or {}
            local changed = 0
            for i = 1, #sources do
                local src = sources[i]
                if src:IsValid() then
                    local full = src:GetFullName()
                    if not SwappedMovies[full] then
                        local okFp, fpRaw = pcall(function()
                            local raw = src.FilePath
                            if type(raw) == "string" then return raw end
                            if raw and raw.ToString then return raw:ToString() end
                            return tostring(raw or "")
                        end)
                        local fp = (okFp and type(fpRaw) == "string") and fpRaw:gsub("\\", "/") or ""
                        local rel = fp:match("^%./(.+)$") or fp:match("^/?Game/(.+)$") or fp
                        if rel and rel ~= "" then
                            RecordDiscovered("MOVIE", rel)
                            local candidate = MoviesRoot .. rel
                            local baseOnly = rel:match("([^/]+)$")
                            local idxRel = (baseOnly and type(Manifest.movieIndex) == "table")
                                and Manifest.movieIndex[string.lower(baseOnly)]
                                or nil
                            local altCandidate = baseOnly and (MoviesRoot .. baseOnly) or nil

                            if FileExists(candidate) then
                                src.FilePath = root .. rel
                                SwappedMovies[full] = root .. rel
                                changed = changed + 1
                                if verbose then Log("Movie swap: " .. rel) end
                            elseif idxRel and FileExists(MoviesRoot .. idxRel) then
                                src.FilePath = root .. idxRel
                                SwappedMovies[full] = root .. idxRel
                                changed = changed + 1
                                if verbose then Log("Movie swap (index): " .. idxRel) end
                            elseif altCandidate and FileExists(altCandidate) then
                                src.FilePath = root .. baseOnly
                                SwappedMovies[full] = root .. baseOnly
                                changed = changed + 1
                                if verbose then Log("Movie swap (flat): " .. baseOnly) end
                            elseif verbose then
                                Log("Unmatched movie: " .. rel)
                            end
                        end
                    end
                end
            end
            if changed > 0 then Log("Active movie swaps: " .. tostring(changed)) end
        end
    end

    -- SoundWave discovery only runs on explicit F11 rescan (never in periodic tick).
    if scanAudio and Rules.logDiscoveredAssets then
        local waves = FindAllOf("SoundWave") or {}
        for i = 1, #waves do
            local sw = waves[i]
            if sw:IsValid() then
                local nm = sw:GetFullName()
                if nm and (nm:find("Fam") or nm:find("Voice") or nm:find("SE_") or nm:find("Bacchus")) then
                    RecordDiscovered("SOUND", nm)
                end
            end
        end
    end
end

local function IsWordCharByte(b)
    if not b then return false end
    return (b >= 48 and b <= 57) or (b >= 65 and b <= 90) or (b >= 97 and b <= 122) or b == 95 or b >= 128
end

local function ReplacePatternOnce(text, pat, repStr, escRep, wholeWord)
    if not wholeWord then
        local ok, res = pcall(string.gsub, text, pat, escRep)
        return (ok and type(res) == "string") and res or text
    end
    local parts = {}
    local idx = 1
    local len = #text
    local guard = 0
    while idx <= len and guard < 200 do
        guard = guard + 1
        local ok, sPos, ePos = pcall(string.find, text, pat, idx)
        if not ok or not sPos then
            parts[#parts + 1] = text:sub(idx)
            break
        end
        local prevB = sPos > 1 and text:byte(sPos - 1) or nil
        local nextB = ePos < len and text:byte(ePos + 1) or nil
        if not IsWordCharByte(prevB) and not IsWordCharByte(nextB) then
            if sPos > idx then parts[#parts + 1] = text:sub(idx, sPos - 1) end
            parts[#parts + 1] = repStr
        else
            parts[#parts + 1] = text:sub(idx, ePos)
        end
        idx = ePos + 1
    end
    return table.concat(parts)
end

local function NormalizeTextKey(s)
    if type(s) ~= "string" then return "" end
    local norm = s:gsub("\r\n", "\n"):gsub("\r", "\n")
    return (norm:gsub("^%s+", ""):gsub("%s+$", ""))
end

local function ApplyTextOverrides(orig)
    if type(orig) ~= "string" or orig == "" or not HasOverrides then return orig end

    local cached = TextResultCache[orig]
    if cached ~= nil then
        return cached
    end

    local exactMap = TextOverrides.exact
    local out = exactMap[orig]
    if not out then
        local normKey = NormalizeTextKey(orig)
        out = exactMap[normKey] or orig
    end

    local numRules = #CompiledRules
    if numRules > 0 then
        local lowerOut = nil
        for i = 1, numRules do
            local r = CompiledRules[i]
            local mightMatch = true
            if r.plainFind then
                mightMatch = out:find(r.plainFind, 1, true) ~= nil
            elseif r.anchorLower then
                if not lowerOut then lowerOut = out:lower() end
                mightMatch = lowerOut:find(r.anchorLower, 1, true) ~= nil
            end
            if mightMatch then
                local before = out
                local pats = r.patterns
                for j = 1, #pats do
                    out = ReplacePatternOnce(out, pats[j], r.repStr, r.escRep, r.wholeWord)
                end
                if out ~= before then
                    lowerOut = nil
                end
            end
        end
    end

    if TextResultCacheCount >= 4000 then
        TextResultCache = {}
        TextResultCacheCount = 0
    end
    TextResultCache[orig] = out
    TextResultCacheCount = TextResultCacheCount + 1
    return out
end

local function ReadWidgetText(obj, isTextRender)
    local okGet, curRaw = pcall(function()
        local ft = isTextRender and obj.Text or obj:GetText()
        if type(ft) == "string" then return ft end
        if ft and ft.ToString then return ft:ToString() end
        return tostring(ft or "")
    end)
    if okGet and type(curRaw) == "string" and curRaw ~= "" then
        return curRaw
    end
    return nil
end

local function WriteWidgetText(obj, isTextRender, value)
    if not obj or not obj:IsValid() then return false end
    SuppressTextHook = true
    local ok = false
    if isTextRender then
        ok = pcall(function() obj:K2_SetText(FText(value)) end)
        if not ok then
            ok = pcall(function() obj:SetText(FText(value)) end)
        end
    else
        ok = pcall(function() obj:SetText(FText(value)) end)
    end
    SuppressTextHook = false
    return ok
end

local function ExtractParamString(param)
    local ok, val = pcall(function()
        local raw = (param and param.get) and param:get() or param
        if type(raw) == "string" then return raw end
        if raw and raw.ToString then return raw:ToString() end
        return tostring(raw or "")
    end)
    if ok and type(val) == "string" and val ~= "" then
        return val
    end
    return nil
end

local function TrackSeenText(key, text)
    if LastSeenText[key] == nil then
        LastSeenCount = LastSeenCount + 1
        if LastSeenCount >= 4000 then
            LastSeenText = {}
            LastSeenCount = 1
        end
    end
    LastSeenText[key] = text
end

-- Ultra-fast key via UObject:GetAddress() with one-time Default__ CDO skip cache.
local function GetWidgetKey(obj)
    local okAddr, addr = pcall(function() return obj:GetAddress() end)
    if okAddr and addr and addr ~= 0 then
        local k = (type(addr) == "number") and addr or tostring(addr)
        local skip = DefaultSkip[k]
        if skip == true then return nil end
        if skip == nil then
            local full = obj:GetFullName()
            local isDef = (not full) or (full:find("Default__", 1, true) ~= nil)
            if DefaultSkipCount >= 8000 then
                DefaultSkip = {}
                DefaultSkipCount = 0
            end
            DefaultSkip[k] = isDef
            DefaultSkipCount = DefaultSkipCount + 1
            if isDef then return nil end
        end
        return k
    end
    local full = obj:GetFullName()
    if not full or full:find("Default__", 1, true) then return nil end
    return full
end

local function ProcessWidgetText(w, isRender, forceRestore)
    if not w or not w:IsValid() then return end
    local key = GetWidgetKey(w)
    if not key then return end

    local curRaw = ReadWidgetText(w, isRender)
    if not curRaw then return end

    if forceRestore then
        local orig = OriginalTexts[key]
        if orig and curRaw ~= orig then
            WriteWidgetText(w, isRender, orig)
            AppliedTexts[key] = nil
            TrackSeenText(key, orig)
        end
        return
    end

    if not Enabled then return end

    -- Fast path: text on this widget has not changed since last check.
    if LastSeenText[key] == curRaw then
        return
    end

    TrackSeenText(key, curRaw)
    if AppliedTexts[key] ~= curRaw then
        OriginalTexts[key] = curRaw
        QueueDiscoveredText(curRaw)
    end

    if HasOverrides then
        local orig = OriginalTexts[key] or curRaw
        local target = ApplyTextOverrides(orig)
        if target ~= curRaw then
            if WriteWidgetText(w, isRender, target) then
                AppliedTexts[key] = target
                TrackSeenText(key, target)
            end
        end
    end
end

local function PatchWidgetTree(obj)
    if not Enabled or not obj or not obj:IsValid() then return end
    if not HasOverrides and not Rules.logDiscoveredAssets then return end
    local selfName = obj:GetFullName() or ""
    if selfName:find("^TextBlock ") or selfName:find("^RichTextBlock ") then
        ProcessWidgetText(obj, false, false)
        return
    end
    pcall(function()
        local tree = obj.WidgetTree
        if not tree or not tree:IsValid() then
            -- Child panel (e.g. CanvasPanel/Overlay inside Notes) has WidgetTree as its Outer.
            local outer = obj:GetOuter()
            if outer and outer:IsValid() and outer.AllWidgets then
                tree = outer
            end
        end
        if not tree or not tree:IsValid() then return end
        local allW = tree.AllWidgets
        if not allW then return end
        if allW.ForEach then
            allW:ForEach(function(_, elem)
                local cw = (elem and elem.get) and elem:get() or elem
                if cw and cw:IsValid() then
                    local nm = cw:GetFullName() or ""
                    if nm:find("^TextBlock ") or nm:find("^RichTextBlock ") then
                        ProcessWidgetText(cw, false, false)
                    end
                end
            end)
        end
    end)
end

local function RefreshTexts(forceRestore, includeWorldText)
    if NativeText then return end
    if not forceRestore and not HasOverrides and not Rules.logDiscoveredAssets then return end
    local blocks = FindAllOf("TextBlock")
    if blocks then
        for i = 1, #blocks do
            ProcessWidgetText(blocks[i], false, forceRestore)
        end
    end
    local richBlocks = FindAllOf("RichTextBlock")
    if richBlocks then
        for i = 1, #richBlocks do
            ProcessWidgetText(richBlocks[i], false, forceRestore)
        end
    end
    if includeWorldText or forceRestore then
        local renders = FindAllOf("TextRenderComponent")
        if renders then
            for i = 1, #renders do
                ProcessWidgetText(renders[i], true, forceRestore)
            end
        end
    end
end

local function TryRegisterSetTextHook(funcPath, isRender)
    if InstalledHooks[funcPath] then return true end

    local function PreSetText(Context, TextParam)
        if SuppressTextHook or not Enabled then return end
        if not HasOverrides and not Rules.logDiscoveredAssets then return end

        local okObj, obj = pcall(function() return Context:get() end)
        if not okObj or not obj or not obj:IsValid() then return end
        local key = GetWidgetKey(obj)
        if not key then return end

        local curRaw = ExtractParamString(TextParam)
        if not curRaw then return end

        if AppliedTexts[key] ~= curRaw then
            OriginalTexts[key] = curRaw
            QueueDiscoveredText(curRaw)
        end

        if not HasOverrides then
            TrackSeenText(key, curRaw)
            return
        end

        local orig = OriginalTexts[key] or curRaw
        local target = ApplyTextOverrides(orig)
        if target == curRaw then
            TrackSeenText(key, curRaw)
            PendingPostFix[key] = nil
            return
        end

        -- Try zero-copy in-place FText mutation first, and arm PostSetText to verify synchronously
        -- in the exact same frame before Slate draws (handles silent no-op or immutable FText params).
        local okMut = pcall(function()
            if TextParam and TextParam.set then
                TextParam:set(FText(target))
            else
                error("no_set")
            end
        end)
        if okMut then
            AppliedTexts[key] = target
            TrackSeenText(key, target)
        end
        PendingPostFix[key] = target
    end

    local function PostSetText(Context)
        if SuppressTextHook or not Enabled then return end
        if next(PendingPostFix) == nil then return end

        local okObj, obj = pcall(function() return Context:get() end)
        if not okObj or not obj or not obj:IsValid() then return end
        local key = GetWidgetKey(obj)
        if not key then return end

        local pending = PendingPostFix[key]
        if not pending then return end
        PendingPostFix[key] = nil

        local after = ReadWidgetText(obj, isRender)
        if after == pending then
            AppliedTexts[key] = pending
            TrackSeenText(key, pending)
            return
        end

        if WriteWidgetText(obj, isRender, pending) then
            AppliedTexts[key] = pending
            TrackSeenText(key, pending)
        end
    end

    local ok = pcall(function()
        RegisterHook(funcPath, PreSetText, PostSetText)
    end)
    if not ok then
        -- Fallback for older UE4SS builds accepting only 2 arguments.
        ok = pcall(function()
            RegisterHook(funcPath, PreSetText)
        end)
    end
    if ok then
        InstalledHooks[funcPath] = true
        Log("Installed instant Pre+Post text hook: " .. funcPath)
    end
    return ok
end

local function TryRegisterLifecycleHook(funcPath, isVisibility)
    if InstalledHooks[funcPath] then return true end
    local function OnLifecycle(Context, VisParam)
        if SuppressTextHook or not Enabled then return end
        if not HasOverrides and not Rules.logDiscoveredAssets then return end
        if isVisibility and VisParam ~= nil then
            -- ESlateVisibility: 0=Visible, 1=Collapsed, 2=Hidden, 3=HitTestInvisible, 4=SelfHitTestInvisible
            local okV, vis = pcall(function()
                return (VisParam.get and VisParam:get()) or VisParam
            end)
            if okV and (vis == 1 or vis == 2) then
                return
            end
        end
        local okObj, obj = pcall(function() return Context:get() end)
        if not okObj or not obj or not obj:IsValid() then return end
        -- Synchronous single-pass patch on GameThread (0ms, zero ExecuteInGameThread queue spam).
        PatchWidgetTree(obj)
    end
    local ok = pcall(function()
        RegisterHook(funcPath, OnLifecycle, OnLifecycle)
    end)
    if not ok then
        ok = pcall(function()
            RegisterHook(funcPath, OnLifecycle)
        end)
    end
    if ok then
        InstalledHooks[funcPath] = true
        Log("Installed sync Pre+Post lifecycle hook: " .. funcPath)
    end
    return ok
end

local function InstallTextHooks()
    if NativeText then return end
    TryRegisterSetTextHook("/Script/UMG.TextBlock:SetText", false)
    TryRegisterSetTextHook("/Script/UMG.RichTextBlock:SetText", false)
    TryRegisterSetTextHook("/Script/Engine.TextRenderComponent:K2_SetText", true)
    TryRegisterLifecycleHook("/Script/UMG.UserWidget:PreConstruct", false)
    TryRegisterLifecycleHook("/Script/UMG.UserWidget:Construct", false)
    TryRegisterLifecycleHook("/Script/UMG.UserWidget:AddToViewport", false)
    TryRegisterLifecycleHook("/Script/UMG.Widget:SetVisibility", true)
end

-- Single named GameThread tick function (runs 1x/frame natively on EngineTick — ZERO LoopAsync!).
local function OnGameTickInner()
    GameTickCounter = GameTickCounter + 1
    if Enabled then
        if not NativeText then RefreshTexts(false, (GameTickCounter % 60 == 0)) end
        if (NativeText and type(LoopInGameThreadWithDelay) == "function") or GameTickCounter % 150 == 1 then
            RefreshTextures()
            ScanMoviesAndAudio(false, false)
            FlushDiscoveredTexts()
        end
    end
end

local function OnGameTick()
    local ok, err = pcall(OnGameTickInner)
    if not ok then
        Log("Tick error: " .. tostring(err))
    end
    return false -- keep looping
end

local function OnInitialSetup()
    pcall(InstallTextHooks)
    pcall(RefreshTexts, false, true)
    pcall(RefreshTextures)
    pcall(ScanMoviesAndAudio, false, false)
    if NativeText then
        Log("Native IoStore text active. Text hooks and widget scans disabled.")
        if type(LoopInGameThreadWithDelay) == "function" then
            LoopInGameThreadWithDelay(2400, OnGameTick)
            return
        end
    end
    if type(LoopInGameThreadAfterFrames) == "function" then
        LoopInGameThreadAfterFrames(1, OnGameTick)
        Log("Started 100% GameThread per-frame loop (LoopInGameThreadAfterFrames)")
    elseif type(LoopInGameThreadWithDelay) == "function" then
        LoopInGameThreadWithDelay(16, OnGameTick)
        Log("Started 100% GameThread loop (LoopInGameThreadWithDelay 16ms)")
    else
        Log("WARNING: GameThread loop API unavailable; periodic updates unavailable")
    end
end

ExecuteInGameThread(OnInitialSetup)

local toggleK = Key[Rules.toggleKey] or Key.F8
local reloadK = Key[Rules.reloadKey] or Key.F9
local rescanK = Key[Rules.rescanKey] or Key.F11

local function OnToggleRuntime()
    Enabled = not Enabled
    pcall(RefreshTexts, not Enabled, true)
    Log("Runtime state: " .. (Enabled and "ENABLED" or "DISABLED"))
end

local function OnReloadRuntime()
    LoadExternalConfig()
    LoadedTextures = {}
    ResetWidgetTextCaches()
    pcall(InstallTextHooks)
    pcall(RefreshTextures)
    pcall(RefreshTexts, false, true)
    Log("Reloaded text_overrides (" .. tostring(#CompiledRules) .. " rules), textures and runtime_rules.")
end

local function OnRescanRuntime()
    LoadExternalConfig()
    SwappedMovies = {}
    HasMovieFiles = nil
    ResetWidgetTextCaches()
    pcall(InstallTextHooks)
    pcall(ScanMoviesAndAudio, true, true)
    pcall(RefreshTexts, false, true)
    pcall(FlushDiscoveredTexts)
    Log("Full rescan complete (movies, audio, texts).")
end

RegisterKeyBind(toggleK, function() ExecuteInGameThread(OnToggleRuntime) end)
RegisterKeyBind(reloadK, function() ExecuteInGameThread(OnReloadRuntime) end)
RegisterKeyBind(rescanK, function() ExecuteInGameThread(OnRescanRuntime) end)

Log("WolfRuntime v2.4-native initialized (" .. tostring(#CompiledRules) .. " precompiled live rules)")
