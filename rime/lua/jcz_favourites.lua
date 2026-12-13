-- Exact-code favourites from jcz_johab.favourites.dict.yaml.
-- File order is menu order. The filter yields type jcz_favourite first.
-- Wired as: lua_translator@jcz_favourites ahead of lua_translator@jcz_spell.
-- Reads the yaml beside this module (repo rime/ or the Rime user folder).
-- Does not use Memory: Squirrel / librime 1.7.3 has none.

local DICT_NAME = "jcz_johab.favourites.dict.yaml"

local function dict_path()
  local src = debug.getinfo(1, "S").source or ""
  if src:sub(1, 1) == "@" then
    src = src:sub(2)
  end
  local dir = src:match("^(.*)[/\\]lua[/\\][^/\\]+$")
  if not dir or dir == "" then
    return nil
  end
  return dir .. "/" .. DICT_NAME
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
end

local function fini(env)
  env.by_code = nil
end

local function translate(input, seg, env)
  if not input or input == "" then
    return
  end
  local rows = env.by_code and env.by_code[input]
  if not rows then
    return
  end
  local seen = {}
  local start_pos, end_pos = seg.start, seg._end
  for _, text in ipairs(rows) do
    if not seen[text] then
      seen[text] = true
      yield(Candidate("jcz_favourite", start_pos, end_pos, text, ""))
    end
  end
end

return { init = init, func = translate, fini = fini, load_rows = load_rows }
