# Old code (frozen predecessors)

Legacy trees this migration still reads for letter fonts, RIME dict sources, and history. Keep them; do not rewrite in place to “fix” johab rendering.

## Git submodules (pinned SHAs)

These are real git submodules (see [`.gitmodules`](../.gitmodules)). Detached HEAD at the recorded tip is expected for archive pins — do not bump SHAs unless you mean to update the freeze.

| Path | Remote |
| --- | --- |
| [`jyutcitzi-code/`](jyutcitzi-code/) | https://github.com/cantonese-jyutcitzi/jyutcitzi-code-legacy.git |
| [`jyutcitzi-RIME/`](jyutcitzi-RIME/) | https://github.com/cantonese-jyutcitzi/jyutcitzi-RIME-legacy.git |
| [`jyutcitzi-transliterate/`](jyutcitzi-transliterate/) | https://github.com/cantonese-jyutcitzi/jyutcitzi-transliterate-legacy.git (`branch = dev` in `.gitmodules`) |

After clone:

```bash
git submodule update --init
# or: git clone --recurse-submodules …
```

`jyutcitzi-code` supplies host letter fonts (`font/bases/*.json` → `letter_source` / `chars_dir`). RIME dict builds still read legacy sources under these trees — see [wiki/build.md](../wiki/build.md).

Untracked `__pycache__` / `*.pyc` inside a submodule makes the **parent** status dirty (`modified: … (untracked content)`). Prefer deleting them; local excludes under `.git/modules/old-code/<name>/info/exclude` can ignore them without changing upstream.

## Vendored in-tree (not a submodule)

| Path | Notes |
| --- | --- |
| [`goetsu-siauzy-jyutcitzi-differentiator/`](goetsu-siauzy-jyutcitzi-differentiator/) | Regular files in this repo (no `.git` / remote here). |

## Local only (gitignored)

| Path | Notes |
| --- | --- |
| `jyutcitzi-transliterate.local-wip/` | Full nested clone for private WIP; listed in the parent [`.gitignore`](../.gitignore). Not cloned for other people. |
