-- Muncher -- a maze-chase game for the TI-Nspire CX / CX II.
--
-- Arrows steer, P pauses, Enter restarts after a game over.
-- Eat every dot to clear the level.  The big pellets in the corners turn the
-- chasers blue for a while; catch one then and it is worth 200.
--
-- Written for the stock Lua runtime: no Ndless, no libraries.  The Nspire
-- reports key presses but never key releases, so the muncher keeps travelling
-- in its current heading and an arrow only changes that heading -- which is
-- how this kind of game wants to play anyway.

local MAZE = {
    "###################",
    "#........#........#",
    "#o##.###.#.###.##o#",
    "#.................#",
    "#.##.##.###.##.##.#",
    "#......#...#......#",
    "####.#.#.#.#.#.####",
    "#....#..GGG..#....#",
    "#.##.#.#####.#.##.#",
    "#........P........#",
    "#o##.###.#.###.##o#",
    "#.................#",
    "###################",
}

local COLS, ROWS = #MAZE[1], #MAZE
local TILE = 16
local BAR = 16                      -- height of the score strip

local DIRS = {
    up    = {dx =  0, dy = -1},
    down  = {dx =  0, dy =  1},
    left  = {dx = -1, dy =  0},
    right = {dx =  1, dy =  0},
}
local DIRNAMES = {"up", "down", "left", "right"}
local OPPOSITE = {up = "down", down = "up", left = "right", right = "left"}

local GHOST_COLOUR = {{220, 60, 60}, {240, 150, 40}, {120, 200, 240}}

local grid                 -- grid[r][c] = "#" wall, "." dot, "o" pellet, " "
local player, ghosts
local score, lives, level, dotsLeft
local state                -- "play", "dead", "over", "clear", "paused"
local frightened, tick, startCell, ghostHome

local function passable(c, r)
    if r < 1 or r > ROWS or c < 1 or c > COLS then return false end
    return grid[r][c] ~= "#"
end

local function loadMaze()
    grid, startCell, ghostHome, dotsLeft = {}, nil, {}, 0
    for r = 1, ROWS do
        grid[r] = {}
        for c = 1, COLS do
            local ch = MAZE[r]:sub(c, c)
            if ch == "P" then
                startCell = {c = c, r = r}
                ch = " "
            elseif ch == "G" then
                ghostHome[#ghostHome + 1] = {c = c, r = r}
                ch = " "
            end
            if ch == "." or ch == "o" then dotsLeft = dotsLeft + 1 end
            grid[r][c] = ch
        end
    end
end

local function placeActors()
    player = {c = startCell.c, r = startCell.r, dir = "left", want = "left"}
    ghosts = {}
    for i = 1, #ghostHome do
        ghosts[i] = {
            c = ghostHome[i].c,
            r = ghostHome[i].r,
            dir = DIRNAMES[1 + (i % 4)],
            eaten = false,
        }
    end
    frightened = 0
end

local function newGame()
    score, lives, level = 0, 3, 1
    loadMaze()
    placeActors()
    state, tick = "play", 0
end

local function nextLevel()
    level = level + 1
    loadMaze()
    placeActors()
    state = "play"
end

-- how fast the ghosts step, in player ticks: they get keener each level
local function ghostPeriod()
    if frightened > 0 then return 3 end
    if level >= 4 then return 1 end
    return 2
end

local function step(cell, dir)
    local d = DIRS[dir]
    return cell.c + d.dx, cell.r + d.dy
end

local function moveplayer()
    if passable(step(player, player.want)) then player.dir = player.want end
    local nc, nr = step(player, player.dir)
    if not passable(nc, nr) then return end
    player.c, player.r = nc, nr

    local here = grid[nr][nc]
    if here == "." then
        grid[nr][nc] = " "
        score = score + 10
        dotsLeft = dotsLeft - 1
    elseif here == "o" then
        grid[nr][nc] = " "
        score = score + 50
        dotsLeft = dotsLeft - 1
        frightened = 45
        for i = 1, #ghosts do ghosts[i].eaten = false end
    end
end

local function dist(c1, r1, c2, r2)
    local dc, dr = c1 - c2, r1 - r2
    return dc * dc + dr * dr
end

local function moveGhost(g)
    if g.eaten then
        -- drift back towards the pen, then wake up there
        if g.c == g.home.c and g.r == g.home.r then g.eaten = false end
    end
    local target = g.eaten and g.home or player
    local best, bestScore = nil, nil
    local options = {}
    for i = 1, #DIRNAMES do
        local d = DIRNAMES[i]
        local nc, nr = step(g, d)
        if passable(nc, nr) and d ~= OPPOSITE[g.dir] then
            options[#options + 1] = d
        end
    end
    if #options == 0 then
        -- a dead end: turning back is the only move
        g.dir = OPPOSITE[g.dir]
        if passable(step(g, g.dir)) then g.c, g.r = step(g, g.dir) end
        return
    end
    -- mostly chase, sometimes wander, and flee while frightened
    if frightened > 0 and not g.eaten then
        for i = 1, #options do
            local nc, nr = step(g, options[i])
            local s = -dist(nc, nr, target.c, target.r)
            if bestScore == nil or s < bestScore then best, bestScore = options[i], s end
        end
    elseif math.random(100) <= 22 then
        best = options[math.random(#options)]
    else
        for i = 1, #options do
            local nc, nr = step(g, options[i])
            local s = dist(nc, nr, target.c, target.r)
            if bestScore == nil or s < bestScore then best, bestScore = options[i], s end
        end
    end
    g.dir = best or options[1]
    g.c, g.r = step(g, g.dir)
end

local function collide()
    for i = 1, #ghosts do
        local g = ghosts[i]
        if g.c == player.c and g.r == player.r then
            if g.eaten then
                -- already heading home, walk through it
            elseif frightened > 0 then
                g.eaten = true
                score = score + 200
            else
                lives = lives - 1
                state = (lives <= 0) and "over" or "dead"
                return
            end
        end
    end
end

function on.timer()
    if state == "paused" then return end
    if state == "play" then
        tick = tick + 1
        moveplayer()
        collide()
        if state == "play" then
            if tick % ghostPeriod() == 0 then
                for i = 1, #ghosts do
                    ghosts[i].home = ghostHome[i]
                    moveGhost(ghosts[i])
                end
                collide()
            end
            if frightened > 0 then frightened = frightened - 1 end
            if dotsLeft <= 0 then state = "clear" end
        end
    end
    platform.window:invalidate()
end

local function ox()
    return math.floor((platform.window:width() - COLS * TILE) / 2)
end

local function oy()
    return BAR + math.floor((platform.window:height() - BAR - ROWS * TILE) / 2)
end

local function drawMaze(gc)
    local x0, y0 = ox(), oy()
    for r = 1, ROWS do
        for c = 1, COLS do
            local ch = grid[r][c]
            local x, y = x0 + (c - 1) * TILE, y0 + (r - 1) * TILE
            if ch == "#" then
                gc:setColorRGB(40, 60, 190)
                gc:fillRect(x + 1, y + 1, TILE - 2, TILE - 2)
            elseif ch == "." then
                gc:setColorRGB(250, 240, 180)
                gc:fillRect(x + TILE / 2 - 1, y + TILE / 2 - 1, 3, 3)
            elseif ch == "o" then
                gc:setColorRGB(255, 220, 90)
                gc:fillArc(x + 3, y + 3, TILE - 6, TILE - 6, 0, 360)
            end
        end
    end
end

local function drawPlayer(gc)
    local x = ox() + (player.c - 1) * TILE + 2
    local y = oy() + (player.r - 1) * TILE + 2
    local s = TILE - 4
    gc:setColorRGB(255, 225, 60)
    -- a wedge of mouth, opening towards the way of travel
    local start = ({right = 30, up = 120, left = 210, down = 300})[player.dir] or 30
    local open = (tick % 2 == 0) and 300 or 350
    gc:fillArc(x, y, s, s, start, open)
end

local function drawGhost(gc, g, i)
    local x = ox() + (g.c - 1) * TILE + 2
    local y = oy() + (g.r - 1) * TILE + 2
    local s = TILE - 4
    if g.eaten then
        gc:setColorRGB(120, 120, 120)
    elseif frightened > 0 then
        gc:setColorRGB(60, 80, 230)
    else
        local col = GHOST_COLOUR[1 + ((i - 1) % #GHOST_COLOUR)]
        gc:setColorRGB(col[1], col[2], col[3])
    end
    gc:fillArc(x, y, s, s, 0, 180)
    gc:fillRect(x, y + s / 2, s, s / 2)
    gc:setColorRGB(255, 255, 255)
    gc:fillRect(x + 2, y + s / 2 - 3, 3, 3)
    gc:fillRect(x + s - 5, y + s / 2 - 3, 3, 3)
end

local function centred(gc, text, dy)
    local W, H = platform.window:width(), platform.window:height()
    local w = gc:getStringWidth(text)
    gc:drawString(text, (W - w) / 2, H / 2 + dy, "middle")
end

function on.paint(gc)
    local W, H = platform.window:width(), platform.window:height()
    gc:setColorRGB(0, 0, 0)
    gc:fillRect(0, 0, W, H)

    drawMaze(gc)
    for i = 1, #ghosts do drawGhost(gc, ghosts[i], i) end
    if state ~= "over" then drawPlayer(gc) end

    gc:setFont("sansserif", "b", 10)
    gc:setColorRGB(255, 255, 255)
    gc:drawString("SCORE " .. score, 4, 1, "top")
    gc:drawString("LVL " .. level, W / 2 - 18, 1, "top")
    gc:setColorRGB(255, 225, 60)
    for i = 1, lives do
        gc:fillArc(W - 14 * i, 3, 10, 10, 30, 300)
    end

    if state == "paused" or state == "dead" or state == "over" or state == "clear" then
        gc:setColorRGB(0, 0, 0)
        gc:fillRect(0, H / 2 - 24, W, 48)
        gc:setColorRGB(255, 255, 255)
        gc:setFont("sansserif", "b", 12)
        if state == "paused" then
            centred(gc, "Paused", -6)
            centred(gc, "P to carry on", 12)
        elseif state == "dead" then
            centred(gc, "Caught!  " .. lives .. " left", -6)
            centred(gc, "Enter to carry on", 12)
        elseif state == "clear" then
            centred(gc, "Level " .. level .. " cleared", -6)
            centred(gc, "Enter for the next one", 12)
        else
            centred(gc, "Game over -- " .. score, -6)
            centred(gc, "Enter for a new game", 12)
        end
    end
end

function on.arrowKey(key)
    if state == "play" and DIRS[key] then player.want = key end
end
function on.arrowLeft()  if state == "play" then player.want = "left"  end end
function on.arrowRight() if state == "play" then player.want = "right" end end
function on.arrowUp()    if state == "play" then player.want = "up"    end end
function on.arrowDown()  if state == "play" then player.want = "down"  end end

function on.enterKey()
    if state == "dead" then
        placeActors()
        state = "play"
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
    elseif ch == "4" then on.arrowLeft()
    elseif ch == "6" then on.arrowRight()
    elseif ch == "8" then on.arrowUp()
    elseif ch == "2" then on.arrowDown()
    end
    platform.window:invalidate()
end

function on.resize(w, h)
    platform.window:invalidate()
end

newGame()
timer.start(0.13)
