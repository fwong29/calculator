-- Muncher -- a maze-chase game for the TI-Nspire CX / CX II.
--
-- Arrows steer, P pauses, Enter carries on after you are caught.
--
-- The four chasers each think differently, which is what gives this kind of
-- game its character:
--   Red    heads straight for you.
--   Pink   aims four tiles in front of you, so it cuts you off.
--   Cyan   aims at the point twice as far as the gap between Red and two
--          tiles ahead of you, so it swings around in pincers with Red.
--   Orange chases while it is more than eight tiles away and loses its nerve
--          and goes home when it gets closer.
-- They also alternate between scattering to their own corner and hunting you
-- down, on a timer, and they never turn back on themselves except when that
-- mode changes.  Eat a big pellet and they turn blue and flee; each one you
-- catch in that window is worth double the last.
--
-- Stock Lua runtime: no Ndless, no libraries.

local MAZE = {
    "############################",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o####.#####.##.#####.####o#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.#####.##.#####.######",
    "######.#####.##.#####.######",
    "######.##..........##.######",
    "######.##.###--###.##.######",
    "######.##.#GGGGGG#.##.######",
    "          #GGGGGG#          ",
    "######.##.#GGGGGG#.##.######",
    "######.##.########.##.######",
    "######.##..........##.######",
    "######.##.########.##.######",
    "######.##.########.##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#o..##.......P........##..o#",
    "###.##.##.########.##.##.###",
    "###.##.##.########.##.##.###",
    "#......##....##....##......#",
    "#.##########.##.##########.#",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
}

local COLS, ROWS = #MAZE[1], #MAZE
local TILE = 7
local TUNNEL_ROW = 15              -- the row that wraps left to right
local TICK = 0.10              -- comfortably above the handheld's ~0.02 s floor

-- Movement is in hundredths of a tile per tick, so 30 means a tile every
-- 3.33 ticks -- about three tiles a second, which is steerable.  The player
-- scales all of it with + and - , because how fast is too fast is a matter
-- of taste and of how quickly a given handheld actually redraws.
local SPEED = {
    pac = 30, pacEating = 26,
    ghost = 27, tunnel = 17, frightened = 17, eyes = 70,
}
local SPEED_STEPS = {0.5, 0.65, 0.8, 1.0, 1.25, 1.6}
local SPEED_NAMES = {"slowest", "slower", "slow", "normal", "fast", "fastest"}
local speedIdx = 3             -- start slow: it is easy to wind it up in play

-- Pace everything by the clock rather than by counting ticks, so the game
-- runs at the same speed whether or not the timer fires exactly when asked.
-- The counter is only accurate to about 20 ms and rolls over at 2^32, and the
-- emulator hands back a negative absolute time, so this stays defensive and
-- falls back to one tick's worth whenever the reading looks wrong.
local hasClock = (type(timer) == "table"
                  and type(timer.getMilliSecCounter) == "function")
local lastMs = nil

local function elapsed()
    local mul = SPEED_STEPS[speedIdx]
    if not hasClock then return mul end
    local ok, ms = pcall(timer.getMilliSecCounter)
    if not ok or type(ms) ~= "number" then return mul end
    if ms < 0 then ms = ms + 2147483648 end
    if lastMs == nil then lastMs = ms; return mul end
    local d = ms - lastMs
    lastMs = ms
    if d <= 0 then return mul end                 -- rolled over, or no change
    local scale = d / (TICK * 1000)
    if scale < 0.25 then scale = 0.25 end
    if scale > 4 then scale = 4 end
    return mul * scale
end

local DIRS = {
    up    = {dx =  0, dy = -1},
    down  = {dx =  0, dy =  1},
    left  = {dx = -1, dy =  0},
    right = {dx =  1, dy =  0},
}
local OPPOSITE = {up = "down", down = "up", left = "right", right = "left"}
-- the order a chaser breaks a tie, which is part of how the real thing moves
local TIE = {"up", "left", "down", "right"}

-- scatter corners, deliberately outside the walls
local GHOSTS = {
    {name = "red",    rgb = {230,  60,  50}, corner = {c = COLS - 2, r = 0},        release =  0},
    {name = "pink",   rgb = {245, 160, 200}, corner = {c = 3,        r = 0},        release =  0},
    {name = "cyan",   rgb = {110, 220, 240}, corner = {c = COLS - 2, r = ROWS + 1}, release = 30},
    {name = "orange", rgb = {245, 170,  70}, corner = {c = 3,        r = ROWS + 1}, release = 60},
}

-- seconds of scatter / chase, then it hunts for good
local SCHEDULE = {7, 20, 7, 20, 5, 20, 5}
local NO_UP = {["13,12"] = true, ["16,12"] = true, ["13,24"] = true, ["16,24"] = true}

local grid, wallRuns, pacStart, houseDoor, houseMid
local dotList, dotAt
local pac, ghosts, fruit
local score, lives, level, dotsLeft, dotsEaten, totalDots
local state, modeIdx, modeLeft, frightLeft, chainValue, flashTick
local best = 0

-- ---------------------------------------------------------------- maze

local function wrap(c) if c < 1 then return COLS elseif c > COLS then return 1 end return c end

local function tileAt(c, r)
    if r < 1 or r > ROWS then return "#" end
    return grid[r][wrap(c)]
end

local function openForPac(c, r)
    local t = tileAt(c, r)
    return t ~= "#" and t ~= "-" and t ~= "G"
end

local function openForGhost(c, r)
    return tileAt(c, r) ~= "#"
end

local function buildWallRuns()
    wallRuns = {}
    for r = 1, ROWS do
        local c = 1
        while c <= COLS do
            if grid[r][c] == "#" then
                local start = c
                while c <= COLS and grid[r][c] == "#" do c = c + 1 end
                wallRuns[#wallRuns + 1] = {c = start, r = r, w = c - start}
            else
                c = c + 1
            end
        end
    end
end

local function loadMaze()
    grid, dotsLeft, houseDoor = {}, 0, nil
    for r = 1, ROWS do
        grid[r] = {}
        for c = 1, COLS do
            local ch = MAZE[r]:sub(c, c)
            if ch == "P" then pacStart = {c = c, r = r}; ch = "." end
            if ch == "-" then houseDoor = houseDoor or {c = c, r = r} end
            if ch == "." or ch == "o" then dotsLeft = dotsLeft + 1 end
            grid[r][c] = ch
        end
    end
    -- a flat list of the dots still on the board, so a frame costs what is
    -- left to eat rather than a walk over every tile in the maze
    dotList, dotAt = {}, {}
    for r = 1, ROWS do
        for c = 1, COLS do
            local t = grid[r][c]
            if t == "." or t == "o" then
                dotList[#dotList + 1] = {c = c, r = r, big = (t == "o")}
                dotAt[r * COLS + c] = #dotList
            end
        end
    end
    totalDots, dotsEaten = dotsLeft, 0
    houseMid = {c = houseDoor.c, r = houseDoor.r + 2}
    buildWallRuns()
end

-- ---------------------------------------------------------------- actors

local function setTarget(e, dir)
    e.dir = dir
    local d = DIRS[dir]
    e.nc, e.nr = wrap(e.c + d.dx), e.r + d.dy
end

local function stand(e, c, r, dir)
    e.c, e.r, e.prog = c, r, 0
    setTarget(e, dir)
end

local function placeActors()
    pac = {prog = 0, want = "left"}
    stand(pac, pacStart.c, pacStart.r, "left")
    ghosts = {}
    for i = 1, #GHOSTS do
        local g = {spec = GHOSTS[i], prog = 0, mode = "house", eaten = false}
        if i == 1 then
            g.mode = "out"
            stand(g, houseDoor.c, houseDoor.r - 1, "left")
        else
            stand(g, houseMid.c + (i - 3), houseMid.r, "up")
        end
        ghosts[i] = g
    end
    fruit = nil
    modeIdx, modeLeft = 1, SCHEDULE[1] / TICK
    frightLeft, chainValue = 0, 200
end

local function newGame()
    score, lives, level = 0, 3, 1
    loadMaze()
    placeActors()
    state, flashTick = "ready", 0
end

local function nextLevel()
    level = level + 1
    loadMaze()
    placeActors()
    state = "ready"
end

-- ---------------------------------------------------------------- ghost minds

local function scattering()
    return (modeIdx % 2) == 1
end

local function aheadOf(e, n)
    local d = DIRS[e.dir]
    return e.c + d.dx * n, e.r + d.dy * n
end

local function targetFor(i, g)
    if g.eaten then return houseMid.c, houseMid.r end
    if frightLeft > 0 then return nil end
    if scattering() then return g.spec.corner.c, g.spec.corner.r end
    local name = g.spec.name
    if name == "red" then
        return pac.c, pac.r
    elseif name == "pink" then
        return aheadOf(pac, 4)
    elseif name == "cyan" then
        local px, py = aheadOf(pac, 2)
        local red = ghosts[1]
        return px + (px - red.c), py + (py - red.r)
    else
        local dc, dr = g.c - pac.c, g.r - pac.r
        if dc * dc + dr * dr > 64 then return pac.c, pac.r end
        return g.spec.corner.c, g.spec.corner.r
    end
end

local function chooseGhostDir(i, g)
    local options = {}
    for k = 1, #TIE do
        local dir = TIE[k]
        local d = DIRS[dir]
        local nc, nr = wrap(g.c + d.dx), g.r + d.dy
        local allowed = openForGhost(nc, nr) and dir ~= OPPOSITE[g.dir]
        -- a chaser may not pick "up" on certain tiles, as in the original
        if allowed and dir == "up" and NO_UP[g.c .. "," .. g.r]
           and not g.eaten and frightLeft <= 0 then
            allowed = false
        end
        -- only a ghost on its way home may pass back through the door
        if allowed and tileAt(nc, nr) == "-" and not g.eaten
           and g.mode ~= "leaving" then
            allowed = false
        end
        if allowed then options[#options + 1] = {dir = dir, c = nc, r = nr} end
    end
    if #options == 0 then return OPPOSITE[g.dir] end
    if #options == 1 then return options[1].dir end

    local tc, tr = targetFor(i, g)
    if tc == nil then
        -- frightened: wander, but still never double back
        return options[math.random(#options)].dir
    end
    local bestDir, bestD
    for k = 1, #options do
        local o = options[k]
        local dc, dr = o.c - tc, o.r - tr
        local d = dc * dc + dr * dr
        if bestD == nil or d < bestD then bestDir, bestD = o.dir, d end
    end
    return bestDir
end

local function ghostSpeed(g)
    if g.eaten then return SPEED.eyes end
    if frightLeft > 0 then return SPEED.frightened end
    if g.r == TUNNEL_ROW and (g.c <= 6 or g.c >= COLS - 5) then return SPEED.tunnel end
    return SPEED.ghost
end

-- ---------------------------------------------------------------- stepping

local function eatAt(c, r)
    local t = grid[r][c]
    if t ~= "." and t ~= "o" then return false end
    grid[r][c] = " "
    local key = r * COLS + c
    local i = dotAt[key]
    if i then
        local last = #dotList
        local moved = dotList[last]
        dotList[i] = moved
        dotAt[moved.r * COLS + moved.c] = i
        dotList[last] = nil
        dotAt[key] = nil
    end
    dotsLeft, dotsEaten = dotsLeft - 1, dotsEaten + 1
    if t == "." then
        score = score + 10
    else
        score = score + 50
        frightLeft = math.max(1, 7 - math.floor(level / 2)) / TICK
        chainValue = 200
        for i = 1, #ghosts do
            local g = ghosts[i]
            if not g.eaten and g.mode ~= "house" then
                setTarget(g, OPPOSITE[g.dir])       -- they all turn tail
            end
        end
    end
    if dotsEaten == 70 or dotsEaten == 170 then
        fruit = {c = pacStart.c, r = pacStart.r - 3, left = 9 / TICK,
                 value = 100 * level}
    end
    return true
end

local function arrivePac()
    eatAt(pac.c, pac.r)
    if fruit and pac.c == fruit.c and pac.r == fruit.r then
        score = score + fruit.value
        fruit = nil
    end
    -- take the turn the player asked for if it is open, else carry straight on
    local d = DIRS[pac.want]
    if d and openForPac(wrap(pac.c + d.dx), pac.r + d.dy) then
        setTarget(pac, pac.want)
    else
        local s = DIRS[pac.dir]
        if openForPac(wrap(pac.c + s.dx), pac.r + s.dy) then
            setTarget(pac, pac.dir)
        else
            pac.nc, pac.nr = pac.c, pac.r              -- nose against a wall
        end
    end
end

local function stepPac(scale)
    if pac.nc == pac.c and pac.nr == pac.r then
        arrivePac()                                     -- stalled: re-ask
        return
    end
    local sp = SPEED.pac
    local here = grid[pac.r][wrap(pac.c)]
    if here == "." or here == "o" then sp = SPEED.pacEating end
    pac.prog = pac.prog + sp * scale
    if pac.prog >= 100 then
        pac.prog = pac.prog - 100
        pac.c, pac.r = pac.nc, pac.nr
        arrivePac()
    end
end

local function stepGhost(i, g, scale)
    if g.mode == "house" then
        if dotsEaten >= g.spec.release then g.mode = "leaving" end
        return
    end
    if g.mode == "leaving" then
        -- rise out through the door, then join the maze
        if g.r > houseDoor.r - 1 then
            g.prog = g.prog + SPEED.ghost * scale
            if g.prog >= 100 then
                g.prog = g.prog - 100
                if g.c ~= houseDoor.c then
                    g.c = g.c + (g.c < houseDoor.c and 1 or -1)
                else
                    g.r = g.r - 1
                end
            end
            return
        end
        g.mode = "out"
        stand(g, g.c, g.r, "left")
        return
    end

    if g.nc == g.c and g.nr == g.r then setTarget(g, chooseGhostDir(i, g)) end
    g.prog = g.prog + ghostSpeed(g) * scale
    if g.prog >= 100 then
        g.prog = g.prog - 100
        g.c, g.r = g.nc, g.nr
        if g.eaten and g.c == houseMid.c and g.r == houseMid.r then
            g.eaten = false
            g.mode = "leaving"
            g.prog = 0
            return
        end
        setTarget(g, chooseGhostDir(i, g))
    end
end

local function checkCaught()
    for i = 1, #ghosts do
        local g = ghosts[i]
        if g.mode == "out" and not g.eaten
           and g.c == pac.c and g.r == pac.r then
            if frightLeft > 0 then
                g.eaten = true
                score = score + chainValue
                chainValue = math.min(chainValue * 2, 1600)
            else
                lives = lives - 1
                if score > best then best = score end
                state = (lives <= 0) and "over" or "dead"
                return
            end
        end
    end
end

function on.timer()
    flashTick = flashTick + 1
    local scale = elapsed()
    if state == "play" then
        if frightLeft > 0 then
            frightLeft = frightLeft - scale
        else
            modeLeft = modeLeft - scale
            if modeLeft <= 0 and modeIdx <= #SCHEDULE then
                modeIdx = modeIdx + 1
                local nxt = SCHEDULE[modeIdx]
                modeLeft = nxt and (nxt / TICK) or math.huge
                for i = 1, #ghosts do
                    local g = ghosts[i]
                    if g.mode == "out" and not g.eaten then
                        setTarget(g, OPPOSITE[g.dir])
                    end
                end
            end
        end
        if fruit then
            fruit.left = fruit.left - scale
            if fruit.left <= 0 then fruit = nil end
        end

        stepPac(scale)
        checkCaught()
        if state == "play" then
            for i = 1, #ghosts do stepGhost(i, ghosts[i], scale) end
            checkCaught()
        end
        if state == "play" and dotsLeft <= 0 then
            if score > best then best = score end
            state = "clear"
        end
    end
    platform.window:invalidate()
end

-- ---------------------------------------------------------------- drawing

local function ox() return math.floor((platform.window:width() - COLS * TILE) / 2) end
local function oy() return math.floor((platform.window:height() - ROWS * TILE) / 2) end

local function lerp(e)
    -- where to draw: between the tile it left and the one it is heading for
    local f = e.prog / 100
    if math.abs(e.nc - e.c) > 1 then f = 0 end      -- stepping through a tunnel
    return e.c + (e.nc - e.c) * f, e.r + (e.nr - e.r) * f
end

local function px(c) return ox() + (c - 1) * TILE end
local function py(r) return oy() + (r - 1) * TILE end

local function drawWalls(gc)
    gc:setColorRGB(36, 52, 180)
    for i = 1, #wallRuns do
        local w = wallRuns[i]
        gc:fillRect(px(w.c), py(w.r), w.w * TILE, TILE)
    end
end

local function drawDots(gc)
    local x0, y0 = ox(), oy()
    local showBig = (flashTick % 8) < 5
    gc:setColorRGB(250, 240, 190)
    for i = 1, #dotList do
        local d = dotList[i]
        if not d.big then
            gc:fillRect(x0 + (d.c - 1) * TILE + 3, y0 + (d.r - 1) * TILE + 3, 2, 2)
        end
    end
    if showBig then
        gc:setColorRGB(255, 220, 120)
        for i = 1, #dotList do
            local d = dotList[i]
            if d.big then
                gc:fillArc(x0 + (d.c - 1) * TILE + 1, y0 + (d.r - 1) * TILE + 1,
                           TILE - 2, TILE - 2, 0, 360)
            end
        end
    end
end

local function drawPac(gc)
    local c, r = lerp(pac)
    local x, y = ox() + (c - 1) * TILE, oy() + (r - 1) * TILE
    gc:setColorRGB(255, 225, 60)
    local start = ({right = 30, up = 120, left = 210, down = 300})[pac.dir] or 30
    local open = (flashTick % 6 < 3) and 300 or 350
    gc:fillArc(x, y, TILE, TILE, start, open)
end

local function drawGhost(gc, g)
    local c, r = lerp(g)
    if g.mode == "house" then c, r = g.c, g.r end
    local x, y = ox() + (c - 1) * TILE, oy() + (r - 1) * TILE
    if g.eaten then
        gc:setColorRGB(210, 210, 230)
        gc:fillRect(x + 1, y + 2, 2, 2)
        gc:fillRect(x + TILE - 3, y + 2, 2, 2)
        return
    end
    if frightLeft > 0 then
        local ending = frightLeft < (1.5 / TICK)
        if ending and flashTick % 6 < 3 then
            gc:setColorRGB(245, 245, 255)
        else
            gc:setColorRGB(50, 70, 230)
        end
    else
        local col = g.spec.rgb
        gc:setColorRGB(col[1], col[2], col[3])
    end
    gc:fillArc(x, y, TILE, TILE, 0, 180)
    gc:fillRect(x, y + math.floor(TILE / 2), TILE, math.ceil(TILE / 2))
    if frightLeft <= 0 then
        gc:setColorRGB(255, 255, 255)
        gc:fillRect(x + 1, y + 2, 2, 2)
        gc:fillRect(x + TILE - 3, y + 2, 2, 2)
    end
end

local function drawFruit(gc)
    if not fruit then return end
    gc:setColorRGB(225, 60, 60)
    gc:fillArc(px(fruit.c) + 1, py(fruit.r) + 1, TILE - 2, TILE - 2, 0, 360)
    gc:setColorRGB(90, 190, 90)
    gc:fillRect(px(fruit.c) + 3, py(fruit.r), 2, 2)
end

local function banner(gc, line1, line2)
    local W, H = platform.window:width(), platform.window:height()
    local y = oy() + math.floor(ROWS * TILE * 0.58)
    gc:setColorRGB(0, 0, 0)
    gc:fillRect(ox(), y - 13, COLS * TILE, 30)
    gc:setFont("sansserif", "b", 10)
    gc:setColorRGB(255, 230, 90)
    gc:drawString(line1, ox() + (COLS * TILE - gc:getStringWidth(line1)) / 2, y - 10, "top")
    if line2 then
        gc:setFont("sansserif", "r", 8)
        gc:setColorRGB(235, 235, 245)
        gc:drawString(line2, ox() + (COLS * TILE - gc:getStringWidth(line2)) / 2, y + 3, "top")
    end
end

function on.paint(gc)
    local W, H = platform.window:width(), platform.window:height()
    gc:setColorRGB(0, 0, 0)
    gc:fillRect(0, 0, W, H)

    drawWalls(gc)
    drawDots(gc)
    drawFruit(gc)
    for i = 1, #ghosts do drawGhost(gc, ghosts[i]) end
    if state ~= "over" and state ~= "dead" then drawPac(gc) end

    -- the margins either side of the maze carry the score
    gc:setFont("sansserif", "b", 8)
    gc:setColorRGB(240, 240, 250)
    gc:drawString("SCORE", 3, oy(), "top")
    gc:setFont("sansserif", "b", 10)
    gc:drawString(tostring(score), 3, oy() + 11, "top")
    gc:setFont("sansserif", "r", 7)
    gc:setColorRGB(170, 170, 190)
    gc:drawString("BEST", 3, oy() + 30, "top")
    gc:drawString(tostring(best), 3, oy() + 39, "top")
    gc:drawString(scattering() and "scatter" or "chase", 3, oy() + 58, "top")
    gc:setColorRGB(200, 200, 150)
    gc:drawString("SPEED", 3, oy() + 76, "top")
    gc:drawString(SPEED_NAMES[speedIdx], 3, oy() + 85, "top")
    gc:drawString("+ / -", 3, oy() + 97, "top")

    local rx = ox() + COLS * TILE + 6
    gc:setFont("sansserif", "b", 8)
    gc:setColorRGB(240, 240, 250)
    gc:drawString("LVL " .. level, rx, oy(), "top")
    gc:setColorRGB(255, 225, 60)
    for i = 1, lives do
        gc:fillArc(rx, oy() + 12 + (i - 1) * 10, 8, 8, 30, 300)
    end
    gc:setFont("sansserif", "r", 7)
    gc:setColorRGB(150, 150, 170)
    gc:drawString("P=pause", rx - 2, oy() + ROWS * TILE - 10, "top")

    if state == "ready" then
        banner(gc, "READY", "Enter to start, +/- speed")
    elseif state == "paused" then
        banner(gc, "Paused", "P to carry on")
    elseif state == "dead" then
        banner(gc, "Caught!", lives .. " left -- Enter")
    elseif state == "clear" then
        banner(gc, "Level " .. level .. " cleared", "Enter for the next")
    elseif state == "over" then
        banner(gc, "Game over -- " .. score, "Enter for a new game")
    end
end

-- ---------------------------------------------------------------- input

local function steer(dir)
    if state == "play" then pac.want = dir end
end

function on.arrowLeft()  steer("left")  end
function on.arrowRight() steer("right") end
function on.arrowUp()    steer("up")    end
function on.arrowDown()  steer("down")  end
function on.arrowKey(key) if DIRS[key] then steer(key) end end

function on.enterKey()
    if state == "ready" then
        state = "play"
    elseif state == "dead" then
        placeActors()
        state = "ready"
    elseif state == "clear" then
        nextLevel()
    elseif state == "over" then
        newGame()
    end
    platform.window:invalidate()
end

function on.charIn(ch)
    if ch == "p" or ch == "P" then
        if state == "play" then state = "paused"
        elseif state == "paused" then state = "play" end
    elseif ch == "4" then steer("left")
    elseif ch == "6" then steer("right")
    elseif ch == "8" then steer("up")
    elseif ch == "2" then steer("down")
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
