-- Exact-code favourites from jcz_johab.favourites.dict.yaml.
-- File order is menu order. The filter yields type jcz_favourite first.
-- Wired as: lua_translator@jcz_favourites ahead of lua_translator@jcz_spell.
-- Spaced / apostrophe keys (gi gat, gi'gat) match the same code as gigat via
-- lua_segmentor@jcz_favourite_span (same module; see rime.lua).
-- Does not use Memory: Squirrel / librime 1.7.3 has none.

local DICT_NAME = "jcz_johab.favourites.dict.yaml"

local function path_readable(path)
  if not path or path == "" then
    return false
  end
  local f = io.open(path, "r")
  if not f then
    return false
  end
  f:close()
  return true
end

local function dict_path()
  local candidates = {}
  local src = debug.getinfo(1, "S").source or ""
  if src:sub(1, 1) == "@" then
    src = src:sub(2)
  end
  local dir = src:match("^(.*)[/\\]lua[/\\][^/\\]+$")
  if dir and dir ~= "" then
    candidates[#candidates + 1] = dir .. "/" .. DICT_NAME
  end
  -- Squirrel often loads lua/jcz_favourites.lua with a relative source path,
  -- so debug.getinfo never yields the user folder. Always try the macOS
  -- default, and rime_api when the host exposes it.
  if rime_api and rime_api.get_user_data_dir then
    local user = rime_api.get_user_data_dir()
    if user and user ~= "" then
      candidates[#candidates + 1] = user .. "/" .. DICT_NAME
    end
  end
  local home = os.getenv("HOME")
  if home and home ~= "" then
    candidates[#candidates + 1] = home .. "/Library/Rime/" .. DICT_NAME
  end
  candidates[#candidates + 1] = DICT_NAME
  for _, path in ipairs(candidates) do
    if path_readable(path) then
      return path
    end
  end
  return candidates[1]
end

local function load_rows(path)
  local by_code = {}
  if not path then
    return by_code
  end
  local f = io.open(path, "r")
  if not f then
    return by_code
  end
  local body = false
  for raw_line in f:lines() do
    local line = raw_line:gsub("\r$", "")
    if not body then
      if line == "..." then
        body = true
      end
    else
      local trimmed = line:match("^%s*(.-)%s*$") or ""
      if trimmed ~= "" and trimmed:sub(1, 1) ~= "#" then
        local text, code = line:match("^([^\t]*)\t([^\t]*)")
        if text and code then
          text = text:match("^%s*(.-)%s*$") or ""
          code = code:match("^%s*(.-)%s*$") or ""
          if text ~= "" and code ~= "" then
            local list = by_code[code]
            if not list then
              list = {}
              by_code[code] = list
            end
            list[#list + 1] = text
          end
        end
      end
    end
  end
  f:close()
  return by_code
end

local function init(env)
  local path = env and env.favourites_path or dict_path()
  env.by_code = load_rows(path)
  env.favourites_loaded_path = path
end

local function fini(env)
  env.by_code = nil
  env.favourites_loaded_path = nil
end

-- Spaces and apostrophes are syllable delimiters. "gi gat" is the same
-- favourite as "gigat". The code in the table stays written together.
local function flatten_code(raw)
  if not raw or raw == "" then
    return nil
  end
  local flat = raw:gsub("[ ']", "")
  if flat == "" or flat == raw then
    return nil
  end
  return flat
end

local function rows_for(env, code)
  local by_code = env.by_code
  if not by_code or not code or code == "" then
    return nil
  end
  local rows = by_code[code]
  if rows then
    return rows
  end
  local flat = flatten_code(code)
  if flat then
    return by_code[flat]
  end
  return nil
end

local function translate(input, seg, env)
  if not input or input == "" then
    return
  end
  local rows = rows_for(env, input)
  if not rows then
    return
  end
  local start_pos, end_pos = seg.start, seg._end
  local seen = {}
  for _, text in ipairs(rows) do
    if not seen[text] then
      seen[text] = true
      yield(Candidate("jcz_favourite", start_pos, end_pos, text, ""))
    end
  end
end

-- Claim "gigat", "gi gat", or "gi'gat" as one segment when that flattened
-- spelling is a favourites code, so abc_segmentor does not split on space.
local function span_end(input, start, by_code)
  if not by_code then
    return nil
  end
  local rest = input:sub(start + 1)
  if rest == "" or rest:find("%s%s") then
    return nil
  end
  if by_code[rest] then
    return start + #rest
  end
  local flat = flatten_code(rest)
  if flat and by_code[flat] then
    return start + #rest
  end
  return nil
end

local function segment(segmentation, env)
  local input = segmentation.input or ""
  local start = segmentation:get_current_start_position()
  local finish = span_end(input, start, env and env.by_code)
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

return {
  init = init,
  func = translate,
  fini = fini,
  load_rows = load_rows,
  segment = segment,
  dict_path = dict_path,
}
