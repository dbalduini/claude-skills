# Python

Python on top of `principles.md`; this file wins where it is more specific. Follow the Zen of Python (`python -m this`); where it conflicts with the governing principles, they win.

## Toolchain

| Job | Tool | Command |
|---|---|---|
| Projects, dependencies, environments, Python versions | **uv** | `uv init`, `uv add`, `uv run`, `uv sync` |
| Formatting | **ruff** | `uv run ruff format` |
| Linting | **ruff** | `uv run ruff check` (`--fix` for safe autofixes) |
| Type checking | **ty** | `uv run ty check` |
| Tests | **pytest** | `uv run pytest` |
| Coverage | **pytest-cov** | `uv run pytest --cov=my_package --cov-report=term-missing` |
| Benchmarks | **pytest-benchmark** | `uv run pytest benchmarks/` |
| Micro-benchmarks | **timeit** (stdlib) | `uv run python -m timeit -s "<setup>" "<stmt>"` |
| Profiling | **cProfile**, **tracemalloc** (stdlib) | see *Performance* |

No overlapping tools (black, isort, flake8, pylint, mypy, pyright, pip-tools, poetry, pipenv, tox) unless the user asks.

### uv

- **New project:** `uv init --package --python <version> <name>` for an application or CLI (`src/` layout, console script), `uv init --lib --python <version> <name>` for a library. `--python` writes `requires-python` and `.python-version`; without it uv picks the newest interpreter and a later `uv python pin` to an older one fails.
- **Dependencies:** `uv add <pkg>`, `uv add --dev <pkg>`. Start with `uv add --dev ruff ty pytest pytest-cov`; add `pytest-benchmark` when needed. Never `pip install`, never hand-edit dependency lists.
- **Running:** `uv run <cmd>` inside the project environment. A one-off tool runs with `uvx <tool>` if it only reads files, `uv run --with <tool> <tool>` if it imports the project.
- **Lock file:** never read `uv.lock`. Ask uv: `uv tree`, `uv tree --package <pkg>`, `uv pip show <pkg>`, `uv lock --check`. Mark it `linguist-generated`.
- **Reproducible:** commit `uv.lock` and `.python-version`; CI uses `uv sync --locked`.
- **One config file:** `pyproject.toml` holds metadata and all tool config. No `setup.py`, `setup.cfg`, `requirements.txt`, or separate tool config files.
- **Not on this toolchain yet:** record it as a divergence. Until moved, `uvx ruff check` and `uvx ty check` still run as an extra check.

### ruff

`ruff format` is the formatting standard. New projects start from:

```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "SIM", "RUF", "C90", "PLR09", "PLR2004", "FBT"]

[tool.ruff.lint.mccabe]
max-complexity = 10

[tool.ruff.lint.pylint]
max-args = 5
```

The last four enforce the smells in `principles.md`: `PLR2004` magic literals, `FBT` boolean flags, `PLR0913` parameters, `C90` and `PLR09` complexity. Nesting has no stable rule; complexity catches most of it. A narrower rule set in a repo is a divergence. `# noqa` only with a specific code and a comment saying why.

### ty

- `uv run ty check` passes with no new errors.
- Type every public function, method, and module-level constant; inside a function, only where inference isn't obvious.
- No `Any` where a precise type exists. `typing.cast` and `# type: ignore[<rule>]` only with a comment saying why the checker is wrong.

## Code

### Layout

```
my-project/
├── pyproject.toml
├── uv.lock
├── .python-version
├── src/my_package/
│   ├── __init__.py
│   ├── __main__.py        # thin; needed for `python -m my_package`
│   ├── cli.py             # thin entry point
│   ├── <domain_a>/        # one package per domain
│   └── <domain_b>.py
├── tests/                 # mirrors src/; shared fixtures in conftest.py
└── benchmarks/            # out of the default test run
```

- **`src/` layout,** so tests run against the installed package and catch packaging mistakes.
- **By domain, not by technical type:** `billing/`, `ingest/`, not `models/`, `services/`.
- **Thin entry points.** `cli.py`, `__main__.py`, and `if __name__ == "__main__":` parse input, build dependencies, call the package. Console scripts go in `[project.scripts]`.

### Modules

- **The module is the unit.** One concept per module; split when it holds two that change for different reasons. A few hundred lines is a signal, not a limit. A package groups the modules of one domain.
- **Small public surface.** Internal names start with `_`. `__init__.py` may re-export; no logic in it.
- **Nothing at import time:** no config reads, connections, network, or registration. Do it in a function the entry point calls.
- **Dispatch by `dict` or `match`,** never `getattr(obj, f"handle_{kind}")`.
- **Absolute imports,** no wildcards. Fix a cycle by moving shared types into a lower module, not with a function-level import. `if TYPE_CHECKING:` is fine for annotation-only imports.

### Idioms

- **Functions first.** A class only for real state with behavior on it; a class with `__init__` and one method is a function.
- **Model data:** `@dataclass(frozen=True, slots=True)` for values, `enum.Enum` or `Literal` for fixed choices, `TypedDict` for external dict data. Validate at the boundary with the project's validation library and pass typed objects inward, never raw dicts.
- **Inject, don't patch.** What touches the outside world comes in as a parameter: a function when it is one operation (`now: Callable[[], datetime]`), a small `Protocol` when it is an object with several. Tests pass a fake. Reaching for `unittest.mock` or `monkeypatch` is the smell: inject instead.
- **No mutable module state, no mutable default arguments** (`items: list[str] | None = None`). Read env and config once at the edge and pass values in.
- **Errors:** one base exception per package, specific subclasses where callers need to tell them apart. Chain with `raise ... from err`. No bare `except:`, no `except Exception` that swallows. The entry point catches the base and formats the message.
- **Resources:** `with` for anything that closes; `pathlib.Path`, not `os.path`.
- **Logging:** `logger = logging.getLogger(__name__)`; only entry points configure it. `print` only for CLI output.
- **Modern syntax** for the project's `requires-python` (`list[str]`, `X | None`, `match`); ruff `UP` applies it.
- **Comprehensions** for a simple map or filter; a loop when there are conditions or side effects. `enumerate`, `zip`, `itertools` over index arithmetic.
- **Docstrings** on the public API, Google style (`Args:`, `Returns:`, `Raises:`). They may restate the signature or link to the official docs. Types live in annotations, not in the docstring.

## Tests

- **pytest only,** no `unittest.TestCase`. Files `test_<module>.py`, functions `test_<behavior>`.
- Plain `assert`, fixtures, `@pytest.mark.parametrize`, `pytest.raises`, `tmp_path`.
- **Coverage** only to find an untested branch in important logic.
- **Markers** (`slow`, `integration`) registered in `[tool.pytest.ini_options]`; the default run stays fast.

## Performance

- **pytest-benchmark** for functions and code paths, in `benchmarks/`:

  ```python
  def test_parse_large_file(benchmark, large_input):
      assert benchmark(parse, large_input).ok
  ```

  `uv run pytest benchmarks/ --benchmark-autosave` before the change, `--benchmark-compare` after.
- **timeit** only to answer "is A or B faster" for a snippet.
- **cProfile** for time: `uv run python -m cProfile -o profile.out -m my_package ...`, then `uv run python -m pstats profile.out` (`sort cumtime`, `stats 20`). Its overhead skews tiny functions; it still finds the bottleneck. `-m my_package` needs `__main__.py`; otherwise pass a script path.
- **tracemalloc** for memory: snapshot before and after, `after.compare_to(before, "lineno")[:10]`.

## Checks

```bash
uv run ruff format --check && uv run ruff check && uv run ty check && uv run pytest
```

Plus `uv lock --check` when dependencies changed.
