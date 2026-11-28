"""Offline regressions: no credentials, network requests or scientific results."""
import ast
import json
from pathlib import Path
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).parent

def source(name):
    return "\n".join("".join(c["source"]) for c in json.loads(
        (ROOT / "notebooks" / name).read_text())["cells"]
        if c["cell_type"] == "code" and not "".join(c["source"]).startswith("%"))

class TestNotebooks(unittest.TestCase):
    def test_acquisition_handle(self):
        code = source("01_cygnss_acquisition.ipynb")
        functions = [n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)]
        selected = {n.name: n for n in functions}
        # EarthAccessFile has no context manager, exactly the reported failure.
        class Handle:
            closed = False
            def close(self): self.closed = True
        h = Handle()
        class Dataset:
            def __enter__(self): return self
            def __exit__(self, *args): pass
        import contextlib
        env = dict(earthaccess=SimpleNamespace(open=lambda _: [h]),
                   xr=SimpleNamespace(open_dataset=lambda *a, **kw: Dataset()),
                   contextmanager=contextlib.contextmanager)
        for name in ["open_one", "open_dataset"]:
            self.assertIn(name, selected, "Missing safe dataset-opening function")
            exec(compile(ast.Module(body=[selected[name]], type_ignores=[]), "<test>", "exec"),env)
        with env["open_dataset"]("test") as ds:
            self.assertIsInstance(ds, Dataset)
        self.assertTrue(h.closed)
        self.assertNotIn("with open_one(", code)

    def test_notebook_syntax(self):
        for p in (ROOT/"notebooks").glob("*.ipynb"):
            ast.parse(source(p.name))

    def test_expanded_schedule_preserves_cache(self):
        code=source('01_cygnss_acquisition.ipynb')
        schedule=next(n for n in ast.walk(ast.parse(code)) if isinstance(n,ast.ListComp) and len(n.generators)==2 and isinstance(n.generators[1].iter,ast.Tuple))
        days={n.value for n in schedule.generators[1].iter.elts}
        self.assertEqual(len(days),8)
        self.assertTrue({7,21}.issubset(days))
        self.assertIn("CACHE=BASE/'data'/'cygnss_chunks_v2'",code)
        self.assertIn('MAX_SPACECRAFT=4',code)
        self.assertIn("P=BASE/'expanded_v3'",code)

if __name__ == "__main__":
    unittest.main()
