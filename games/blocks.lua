-- Blocks -- a falling-block puzzle for the TI-Nspire CX / CX II.
--
-- Left/Right move, Up rotates, Down drops one row, Enter slams it down,
-- P pauses.  Fill a row across and it clears.
--
-- Written for the stock Lua runtime: no Ndless, no libraries.  Gravity runs
-- off the one timer the Nspire gives us, counted in ticks rather than seconds,
-- so the fall speed steps up cleanly with each level.

local COLS, ROWS = 10, 18
local TILE = 12
local TICK = 0.10              -- comfortably above the handheld's ~0.02 s floor

local SPEED_STEPS = {0.5, 0.65, 0.8, 1.0, 1.3, 1.7}
local SPEED_NAMES = {"slowest", "slower", "slow", "normal", "fast", "fastest"}
local speedIdx = 3             -- start slow; + and - change it in play

-- The handheld repeats a held key, and there is no key-release event to tell
-- us when to stop, so a single long press used to fling a piece across the
-- well.  These gaps are the least time that must pass before another move of
-- the same kind is accepted, in milliseconds.
local GAP_MOVE, GAP_ROT, GAP_SOFT = 95, 140, 70

-- Pace by the clock rather than by counting ticks, so the fall speed does not
-- depend on the timer firing exactly when asked.  The counter is accurate to
-- only about 20 ms and rolls over at 2^32, and the emulator returns a negative
-- absolute time, so every reading is treated as suspect.
local hasClock = (type(timer) == "table"
                  and type(timer.getMilliSecCounter) == "function")
local lastMs, tickCount = nil, 0

local function nowMs()
    if hasClock then
        local ok, ms = pcall(timer.getMilliSecCounter)
        if ok and type(ms) == "number" then
            if ms < 0 then ms = ms + 2147483648 end
            return ms
        end
    end
    return tickCount * TICK * 1000
end

local function elapsed()
    local mul = SPEED_STEPS[speedIdx]
    if not hasClock then return mul end
    local ms = nowMs()
    if lastMs == nil then lastMs = ms; return mul end
    local d = ms - lastMs
    lastMs = ms
    if d <= 0 then return mul end
    local scale = d / (TICK * 1000)
    if scale < 0.25 then scale = 0.25 end
    if scale > 4 then scale = 4 end
    return mul * scale
end

local lastMove, lastRot, lastSoft = -9999, -9999, -9999
local function gate(stamp, gap)
    local t = nowMs()
    if t - stamp < gap then return nil end
    return t
end

local SHAPES = {
    {name = "I", rgb = { 80, 210, 230}, grid = {"....", "XXXX", "....", "...."}},
    {name = "J", rgb = { 70, 110, 220}, grid = {"....", "X...", "XXX.", "...."}},
    {name = "L", rgb = {240, 150,  50}, grid = {"....", "..X.", "XXX.", "...."}},
    {name = "O", rgb = {235, 215,  70}, grid = {"....", ".XX.", ".XX.", "...."}},
    {name = "S", rgb = { 90, 210, 100}, grid = {"....", ".XX.", "XX..", "...."}},
    {name = "T", rgb = {190, 100, 220}, grid = {"....", ".X..", "XXX.", "...."}},
    {name = "Z", rgb = {225,  75,  75}, grid = {"....", "XX..", ".XX.", "...."}},
}

local LINE_SCORE = {100, 300, 500, 800}

local board                 -- board[r][c] = 0 empty, or an index into SHAPES
local piece, nextPiece
local score, lines, level
local state                 -- "play", "paused", "over"
local tick, gravity

-- turn a 4x4 character grid into a table of cells, then rotate it 90 degrees
local function cellsOf(grid)
    local out = {}
    for r = 1, 4 do
        out[r] = {}
        for c = 1, 4 do
            out[r][c] = (grid[r]:sub(c, c) == "X")
        end
    end
    return out
end

local function rotated(cells)
    local out = {}
    for r = 1, 4 do
        out[r] = {}
        for c = 1, 4 do
            out[r][c] = cells[5 - c][r]
        end
    end
    return out
end

local function newPiece()
    local i = math.random(#SHAPES)
    return {shape = i, cells = cellsOf(SHAPES[i].grid), x = 4, y = -1}
end

local function collides(p, px, py, cells)
    cells = cells or p.cells
    for r = 1, 4 do
        for c = 1, 4 do
            if cells[r][c] then
                local wr, wc = py + r, px + c
                if wc < 1 or wc > COLS then return true end
                if wr > ROWS then return true end
                if wr >= 1 and board[wr][wc] ~= 0 then return true end
            end
        end
    end
    return false
end

local function lock(p)
    for r = 1, 4 do
        for c = 1, 4 do
            if p.cells[r][c] then
                local wr, wc = p.y + r, p.x + c
                if wr >= 1 and wr <= ROWS then board[wr][wc] = p.shape end
            end
        end
    end
end

local function clearLines()
    local cleared = 0
    local r = ROWS
    while r >= 1 do
        local full = true
        for c = 1, COLS do
            if board[r][c] == 0 then full = false; break end
        end
        if full then
            cleared = cleared + 1
            for rr = r, 2, -1 do
                for c = 1, COLS do board[rr][c] = board[rr - 1][c] end
            end
            for c = 1, COLS do board[1][c] = 0 end
            -- stay on the same row: it now holds what fell into it
        else
            r = r - 1
        end
    end
    if cleared > 0 then
        score = score + (LINE_SCORE[cleared] or 800) * level
        lines = lines + cleared
        level = 1 + math.floor(lines / 10)
    end
    return cleared
end

-- ticks of fall per row at speed 1.0: a row every 1.3 s on level one
local function gravityTicks()
    local n = 13 - level
    if n < 2 then n = 2 end
    return n
end

local function spawn()
    piece = nextPiece or newPiece()
    nextPiece = newPiece()
    if collides(piece, piece.x, piece.y) then state = "over" end
end

local function newGame()
    board = {}
    for r = 1, ROWS do
        board[r] = {}
        for c = 1, COLS do board[r][c] = 0 end
    end
    score, lines, level = 0, 0, 1
    tick, gravity = 0, 0
    nextPiece = nil
    state = "play"
    spawn()
end

local function tryMove(dx, dy)
    if state ~= "play" then return false end
    if collides(piece, piece.x + dx, piece.y + dy) then return false end
    piece.x, piece.y = piece.x + dx, piece.y + dy
    return true
end

local function tryRotate()
    if state ~= "play" then return end
    local turned = rotated(piece.cells)
    -- a nudge left or right if the turn would otherwise clip a wall
    local kicks = {0, -1, 1, -2, 2}
    for i = 1, #kicks do
        if not collides(piece, piece.x + kicks[i], piece.y, turned) then
            piece.cells = turned
            piece.x = piece.x + kicks[i]
            return
        end
    end
end

local function settle()
    lock(piece)
    clearLines()
    spawn()
end

local function dropOne()
    if not tryMove(0, 1) then settle() end
end

function on.timer()
    tickCount = tickCount + 1
    local scale = elapsed()
    if state == "play" then
        tick = tick + 1
        gravity = gravity + scale
        if gravity >= gravityTicks() then
            gravity = 0
            dropOne()
        end
    end
    platform.window:invalidate()
end

local function ox() return 18 end
local function oy()
    return math.floor((platform.window:height() - ROWS * TILE) / 2)
end

local function block(gc, x, y, idx)
    local col = SHAPES[idx].rgb
    gc:setColorRGB(col[1], col[2], col[3])
    gc:fillRect(x, y, TILE - 1, TILE - 1)
    gc:setColorRGB(math.min(col[1] + 60, 255), math.min(col[2] + 60, 255),
                   math.min(col[3] + 60, 255))
    gc:fillRect(x, y, TILE - 1, 2)
    gc:fillRect(x, y, 2, TILE - 1)
end

function on.paint(gc)
    local W, H = platform.window:width(), platform.window:height()
    local x0, y0 = ox(), oy()
    gc:setColorRGB(12, 12, 20)
    gc:fillRect(0, 0, W, H)

    -- the well
    gc:setColorRGB(30, 30, 46)
    gc:fillRect(x0, y0, COLS * TILE, ROWS * TILE)
    gc:setColorRGB(90, 90, 120)
    gc:drawRect(x0 - 1, y0 - 1, COLS * TILE + 1, ROWS * TILE + 1)

    for r = 1, ROWS do
        for c = 1, COLS do
            if board[r][c] ~= 0 then
                block(gc, x0 + (c - 1) * TILE, y0 + (r - 1) * TILE, board[r][c])
            end
        end
    end

    if state ~= "over" then
        for r = 1, 4 do
            for c = 1, 4 do
                if piece.cells[r][c] then
                    local wr, wc = piece.y + r, piece.x + c
                    if wr >= 1 then
                        block(gc, x0 + (wc - 1) * TILE, y0 + (wr - 1) * TILE,
                              piece.shape)
                    end
                end
            end
        end
    end

    -- the panel
    local px = x0 + COLS * TILE + 16
    gc:setFont("sansserif", "b", 10)
    gc:setColorRGB(235, 235, 245)
    gc:drawString("SCORE", px, y0, "top")
    gc:setFont("sansserif", "b", 12)
    gc:drawString(tostring(score), px, y0 + 13, "top")
    gc:setFont("sansserif", "b", 10)
    gc:drawString("LINES  " .. lines, px, y0 + 34, "top")
    gc:drawString("LEVEL  " .. level, px, y0 + 48, "top")
    gc:drawString("NEXT", px, y0 + 70, "top")
    if nextPiece then
        for r = 1, 4 do
            for c = 1, 4 do
                if nextPiece.cells[r][c] then
                    block(gc, px + (c - 1) * 10, y0 + 84 + (r - 1) * 10,
                          nextPiece.shape)
                end
            end
        end
    end
    gc:setColorRGB(150, 150, 170)
    gc:setFont("sansserif", "r", 7)
    gc:drawString("up turns", px, y0 + 120, "top")
    gc:drawString("enter slams", px, y0 + 130, "top")
    gc:drawString("P pauses", px, y0 + 140, "top")
    gc:setColorRGB(200, 200, 150)
    gc:drawString("speed " .. SPEED_NAMES[speedIdx], px, y0 + 155, "top")
    gc:drawString("+ / - to change", px, y0 + 165, "top")

    if state ~= "play" then
        gc:setColorRGB(0, 0, 0)
        gc:fillRect(x0 - 1, y0 + ROWS * TILE / 2 - 22, COLS * TILE + 2, 44)
        gc:setColorRGB(255, 255, 255)
        gc:setFont("sansserif", "b", 11)
        local msg  = (state == "paused") and "Paused" or "Game over"
        local msg2 = (state == "paused") and "P to carry on" or "Enter: new game"
        local y = y0 + ROWS * TILE / 2
        gc:drawString(msg, x0 + (COLS * TILE - gc:getStringWidth(msg)) / 2,
                      y - 10, "middle")
        gc:setFont("sansserif", "r", 9)
        gc:drawString(msg2, x0 + (COLS * TILE - gc:getStringWidth(msg2)) / 2,
                      y + 8, "middle")
    end
end

function on.arrowLeft()
    local t = gate(lastMove, GAP_MOVE)
    if t then lastMove = t; tryMove(-1, 0) end
    platform.window:invalidate()
end

function on.arrowRight()
    local t = gate(lastMove, GAP_MOVE)
    if t then lastMove = t; tryMove(1, 0) end
    platform.window:invalidate()
end

function on.arrowUp()
    local t = gate(lastRot, GAP_ROT)
    if t then lastRot = t; tryRotate() end
    platform.window:invalidate()
end

function on.arrowDown()
    local t = gate(lastSoft, GAP_SOFT)
    if t and state == "play" then
        lastSoft = t
        if tryMove(0, 1) then score = score + 1 else settle() end
        gravity = 0
    end
    platform.window:invalidate()
end

function on.arrowKey(key)
    if key == "left" then on.arrowLeft()
    elseif key == "right" then on.arrowRight()
    elseif key == "up" then on.arrowUp()
    elseif key == "down" then on.arrowDown() end
end

function on.enterKey()
    if state == "over" then
        newGame()
    elseif state == "play" then
        local n = 0
        while tryMove(0, 1) do n = n + 1 end
        score = score + n * 2
        settle()
        gravity = 0
    end
    platform.window:invalidate()
end

function on.charIn(ch)
    if ch == "p" or ch == "P" then
        if state == "play" then state = "paused"
        elseif state == "paused" then state = "play" end
    elseif ch == "4" then on.arrowLeft()
    elseif ch == "6" then on.arrowRight()
    elseif ch == "8" then on.arrowUp()
    elseif ch == "2" then on.arrowDown()
    elseif ch == "5" then on.enterKey()
    elseif ch == "+" or ch == "=" then
        if speedIdx < #SPEED_STEPS then speedIdx = speedIdx + 1 end
    elseif ch == "-" then
        if speedIdx > 1 then speedIdx = speedIdx - 1 end
    end
    platform.window:invalidate()
end

function on.resize(w, h) platform.window:invalidate() end

newGame()
timer.start(TICK)
