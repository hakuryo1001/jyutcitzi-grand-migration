-- Claim an apostrophe-joined spelling plus at least one trailing x as one
-- segment, so the delimiter does not split the linear semanophore span.
-- Return false after a claim: this round stops, and abc_segmentor does not
-- add a second span of the same range. Any other input returns true so the
-- later segmentors run. Keys with no x stay on today's phrase segmentation.
-- Wired as: lua_segmentor@jcz_linear_span ahead of abc_segmentor, johab only.

local enc = require("jcz_encode")

local function span_end(input, start)
  -- start is a 0-based byte offset. The spelling is ASCII.
  local rest = input:sub(start + 1)
  if rest == "" or rest:find("%s") then
    return nil
  end
  local stem, n_x = enc.split_suffix(rest)
  if n_x < 1 or not stem:find("'", 1, true) then
    return nil
  end
  if stem:find("[^a-z']") or stem:find("''", 1, true) then
    return nil
  end
  if stem:sub(1, 1) == "'" or stem:sub(-1) == "'" then
    return nil
  end
  local count = 0
  for piece in stem:gmatch("[^']+") do
    local parses = enc.parse_syllable(piece, true)
    if not parses or #parses == 0 then
      return nil
    end
    count = count + 1
  end
  if count < 2 then
    return nil
  end
  return start + #rest
end

local function segment(segmentation, _env)
  local input = segmentation.input or ""
  local start = segmentation:get_current_start_position()
  local finish = span_end(input, start)
  if not finish or finish <= start then
    return true
  end
  local seg = Segment(start, finish)
  if Set then
    seg.tags = Set({ "abc" })
  end
  if segmentation:add_segment(seg) then
    return false
  end
  return true
end

return { func = segment }
