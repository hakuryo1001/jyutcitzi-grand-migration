-- Reorder syllable-menu candidates from jcz_favourites + jcz_spell + script_translator.
-- Favourites (exact code in jcz_johab.favourites.dict.yaml) come first.
-- With wraps: favourites → wraps → composed → linear → honzi.
-- Without wraps: favourites → composed → linear → honzi.
-- A favourites row wins dedupe over a later copy of the same text.
-- A jcz_spell / jcz_wrap / jcz_linear candidate wins dedupe over a dictionary
-- row with the same text. Drops dictionary jyutcitzi when jcz_spell ran.
-- Wired as: lua_filter@jcz_wrap_filter in jcz_johab / jcz_johab_ids schemas.

local ZWJ = "\u{200d}"
local DED_J = "\u{10F056}"

local function is_johab_zwj(text)
  if not text then
    return false
  end
  return text:find(ZWJ, 1, true) ~= nil or text:find(DED_J, 1, true) ~= nil
end

local function has_cjk_ids(text)
  if not text or #text == 0 then
    return false
  end
  local b1, b2, b3 = text:byte(1, 3)
  return b1 == 0xE2 and b2 == 0xBF and b3 and b3 >= 0xB0 and b3 <= 0xBB
end

local function has_spua_b(text)
  if not text or #text == 0 then
    return false
  end
  if utf8 and utf8.codes then
    for _, cp in utf8.codes(text) do
      if cp >= 0x100000 and cp <= 0x10FFFF then
        return true
      end
    end
    return false
  end
  local i = 1
  local n = #text
  while i <= n do
    local b1 = text:byte(i)
    if b1 >= 0xF0 and b1 <= 0xF4 and i + 3 <= n then
      local b2, b3, b4 = text:byte(i + 1, i + 3)
      local cp = ((b1 % 8) * 0x40000)
        + ((b2 % 64) * 0x1000)
        + ((b3 % 64) * 0x40)
        + (b4 % 64)
      if cp >= 0x100000 and cp <= 0x10FFFF then
        return true
      end
      i = i + 4
    elseif b1 >= 0xE0 and i + 2 <= n then
      i = i + 3
    elseif b1 >= 0xC0 and i + 1 <= n then
      i = i + 2
    else
      i = i + 1
    end
  end
  return false
end

local function is_jyutcitzi(text)
  return is_johab_zwj(text) or has_cjk_ids(text) or has_spua_b(text)
end

local function has_tone_mark(text)
  if not text or not utf8 or not utf8.codes then
    return false
  end
  local tones = {
    [0x0315] = true,
    [0x0301] = true,
    [0x0300] = true,
    [0x0308] = true,
    [0x030B] = true,
    [0x3099] = true,
    [0x0304] = true,
    [0x030E] = true,
  }
  for _, cp in utf8.codes(text) do
    if tones[cp] then
      return true
    end
  end
  return false
end

local function is_jcz_type(typ)
  return typ == "jcz_spell" or typ == "jcz_wrap" or typ == "jcz_linear"
end

-- U+2FF0–U+2FFB are not in the johab face, so they draw as a dotted box.
local function strip_idc(text)
  if not text or text == "" or not utf8 or not utf8.codes then
    return text
  end
  local parts = {}
  local dropped = false
  for _, cp in utf8.codes(text) do
    if cp >= 0x2FF0 and cp <= 0x2FFB then
      dropped = true
    else
      parts[#parts + 1] = utf8.char(cp)
    end
  end
  if not dropped then
    return text
  end
  return table.concat(parts)
end

local function retarget(cand, text)
  if text == cand.text then
    return cand
  end
  return Candidate(
    cand.type or "",
    cand.start or 0,
    cand._end or 0,
    text,
    cand.comment or ""
  )
end

local function filter(input, env)
  local chosen = {}
  local order = {}
  local spell_active = false

  for original in input:iter() do
    local raw = original.text
    local text = strip_idc(raw)
    local cand = retarget(original, text)
    if raw then
      local typ = cand.type or ""
      local is_jcz = is_jcz_type(typ)
      local pinned = typ == "jcz_favourite"
      if typ == "jcz_spell" then
        spell_active = true
      end
      local prev = chosen[text]
      if not prev then
        chosen[text] = { cand = cand, is_jcz = is_jcz, raw = raw, pinned = pinned }
        order[#order + 1] = text
      elseif prev.pinned then
        -- The favourites table stays ahead of a later copy of the same text.
      elseif pinned then
        chosen[text] = { cand = cand, is_jcz = false, raw = raw, pinned = true }
      elseif is_jcz and not prev.is_jcz then
        chosen[text] = { cand = cand, is_jcz = true, raw = raw, pinned = false }
      end
    end
  end

  local favourites = {}
  local composed = {}
  local wraps_plain = {}
  local wraps_toned = {}
  local linear = {}
  local dict_jcz = {}
  local other = {}

  for _, text in ipairs(order) do
    local entry = chosen[text]
    local cand = entry.cand
    local typ = cand.type or ""
    local raw = entry.raw or text
    if typ == "jcz_favourite" then
      favourites[#favourites + 1] = cand
    elseif typ == "jcz_linear" then
      linear[#linear + 1] = cand
    elseif typ == "jcz_wrap" then
      if has_tone_mark(text) then
        wraps_toned[#wraps_toned + 1] = cand
      else
        wraps_plain[#wraps_plain + 1] = cand
      end
    elseif typ == "jcz_spell" then
      spell_active = true
      composed[#composed + 1] = cand
    elseif is_jyutcitzi(raw) then
      dict_jcz[#dict_jcz + 1] = cand
    else
      other[#other + 1] = cand
    end
  end

  for _, c in ipairs(favourites) do
    yield(c)
  end
  -- x present: wraps first (classical-dual wraps already lead in translator).
  if #wraps_plain > 0 or #wraps_toned > 0 then
    for _, c in ipairs(wraps_plain) do
      yield(c)
    end
    for _, c in ipairs(wraps_toned) do
      yield(c)
    end
    for _, c in ipairs(composed) do
      yield(c)
    end
  else
    for _, c in ipairs(composed) do
      yield(c)
    end
  end
  for _, c in ipairs(linear) do
    yield(c)
  end
  -- Exact-syllable menu: hide dictionary jyutcitzi (lettered / compounds).
  -- Phrases with no jcz_spell hit keep their dictionary jyutcitzi.
  if not spell_active then
    for _, c in ipairs(dict_jcz) do
      yield(c)
    end
  end
  for _, c in ipairs(other) do
    yield(c)
  end
end

return filter
