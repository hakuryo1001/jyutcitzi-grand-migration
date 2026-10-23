-- Exact-syllable translator: composed → (semanophore) → linear; v narrows tones;
-- N x's pick wrap_families[N]. Composed johab commits a seat when one exists.
-- Wired as: lua_translator@jcz_spell ahead of script_translator.

local enc = require("jcz_encode")
local D = enc.data

local function comment_wrap(wrap, _radical, _idc)
  -- Family name only. The candidate text is the composed wrap; do not append
  -- IDC + radical (U+2FF0 is missing from the johab face → dotted box + jumble).
  return wrap or ""
end

local function is_spua_or_ids(text)
  if not text or #text == 0 then
    return false
  end
  if text:find(D.ZWJ, 1, true) then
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

local function init(env)
  env.mem = Memory(env.engine, env.engine.schema)
  local sid = ""
  if env.engine and env.engine.schema then
    sid = env.engine.schema.schema_id or ""
  end
  env.ids_mode = sid == "jcz_johab_ids"
end

local function fini(env)
  env.mem = nil
end

local function translate(input, seg, env)
  if not input or input == "" then
    return
  end
  -- Only handle a single syllable segment (no spaces).
  if input:find("[%s']") then
    return
  end

  local stem, n_x, n_v = enc.split_suffix(input)
  if stem == "" then
    return
  end

  local parses = enc.parse_syllable(stem, true)
  if #parses == 0 then
    return
  end

  local start_pos, end_pos = seg.start, seg._end
  local ids_mode = env.ids_mode
  local seen = {}

  local tone_lo, tone_hi = nil, nil
  if n_v > 0 then
    tone_lo = n_v
    tone_hi = 8
    if tone_lo > tone_hi then
      return
    end
  end

  -- Tier 1: composed (toneless, or tones N–8). Dual parses stay in this tier.
  -- Commit a seat when one exists; letters+ZWJ otherwise (open clusters).
  local composed_bases = {} -- seat/zwj/ids cores for wrapping (toneless or per-tone)
  local function emit_composed(parse, comment)
    local text
    local wrap_base
    if ids_mode then
      text = enc.to_ids(parse)
      wrap_base = text
    else
      text = enc.to_johab_commit(parse)
      wrap_base = text
    end
    if not seen[text] then
      seen[text] = true
      yield(Candidate("jcz_spell", start_pos, end_pos, text, comment or ""))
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

  -- Tier 2: semanophore wraps. n_x picks wrap_families[n_x] (1 = first family).
  local families = D.wrap_families or {}
  local family = (n_x >= 1 and n_x <= #families) and families[n_x] or nil
  if family then
    local wraps = family.items or {}
    local wrap_name = family.wrap or ""
    local wrap_idc = family.idc or "⿰"
    for _, item in ipairs(composed_bases) do
      local base = item.base
      for _, w in ipairs(wraps) do
        local text
        if ids_mode then
          text = enc.wrap_ids(base, w.char, wrap_name, wrap_idc)
        else
          text = enc.wrap_johab(base, w.char, w.vs)
        end
        if not seen[text] then
          seen[text] = true
          local cmt = comment_wrap(wrap_name, w.char, wrap_idc)
          yield(Candidate("jcz_wrap", start_pos, end_pos, text, cmt))
        end
      end
    end
  end

  -- Tier 3: linear (toneless always), johab only.
  if not ids_mode then
    for _, p in ipairs(parses) do
      local lin = enc.to_johab_linear({
        onset = p.onset,
        nucleus = p.nucleus,
        coda = p.coda,
        tone = "",
        is_syllabic = p.is_syllabic,
        kind = p.kind,
      })
      if lin and not seen[lin] then
        seen[lin] = true
        yield(Candidate("jcz_linear", start_pos, end_pos, lin, "linear"))
      end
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
