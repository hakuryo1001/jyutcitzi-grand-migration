-- Jyutcitzi johab / IDS Lua entry. Copy next to schemas in the Rime user folder.
-- Modules live under lua/ and are required as `jcz_favourites` / `jcz_spell` / `jcz_wrap_filter`.

jcz_favourites = require("jcz_favourites")
-- Same module: claim "gi gat" / "gi'gat" as one segment when that code is a favourite.
jcz_favourite_span = {
  init = jcz_favourites.init,
  func = jcz_favourites.segment,
  fini = jcz_favourites.fini,
}
jcz_spell = require("jcz_spell")
jcz_wrap_filter = require("jcz_wrap_filter")
jcz_repeat = require("jcz_repeat")
jcz_linear_span = require("jcz_linear_span")
