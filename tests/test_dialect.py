"""Game files must stay inside the game's Python subset."""
import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
NEW_FILES = sorted(list(ROOT.glob("mine_*.py")) + list(ROOT.glob("farm_*.py")) + list(ROOT.glob("dlc.py")))
ALL_FILES = [ROOT / "main.py", ROOT / "config.py"] + NEW_FILES
BANNED = (ast.ClassDef, ast.IfExp, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp,
          ast.JoinedStr, ast.Try, ast.Lambda, ast.Starred, ast.NamedExpr)


def stored_names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


class Dialect(unittest.TestCase):
    def test_no_banned_syntax(self):
        for path in ALL_FILES:
            for node in ast.walk(ast.parse(path.read_text())):
                where = "%s:%s" % (path.name, getattr(node, "lineno", "?"))
                self.assertNotIsInstance(node, BANNED, where)
                if isinstance(node, ast.Call):
                    self.assertEqual(node.keywords, [], "keyword argument at " + where)

    def test_module_names_not_reused_inside_functions(self):
        # A probe once died silently from this. main.py predates the rule.
        for path in NEW_FILES:
            tree = ast.parse(path.read_text())
            top = set()
            for stmt in tree.body:
                if not isinstance(stmt, (ast.FunctionDef, ast.Import)):
                    top |= stored_names(stmt)
            for func in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
                shared = {name for n in ast.walk(func) if isinstance(n, ast.Global) for name in n.names}
                local = stored_names(func) | {a.arg for a in func.args.args}
                self.assertEqual(top & (local - shared), set(), "%s: %s" % (path.name, func.name))


if __name__ == "__main__":
    unittest.main()
