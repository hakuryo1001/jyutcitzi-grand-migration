-- Exact-syllable translator. Classical dual first. With x: wraps of that
-- dual, then other wraps, then bare composed, then linear. v narrows tones.
-- N x's pick wrap_families[N]. Composed johab commits a seat when one exists.
-- Linear semanophores are the real radical, one full glyph, before or after
-- the letters (family.side). An apostrophe-joined key plus x is one span.
-- Wired as: lua_translator@jcz_spell ahead of script_translator.

local enc = require("jcz_encode")
local D = enc.data

local function comment_wrap(wrap, _radical, _idc)
  -- Family name only. The candidate text is the composed wrap; do not append
  -- IDC + radical (U+2FF0 is missing from the johab face → dotted box + jumble).
  return wrap or ""
end

local function toneless_linear(parse)
  return enc.to_johab_linear({
    onset = parse.onset,
    nucleus = parse.nucleus,
    coda = parse.coda,
    tone = "",
    is_syllabic = parse.is_syllabic,
    kind = parse.kind,
  })
end

local function yield_linear_with_family(body, family, start_pos, end_pos, seen)
  if not body or body == "" then
    return
  end
  if family then
    local side = family.side
    if side ~= "front" and side ~= "end" then
      error("wrap family " .. (family.wrap or "?") .. " has no linear side")
    end
    for _, w in ipairs(family.items or {}) do
      local text = side == "front" and (w.char .. body) or (body .. w.char)
      if not seen[text] then
        seen[text] = true
        yield(Candidate("jcz_linear", start_pos, end_pos, text, "linear"))
      end
    end
  end
  if not seen[body] then
    seen[body] = true
    yield(Candidate("jcz_linear", start_pos, end_pos, body, "linear"))
  end
end

local function is_spua_or_ids(text)
  if not text or #text == 0 then
    return false
  end
  if text:find(D.ZWJ, 1, true) or text:find("\u{200D}", 1, true) then
    return true
  end
  local b1, b2, b3 = text:byte(1, 3)
  if b1 == 0xE2 and b2 == 0xBF and b3 and b3 >= 0xB0 and b3 <= 0xBB then
    return true
  end
  if utf8 and utf8.codes then
    for _, cp in utf8.codes(text) do
      if cp >= 0x100000 and cp <= 0x10FFFF then
        return true
      end
    end
  end
  return false
end

local function lookup_honzi(env, code, start_pos, end_pos, seen)
  local mem = env.mem
  if not mem then
    return
  end
  -- exact match only
  if mem:dict_lookup(code, false, 64) then
    for entry in mem:iter_dict() do
      local text = entry.text
      if text and not is_spua_or_ids(text) and not seen[text] then
        seen[text] = true
        yield(Candidate("hanzi", start_pos, end_pos, text, code))
      end
    end
  end
end

local function prefer_classical(parses)
  local classed, rest = {}, {}
  for _, p in ipairs(parses) do
    if enc.family(p) == "classical" then
      classed[#classed + 1] = p
    else
      rest[#rest + 1] = p
    end
  end
  local out = {}
  for _, p in ipairs(classed) do
    out[#out + 1] = p
  end
  for _, p in ipairs(rest) do
    out[#out + 1] = p
  end
  return out
end

local function init(env)
  local sid = ""
  if env.engine and env.engine.schema then
    sid = env.engine.schema.schema_id or ""
  end
  env.ids_mode = sid == "jcz_johab_ids"
  -- librime 1.7.3 (Squirrel) has no Memory; honzi then comes from script_translator.
  if Memory then
    env.mem = Memory(env.engine, env.engine.schema)
  else
    env.mem = nil
  end
end

local function fini(env)
  env.mem = nil
end

local function translate(input, seg, env)
  if not input or input == "" then
    return
  end
  -- A space confirms. An apostrophe joins syllables into one linear span.
  if input:find("%s") then
    return
  end

  local stem, n_x, n_v = enc.split_suffix(input)
  if stem == "" then
    return
  end
  -- Cantonese IME offers tones 1–6. Digits 7 and 8 are not Cantonese tones.
  if n_v > 6 or stem:match("[78]$") then
    return
  end

  local start_pos, end_pos = seg.start, seg._end
  local ids_mode = env.ids_mode
  local families = D.wrap_families or {}
  local family = (n_x >= 1 and n_x <= #families) and families[n_x] or nil

  if stem:find("'", 1, true) then
    -- One radical for the whole string. IDS stays composed-only.
    if ids_mode or n_x < 1 then
      return
    end
    if stem:find("''", 1, true) or stem:sub(1, 1) == "'" or stem:sub(-1) == "'" then
      return
    end
    local chosen = {}
    for piece in stem:gmatch("[^']+") do
      local piece_parses = prefer_classical(enc.parse_syllable(piece, true))
      if #piece_parses == 0 then
        return
      end
      chosen[#chosen + 1] = piece_parses[1]
    end
    if #chosen < 2 then
      return
    end
    local parts = {}
    for _, p in ipairs(chosen) do
      parts[#parts + 1] = toneless_linear(p)
    end
    yield_linear_with_family(table.concat(parts), family, start_pos, end_pos, {})
    return
  end

  local parses = prefer_classical(enc.parse_syllable(stem, true))
  if #parses == 0 then
    return
  end

  local seen = {}

  local tone_lo, tone_hi = nil, nil
  if n_v > 0 then
    tone_lo = n_v
    tone_hi = 6
    if tone_lo > tone_hi then
      return
    end
  end

  -- Collect composed (classical first). Yield order depends on whether x
  -- asked for wraps: wraps of the classical base, then other wraps, then
  -- bare composed, then linear, then honzi.
  local composed_bases = {}
  local composed_cands = {}
  local function emit_composed(parse, comment)
    local text
    local wrap_base
    if ids_mode then
      -- Letters and, when a tone was asked for, the Mn mark. No IDC.
      text = enc.to_johab_linear(parse)
      wrap_base = text
    else
      text = enc.to_johab_commit(parse)
      wrap_base = text
    end
    if not seen[text] then
      seen[text] = true
      composed_cands[#composed_cands + 1] = Candidate(
        "jcz_spell", start_pos, end_pos, text, comment or ""
      )
    end
    if not seen["__base:" .. wrap_base] then
      seen["__base:" .. wrap_base] = true
      composed_bases[#composed_bases + 1] = { base = wrap_base, tone = parse.tone }
    end
  end

  if not tone_lo then
    for _, p in ipairs(parses) do
      emit_composed(p, "")
    end
  else
    for t = tone_lo, tone_hi do
      local digit = tostring(t)
      for _, p in ipairs(parses) do
        emit_composed(enc.with_tone(p, digit), digit)
      end
    end
  end

  -- Semanophore wraps. n_x picks wrap_families[n_x] (1 = first family).
  local wrap_cands = {}
  if family then
    local wraps = family.items or {}
    local wrap_name = family.wrap or ""
    for _, item in ipairs(composed_bases) do
      local base = item.base
      for _, w in ipairs(wraps) do
        local text
        if ids_mode then
          -- The real radical character, before or after the letters.
          text = enc.place_linear_radical(base, w.char)
        else
          text = enc.wrap_johab(base, w.display or w.char, w.vs)
        end
        if not seen[text] then
          seen[text] = true
          local cmt = comment_wrap(wrap_name, w.char, nil)
          wrap_cands[#wrap_cands + 1] = Candidate(
            "jcz_wrap", start_pos, end_pos, text, cmt
          )
        end
      end
    end
  end

  for _, c in ipairs(wrap_cands) do
    yield(c)
  end
  for _, c in ipairs(composed_cands) do
    yield(c)
  end

  -- Linear (toneless always), johab only. Radicals of the selected family
  -- are full glyphs before the bare row.
  if not ids_mode then
    for _, p in ipairs(parses) do
      yield_linear_with_family(toneless_linear(p), family, start_pos, end_pos, seen)
    end
  end

  -- Tier 4: honzi for this stem. Needed whenever the typed code has an x/v
  -- suffix (script_translator will not match maax / maav); also fine without.
  if tone_lo then
    for t = tone_lo, tone_hi do
      lookup_honzi(env, stem .. tostring(t), start_pos, end_pos, seen)
    end
  else
    lookup_honzi(env, stem, start_pos, end_pos, seen)
    for t = 1, 6 do
      lookup_honzi(env, stem .. tostring(t), start_pos, end_pos, seen)
    end
  end
end

return { init = init, func = translate, fini = fini }
