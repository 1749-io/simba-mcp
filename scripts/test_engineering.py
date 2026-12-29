"""Boundary examples for the PR quality checks."""

import unittest

from engineering import compare, coverage_check, sizes, validate


class EngineeringTests(unittest.TestCase):
    def test_module_limit_and_leading_docstring(self):
        header = '# preface\n"""Module\nnotes."""\n'
        under = header + "x = 1\n" * 799
        self.assertEqual(sizes(under, "a.py")[0], {})
        self.assertEqual(sizes(under + "x = 2", "a.py")[0], {"module a.py": 801})
        self.assertTrue(sizes("import a\n" + under, "a.py")[0])

    def test_nested_async_and_class_spans(self):
        src = "class C:\n    async def run(self):\n" + "        pass\n" * 149
        self.assertEqual(sizes(src, "a.py")[0], {})
        over = src + "        pass\n" + "    pass\n" * 449
        self.assertEqual(sizes(over, "a.py")[0], {"function a.py:C.run": 151, "class a.py:C": 601})

    def test_named_limits_and_floor_cannot_be_traded(self):
        base = {"ceilings": {"a": 200, "b": 160}, "coverage": 80}
        self.assertFalse(list(compare({"ceilings": {"b": 155}, "coverage": 81}, base)))
        self.assertEqual(
            len(list(compare({"ceilings": {"b": 161, "c": 155}, "coverage": 79}, base))), 3
        )
        with self.assertRaises(ValueError):
            validate({**base, "coverage": False})

    def test_no_rounding_up_or_empty_reports(self):
        coverage_check({"covered_lines": 80, "num_statements": 100}, 80)
        for covered, total in [(799, 1000), (0, 0)]:
            with self.assertRaises(ValueError):
                coverage_check({"covered_lines": covered, "num_statements": total}, 80)

    def test_change_cannot_raise_budget_to_match_a_regression(self):
        import json
        from unittest.mock import patch

        import engineering

        base = {"coverage": 80, "ceilings": {"function a.py:f": 160}}
        raised = {"coverage": 80, "ceilings": {"function a.py:f": 161}}
        with (
            patch("sys.argv", ["engineering.py", "--base", "main"]),
            patch.object(engineering, "base_budget", return_value=base),
            patch.object(engineering, "measure", return_value=raised["ceilings"]),
            patch.object(engineering.Path, "read_text", return_value=json.dumps(raised)),
            self.assertRaisesRegex(SystemExit, "161 exceeds 160"),
        ):
            engineering.main()

    def test_missing_base_budget_only_allowed_on_introduction(self):
        from unittest.mock import patch

        from engineering import base_budget

        with patch("engineering.subprocess.check_output", side_effect=["abc", "", ""]):
            self.assertIsNone(base_budget("main"))
        with (
            patch(
                "engineering.subprocess.check_output",
                side_effect=["abc", "", "scripts/engineering.py"],
            ),
            self.assertRaises(ValueError),
        ):
            base_budget("main")
