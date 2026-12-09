"""Feature status verification tests (Task B2)."""

import io
import json
import re
import warnings
from pathlib import Path

from abirqu._deprecated import deprecated, deprecated_alias, experimental
from abirqu.exceptions import (
    AbirQuError,
    AuthenticationError,
    BackendError,
    CircuitError,
    ConfigurationError,
    HardwareError,
    JobError,
    QuantumCommunicationError,
    SimulationError,
    TranspilerError,
)
from abirqu.logging_config import setup_logging
from abirqu.quantum_os.audit import AuditLogger
from abirqu.quantum_os.rbac import Permission, RBACController, Role

ROOT = Path(__file__).resolve().parent.parent


def test_b2_exceptions_and_logging_and_deprecations():
    for exc_cls in (
        CircuitError,
        SimulationError,
        BackendError,
        AuthenticationError,
        TranspilerError,
        HardwareError,
        JobError,
        QuantumCommunicationError,
        ConfigurationError,
    ):
        assert issubclass(exc_cls, AbirQuError)

    buf = io.StringIO()
    setup_logging(level="INFO", stream=buf)
    import logging
    logging.getLogger("abirqu.test").info("hello-audit")
    assert "hello-audit" in buf.getvalue()

    @deprecated("Use v2", since="1.2.0", removal="2.0.0")
    def old_fn():
        return 42

    @experimental("May change")
    def exp_fn():
        return 7

    alias_fn = deprecated_alias("legacy_fn", exp_fn)

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert old_fn() == 42
        assert alias_fn() == 7
        assert len(w) == 3
        assert sum(issubclass(x.category, DeprecationWarning) for x in w) == 2
        assert sum(issubclass(x.category, UserWarning) for x in w) == 1


def test_b2_local_audit_logger_and_rbac(tmp_path):
    audit_file = tmp_path / "audit.json"
    audit = AuditLogger(persist_path=str(audit_file))
    audit.log_job_submit("job-1", "alice@example.com", backend="abirqu_simulator", circuit_name="bell")
    audit.log_authentication("alice@example.com", method="local", success=True)
    events = audit.get_events(user_id="alice@example.com")
    assert len(events) == 2
    assert json.loads(audit.export_events("json"))[0]["action"] == "job.submit"
    assert json.loads(audit_file.read_text(encoding="utf-8"))[1]["action"] == "auth.login"

    rbac = RBACController(default_role=Role.VIEWER)
    assert rbac.check_permission("alice@example.com", Permission.READ_CIRCUIT) is True
    assert rbac.check_permission("alice@example.com", Permission.RUN_CIRCUIT) is False
    rbac.assign_role("alice@example.com", Role.DEVELOPER)
    assert rbac.check_permission("alice@example.com", Permission.RUN_CIRCUIT) is True
    rbac.revoke_role("alice@example.com")
    assert rbac.check_permission("alice@example.com", Permission.RUN_CIRCUIT) is False


def test_b2_feature_status_matrix_matches_tests_and_readme():
    status_path = ROOT / "docs" / "FEATURE_STATUS.md"
    assert status_path.exists()
    content = status_path.read_text(encoding="utf-8")

    # Every Working/Partial row must cite at least one existing test file under tests/ or gui/src/test/
    row_re = re.compile(r"^\|\s*\*\*[^|]+\*\*\s*\|[^|]+\|\s*(Working|Partial|Disabled|Planned)\s*\|[^|]+\|\s*([^|]+)\|", re.MULTILINE)
    rows = row_re.findall(content)
    assert len(rows) >= 20

    for status, evidence in rows:
        if status in ("Working", "Partial", "Disabled"):
            cited_paths = re.findall(r"`((?:tests|gui/src/test)/[^`]+)`", evidence)
            assert cited_paths, f"Row with status {status} lacks cited test file: {evidence}"
            for rel in cited_paths:
                assert (ROOT / rel).exists(), f"Cited test file missing: {rel}"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/FEATURE_STATUS.md" in readme
    assert "## Production & Enterprise Features" not in readme
    assert "SSO / SAML" in readme and "Planned" in readme
