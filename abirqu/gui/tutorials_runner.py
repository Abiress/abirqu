"""
Interactive Tutorials Engine for AbirQu Studio IDE.
Scans tutorials/*.md, parses markdown prose & runnable Python cells,
executes code cells in isolated subprocesses, and validates learner answers.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
import sysconfig
from pathlib import Path
from typing import Any, Dict, List, Optional


def _default_tutorials_dir() -> Path:
    pkg_parent = Path(__file__).resolve().parent.parent.parent
    candidates = [
        pkg_parent / "tutorials",
        pkg_parent / "share" / "abirqu" / "tutorials",
        Path(__file__).resolve().parent.parent / "_tutorials",
        Path(sys.prefix) / "share" / "abirqu" / "tutorials",
        Path(sysconfig.get_path("data")) / "share" / "abirqu" / "tutorials",
        Path(sys.executable).resolve().parent.parent / "share" / "abirqu" / "tutorials",
    ]
    for entry in sys.path:
        if entry:
            candidates.append(Path(entry) / "share" / "abirqu" / "tutorials")
    for cand in candidates:
        if cand.is_dir() and any(cand.glob("*.md")):
            return cand
    return candidates[0]


class TutorialsManager:
    """Discovers and runs AbirQu markdown tutorials."""

    def __init__(self, tutorials_dir: Optional[Path] = None):
        self.tutorials_dir = tutorials_dir or _default_tutorials_dir()

    def _sort_key(self, p: Path):
        stem = p.stem
        m = re.match(r"^(\d+)", stem)
        if m:
            return (0, int(m.group(1)), stem)
        return (1, 0, stem)

    def _discover_files(self) -> List[Path]:
        if not self.tutorials_dir.is_dir():
            return []
        files = [p for p in self.tutorials_dir.glob("*.md") if p.name != "INDEX.md"]
        return sorted(files, key=self._sort_key)

    def list_tutorials(self) -> List[Dict[str, Any]]:
        """Return lightweight metadata for all tutorials."""
        items: List[Dict[str, Any]] = []
        for idx, path in enumerate(self._discover_files(), start=1):
            try:
                text = path.read_text(encoding="utf-8")
            except Exception:
                continue
            title = path.stem.replace("_", " ").title()
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            cells = re.findall(r"```python\s*\n(.*?)```", text, re.DOTALL)
            items.append({
                "id": path.stem,
                "index": idx,
                "filename": path.name,
                "title": title,
                "cell_count": len(cells),
            })
        return items

    def get_tutorial(self, tutorial_id: str) -> Dict[str, Any]:
        """Return full markdown, extracted runnable code cells, and check challenge."""
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", tutorial_id)
        md_path = self.tutorials_dir / f"{safe_id}.md"
        if not md_path.is_file():
            raise FileNotFoundError(f"Tutorial not found: {tutorial_id}")

        text = md_path.read_text(encoding="utf-8")
        title = safe_id
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break

        pattern = re.compile(r"```python\s*\n(.*?)```", re.DOTALL)
        cells = [
            {"cell_index": i, "code": m.group(1).strip()}
            for i, m in enumerate(pattern.finditer(text))
        ]

        return {
            "id": safe_id,
            "title": title,
            "markdown": text,
            "cells": cells,
            "check_prompt": "Run all cells cleanly without errors or verify your quantum state output.",
        }

    def run_cell(self, code: str, timeout: int = 15) -> Dict[str, Any]:
        """Execute a Python tutorial cell in an isolated subprocess."""
        if not code.strip():
            return {"success": False, "stdout": "", "stderr": "Empty code cell", "duration_ms": 0.0}

        repo_root = str(Path(__file__).resolve().parent.parent.parent)
        env = dict(os.environ)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = repo_root + (os.pathsep + existing_pp if existing_pp else "")

        t0 = time.time()
        try:
            res = subprocess.run(
                [sys.executable, "-c", code],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )
            dur_ms = round((time.time() - t0) * 1000.0, 2)
            return {
                "success": res.returncode == 0,
                "returncode": res.returncode,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "duration_ms": dur_ms,
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Execution timed out after {timeout}s",
                "duration_ms": float(timeout * 1000),
            }

    def check_answer(
        self,
        tutorial_id: str,
        code: str,
        expected_substring: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run code cell and validate student output against optional expectation or exit status."""
        run_res = self.run_cell(code)
        if not run_res["success"]:
            return {
                "tutorial_id": tutorial_id,
                "passed": False,
                "feedback": f"Execution failed: {run_res['stderr'] or 'non-zero exit'}",
                "stdout": run_res["stdout"],
            }

        stdout = run_res["stdout"]
        if expected_substring:
            passed = expected_substring.lower() in stdout.lower()
            feedback = (
                f"Passed! Output matched '{expected_substring}'."
                if passed
                else f"Expected '{expected_substring}' in output, got: {stdout.strip()[:200]}"
            )
            return {"tutorial_id": tutorial_id, "passed": passed, "feedback": feedback, "stdout": stdout}

        # Default validation: ran cleanly with non-empty output or circuit completion
        return {
            "tutorial_id": tutorial_id,
            "passed": True,
            "feedback": "Verified! Tutorial code executed cleanly with exit code 0.",
            "stdout": stdout,
        }
