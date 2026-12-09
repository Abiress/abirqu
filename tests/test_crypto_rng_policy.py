"""Task C6: Enforce OS-CSPRNG usage for all key generation and classical-simulation docs for BB84/QKD."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

KEYGEN_MODULES = [
    ROOT / "abirqu" / "security.py",
    ROOT / "abirqu" / "cloud" / "abir_guard.py",
    ROOT / "abirqu" / "crypto" / "agility.py",
    ROOT / "abirqu" / "hardware" / "keychain.py",
    ROOT / "abirqu" / "internet.py",
]

KEYGEN_FUNCTIONS = [
    (ROOT / "abirqu" / "gui" / "domain_handlers.py", "handle_pqc_keygen"),
    (ROOT / "abirqu" / "gui" / "domain_handlers.py", "handle_circuit_encrypt"),
    (ROOT / "abirqu" / "gui" / "domain_handlers.py", "handle_circuit_decrypt"),
]


def _has_non_csprng_usage(node: ast.AST) -> list[str]:
    hits = []
    for child in ast.walk(node):
        if isinstance(child, ast.Import):
            for alias in child.names:
                if alias.name in ("random", "numpy.random"):
                    hits.append(f"import {alias.name}")
        elif isinstance(child, ast.ImportFrom):
            if child.module in ("random", "numpy.random"):
                hits.append(f"from {child.module} import ...")
        elif isinstance(child, ast.Attribute):
            if isinstance(child.value, ast.Name) and child.value.id == "random":
                hits.append(f"random.{child.attr}")
            elif (
                isinstance(child.value, ast.Attribute)
                and child.value.attr == "random"
                and isinstance(child.value.value, ast.Name)
                and child.value.value.id in ("np", "numpy")
            ):
                hits.append(f"np.random.{child.attr}")
    return hits


def test_no_non_csprng_in_key_generation_paths():
    for path in KEYGEN_MODULES:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        hits = _has_non_csprng_usage(tree)
        assert not hits, f"Non-CSPRNG RNG usage in keygen module {path}: {hits}"
        assert not re.search(r"\b(np|numpy)\.random\b", src), f"numpy.random grep match in {path}"

    for path, fn_name in KEYGEN_FUNCTIONS:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        fn = next(
            (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == fn_name),
            None,
        )
        assert fn is not None, f"Missing {fn_name} in {path}"
        hits = _has_non_csprng_usage(fn)
        assert not hits, f"Non-CSPRNG RNG usage in {path}:{fn_name}: {hits}"


def test_bb84_and_qkd_modules_documented_as_classical_simulation():
    qcomm_init = (ROOT / "abirqu" / "quantum_communication" / "__init__.py").read_text(encoding="utf-8").lower()
    assert "classical" in qcomm_init and "simulation" in qcomm_init
    assert "cannot generate cryptographically secure keys" in qcomm_init

    guard_src = (ROOT / "abirqu" / "cloud" / "abir_guard.py").read_text(encoding="utf-8").lower()
    assert "classical prng" in guard_src and "educational" in guard_src

    internet_src = (ROOT / "abirqu" / "internet.py").read_text(encoding="utf-8").lower()
    assert "classical simulation" in internet_src

    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "not cryptographic key generation" in readme
