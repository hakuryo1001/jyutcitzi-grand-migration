#!/usr/bin/env python3
"""Temp-dir checks for install_macos_rime merge behaviour.

Never writes to ~/Library/Rime. Seeds a classical-plus-johab layout like the
live machine and asserts classical bytes, schema order, Squirrel point size,
and an existing extra rime.lua require all survive.
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO_RIME = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import install_macos_rime as inst  # noqa: E402


CLASSICAL_MARKER = "# classical sentinel — must not change\n"


def _seed_user_dir(user: Path) -> None:
    user.mkdir(parents=True)
    (user / "jyutcitzi_web.schema.yaml").write_text(
        CLASSICAL_MARKER + "schema:\n  schema_id: jyutcitzi_web\n",
        encoding="utf-8",
    )
    (user / "jyutcitzi_font.schema.yaml").write_text(
        CLASSICAL_MARKER + "schema:\n  schema_id: jyutcitzi_font\n",
        encoding="utf-8",
    )
    (user / "jyutcitzi_core.lettered.dict.yaml").write_text(
        CLASSICAL_MARKER, encoding="utf-8"
    )
    (user / "default.custom.yaml").write_text(
        "patch:\n"
        '  "menu/page_size": 10\n'
        "  schema_list:\n"
        "    - schema: jyutcitzi_web\n"
        "    - schema: jyutcitzi_font\n"
        "    - schema: jyut6ping3\n",
        encoding="utf-8",
    )
    (user / "squirrel.custom.yaml").write_text(
        "# squirrel.custom.yaml\n"
        "patch:\n"
        '  style/font_face: "JyutcitziWithSourceHanSansHC"\n'
        "  style/font_point: 22\n"
        '  style/label_font_face: "JyutcitziWithSourceHanSansHC"\n'
        "  style/label_font_point: 22\n"
        '  style/comment_font_face: "JyutcitziWithSourceHanSansHC"\n',
        encoding="utf-8",
    )
    (user / "rime.lua").write_text(
        '-- other filter\nother_filter = require("other_filter")\n',
        encoding="utf-8",
    )
    (user / "installation.yaml").write_text(
        "installation_id: test\n", encoding="utf-8"
    )
    (user / "user.yaml").write_text("var: {}\n", encoding="utf-8")


def _seed_shared_support(ss: Path) -> None:
    ss.mkdir(parents=True)
    for name in (*inst.JYUT6PING3_REQUIRED, *inst.JYUT6PING3_OPTIONAL):
        (ss / name).write_text(f"# fake {name}\n", encoding="utf-8")


class InstallMacosRimeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.user = root / "Rime"
        self.shared = root / "SharedSupport"
        _seed_user_dir(self.user)
        _seed_shared_support(self.shared)
        self.classical_bytes = {
            p.name: p.read_bytes()
            for p in self.user.glob("jyutcitzi_*")
        }
        self.install_bytes = {
            "installation.yaml": (self.user / "installation.yaml").read_bytes(),
            "user.yaml": (self.user / "user.yaml").read_bytes(),
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _install(self, **kwargs):
        opts = dict(
            dry_run=False,
            do_deploy=False,
            shared_support=self.shared,
        )
        opts.update(kwargs)
        return inst.install(REPO_RIME, self.user, **opts)

    def test_merge_preserves_classical_and_settings(self) -> None:
        actions = self._install()
        self.assertTrue(any("copy jcz_johab.schema.yaml" in a for a in actions))
        self.assertTrue(any("default.custom.yaml" in a for a in actions))
        self.assertTrue(any("squirrel.custom.yaml" in a for a in actions))

        for name, before in self.classical_bytes.items():
            self.assertEqual(
                (self.user / name).read_bytes(),
                before,
                f"{name} must be untouched",
            )
        for name, before in self.install_bytes.items():
            self.assertEqual((self.user / name).read_bytes(), before)

        default = (self.user / "default.custom.yaml").read_text(encoding="utf-8")
        self.assertIn('"menu/page_size": 10', default)
        # Classical first, then both jcz schemas, then jyut6ping3.
        self.assertRegex(
            default,
            r"schema_list:\n"
            r"\s+- schema: jyutcitzi_web\n"
            r"\s+- schema: jyutcitzi_font\n"
            r"\s+- schema: jcz_johab\n"
            r"\s+- schema: jcz_johab_ids\n"
            r"\s+- schema: jyut6ping3\n",
        )

        squirrel = (self.user / "squirrel.custom.yaml").read_text(encoding="utf-8")
        self.assertIn("style/font_point: 22", squirrel)
        self.assertIn("JyutcitziWithSourceHanSansHC", squirrel)
        for key in inst.FONT_KEYS:
            self.assertRegex(
                squirrel,
                rf'{re.escape(key)}:\s*"Jyutcitzi Johab Sans, JyutcitziWithSourceHanSansHC"',
            )

        lua = (self.user / "rime.lua").read_text(encoding="utf-8")
        self.assertIn('other_filter = require("other_filter")', lua)
        self.assertIn(inst.FAV_REQUIRE, lua)
        self.assertIn(inst.SPELL_REQUIRE, lua)
        self.assertIn(inst.WRAP_REQUIRE, lua)
        self.assertIn(inst.REPEAT_REQUIRE, lua)
        self.assertIn(inst.SPAN_REQUIRE, lua)

        self.assertTrue((self.user / "lua" / "jcz_favourites.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_spell.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_encode.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_spell_data.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_wrap_filter.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_repeat.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_wrap_data.lua").is_file())
        self.assertTrue((self.user / "lua" / "jcz_linear_span.lua").is_file())
        self.assertTrue((self.user / "jcz_johab.schema.yaml").is_file())
        self.assertTrue((self.user / "jcz_johab.favourites.dict.yaml").is_file())
        self.assertTrue((self.user / "jcz_core.lettered.dict.yaml").is_file())
        self.assertTrue(
            any("SharedSupport/jyut6ping3.dict.yaml" in a for a in actions)
        )
        self.assertTrue((self.user / "jyut6ping3.dict.yaml").is_file())
        self.assertTrue((self.user / "jyut6ping3.phrase.dict.yaml").is_file())

    def test_idempotent_second_run(self) -> None:
        self._install()
        before_default = (self.user / "default.custom.yaml").read_text(encoding="utf-8")
        before_squirrel = (self.user / "squirrel.custom.yaml").read_text(
            encoding="utf-8"
        )
        before_lua = (self.user / "rime.lua").read_text(encoding="utf-8")

        actions = self._install()
        self.assertTrue(
            any("jcz schemas already listed" in a for a in actions)
        )
        self.assertTrue(any("Johab face already set" in a for a in actions))
        self.assertTrue(any("already has jcz requires" in a for a in actions))
        self.assertTrue(
            any("jyut6ping3 (required tables already" in a for a in actions)
        )
        self.assertEqual(
            (self.user / "default.custom.yaml").read_text(encoding="utf-8"),
            before_default,
        )
        self.assertEqual(
            (self.user / "squirrel.custom.yaml").read_text(encoding="utf-8"),
            before_squirrel,
        )
        self.assertEqual(
            (self.user / "rime.lua").read_text(encoding="utf-8"),
            before_lua,
        )

    def test_dry_run_writes_nothing(self) -> None:
        before = {
            p.relative_to(self.user): p.read_bytes()
            for p in self.user.rglob("*")
            if p.is_file()
        }
        self._install(dry_run=True)
        after = {
            p.relative_to(self.user): p.read_bytes()
            for p in self.user.rglob("*")
            if p.is_file()
        }
        self.assertEqual(before, after)

    def test_jyut6ping3_missing_shared_support_errors(self) -> None:
        empty_ss = Path(self.tmp.name) / "empty-ss"
        empty_ss.mkdir()
        with self.assertRaises(inst.InstallError) as ctx:
            self._install(shared_support=empty_ss)
        self.assertIn("jyut6ping3.dict.yaml", str(ctx.exception))

    def test_deploy_failure_raises(self) -> None:
        # Pretend deployer exists but exits 1.
        fake = Path(self.tmp.name) / "fake_deployer"
        fake.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        fake.chmod(0o755)
        with self.assertRaises(inst.InstallError) as ctx:
            self._install(do_deploy=True, deployer=fake)
        self.assertIn("rime_deployer exited 1", str(ctx.exception))
        # Johab files still landed before deploy.
        self.assertTrue((self.user / "jcz_johab.schema.yaml").is_file())
        self.assertTrue((self.user / "jyut6ping3.dict.yaml").is_file())

    def test_main_exits_nonzero_on_install_error(self) -> None:
        empty_ss = Path(self.tmp.name) / "empty-ss-main"
        empty_ss.mkdir()
        code = inst.main(
            [
                "--src",
                str(REPO_RIME),
                "--dest",
                str(self.user),
                "--shared-support",
                str(empty_ss),
                "--no-deploy",
            ]
        )
        self.assertEqual(code, 1)

    def test_insert_helpers(self) -> None:
        self.assertEqual(
            inst.insert_jcz_schemas(
                ["jyutcitzi_web", "jyutcitzi_font", "jyut6ping3"]
            ),
            [
                "jyutcitzi_web",
                "jyutcitzi_font",
                "jcz_johab",
                "jcz_johab_ids",
                "jyut6ping3",
            ],
        )
        self.assertEqual(
            inst.insert_jcz_schemas(["jyut6ping3"]),
            ["jcz_johab", "jcz_johab_ids", "jyut6ping3"],
        )
        self.assertEqual(
            inst.insert_jcz_schemas(["jcz_johab", "jyut6ping3"]),
            ["jcz_johab", "jcz_johab_ids", "jyut6ping3"],
        )
        self.assertIsNone(
            inst.prepend_johab_face('"Jyutcitzi Johab Sans, Foo"')
        )
        self.assertEqual(
            inst.prepend_johab_face('"Foo, Bar"'),
            '"Jyutcitzi Johab Sans, Foo, Bar"',
        )


if __name__ == "__main__":
    unittest.main()
