-- After a character is committed, typing that same character again keeps it
-- and offers 々 on the next row. The mark stands for the whole previous
-- grapheme: a Johab seat (tone and radical pair included) or one Honzi.
-- Wired as: lua_filter@jcz_repeat after jcz_wrap_filter.

local MARK = "\u{3005}"
local COMMENT = "同前"

local TONE = {
  [0x0315] = true,
  [0x0301] = true,
  [0x0300] = true,
  [0x0308] = true,
  [0x030B] = true,
  [0x3099] = true,
  [0x0304] = true,
  [0x030E] = true,
}

local SEL_LO = 0xE0100
local SEL_HI = 0xE01EF
local CONT_LO = 0xE0102

local function codepoints(text)
  local cps = {}
  if not text or text == "" or not utf8 or not utf8.codes then
    return cps
  end
  for _, cp in utf8.codes(text) do
    cps[#cps + 1] = cp
  end
  return cps
end

local function last_grapheme(text)
  local cps = codepoints(text)
  local n = #cps
  if n == 0 then
    return nil
  end
  local i = n
  if i >= 2 then
    local head, tail = cps[i - 1], cps[i]
    if (head == SEL_LO or head == SEL_LO + 1)
        and tail >= SEL_LO and tail <= SEL_HI then
      i = i - 2
    end
  end
  if i >= 1 and TONE[cps[i]] then
    i = i - 1
  end
  while i >= 1 and cps[i] >= CONT_LO and cps[i] <= SEL_HI do
    i = i - 1
  end
  if i < 1 then
    return nil
  end
  local parts = {}
  for j = i, n do
    parts[#parts + 1] = utf8.char(cps[j])
  end
  return table.concat(parts)
end

local function commit_text(env)
  local engine = env and env.engine
  local ctx = engine and engine.context
  local hist = ctx and ctx.commit_history
  if not hist or not hist.empty or hist:empty() then
    return nil
  end
  local rec = hist:back()
  if not rec then
    return nil
  end
  return rec.text
end

local function filter(input, env)
  local prev = last_grapheme(commit_text(env))
  local offered = false
  for cand in input:iter() do
    yield(cand)
    if not offered and prev and cand.text == prev then
      offered = true
      yield(Candidate(
        "repeat",
        cand.start or 0,
        cand._end or cand.finish or 0,
        MARK,
        COMMENT
      ))
    end
  end
end

return filter
