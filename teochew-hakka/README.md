# Teochew and Hakka

Two romanizations, each mapped onto Jyutcitzi keys. The tables are the inventory. The encoder is the spelling.

## Which romanization

**Teochew** is Guangdong Peng’im (廣東潮州話拼音), Chaozhou city. Tie-lo and Gaginang are named alternatives. They are not this table. The `puj` column is Pe̍h-ūe-jī, kept so a Peng’im row can be read against it.

**Hakka** is the Taiwan Ministry of Education scheme (臺灣客語拼音方案, 2024), Sixian (四縣). Meixian Pinfa is not this table.

A space in `jcz_keys` is two blocks, not a printed gap. The initial joins the first block. The tone digit joins the last block. `v` is `fw` (夫禾) in both languages.

`encode_syllable_johab` and `encode_syllable_johab_linear` spell those keys. The frozen linear letters in the TeX posters are a proof of that spelling, not a second mapping. `rebuild_grand.py` rebuilds the posters from the keys.

## Two proposals

Proposal 1 is that spelling: the encoder's first parse. A final such as `im` is the one letter 欠, a [vc] letter.

Proposal 2 keeps the same keys and uses a [v] nucleus only. The slots are [c][c][c][v][c][c][c]: up to three consonant letters, one vowel letter, up to three consonant letters. Empty slots are not written. `im` is 子 then 文. A diphthong letter such as 介 (`aai`) or 么 (`iu`) is the one [v]; it is not a [vc] letter. Splitting those diphthongs into consonants as well would push a rime such as Teochew `hwaainnh` past three codas.

A syllabic nasal has no vowel letter, so both proposals leave it as consonants. Hakka: `m`, `n`, `ng`. Teochew: `m`, `ng`, `hm`, `ngh`, and the two-block `h ng` and `h ngh`.

The lab's Proposal tabs switch the mapping column and the furigana. The keys stay put.

`ipa` is the Teochew or Hakka sound. `jcz_ipa` is the IPA of the Jyutping letters in `jcz_keys`, in that order. 子 is the letter `i` and 下 is the letter `a`, so `i a` is `iː ɐ`.

## Tone classes

Teochew Peng’im digits are the eight Jyutcitzi tones, in the same order.

| 調類 | Peng’im | PUJ | JCZ |
| --- | --- | --- | --- |
| 陰平 | 1 | a | 1 |
| 陰上 | 2 | á | 2 |
| 陰去 | 3 | à | 3 |
| 陰入 | 4 | ak | 4 |
| 陽平 | 5 | â | 5 |
| 陽上 | 6 | ã | 6 |
| 陽去 | 7 | ā | 7 |
| 陽入 | 8 | a̍k | 8 |

Sixian pitch tags fold onto six of those tones.

| 四縣調類 | MOE mark | Pitch | JCZ |
| --- | --- | --- | --- |
| 陰平 | ˊ | 24 | 1 |
| 陽平 | ˇ | 11 | 5 |
| 上聲 | ˋ | 31 | 2 |
| 去聲 | unmarked | 55 | 3 |
| 陰入 | ˋ | 2 | 4 |
| 陽入 | unmarked | 5 | 8 |

## Files

| File | Role |
| --- | --- |
| `teochew_grand_mapping.tsv`, `hakka_grand_mapping.tsv` | Inventory: type, romanization, the other romanization or an empty column, `ipa`, `jcz_ipa`, `jcz_keys` |
| `udhr_teochew.json`, `udhr_hakka.json` | The Universal Declaration: preamble and articles 1–30, draft vernacular |
| `phrases_teochew.json`, `phrases_hakka.json` | One hundred dictionary headwords each. Teochew readings are copied from pyPengIm `word_teochew.txt` (府城音). Hakka readings are copied from the Ministry of Education 《臺灣客語辭典》 Sixian list |
| `*_grand_linear.tex` | Poster proofs |
| `check_mapping.py` | Encodes every key and fails on a rejected one |

## Lab

From the repository root:

```bash
PYTHONPATH=. python teochew-hakka/check_mapping.py
PYTHONPATH=. python teochew-hakka/lab/server.py
```

Open <http://127.0.0.1:8770/>. Each language has three tabs: the mapping, the declaration, and the phrases. Proposal 1 and Proposal 2 switch the spelling. The toggle switches the furigana between the composed square and the linear letters. Composed and Proposal 1 are the defaults. Both strings come from the encoder. The page draws kanji and furigana with Jyutcitzi Johab Sans; the toggles do not change the font file.

The articles and the phrases are drafts. A native speaker still has to read them.



