"""Task C5: Verify secret keys stay in OS keychain only and never leak to logs, jobs DB, IPC, or circuit exports."""

import json
import logging
import sqlite3

from abirqu import Circuit
from abirqu.gui.domain_handlers import (
    _pqc_keychain,
    handle_circuit_decrypt,
    handle_circuit_encrypt,
    handle_pqc_keygen,
)
from abirqu.gui.server import QuantumServer
from abirqu.security import _zero_bytearray


def test_keys_never_leak_to_logs_ipc_jobs_or_exports(tmp_path, caplog):
    db_file = str(tmp_path / "jobs.db")
    server = QuantumServer(jobs_db_path=db_file)
    api_secret = "sk-c5-very-secret-token-z9y8"

    secret_probes = []
    with caplog.at_level(logging.DEBUG):
        # 1. Provider credential save + job execution
        save_resp = server.handle_request({
            "action": "provider_save_credential",
            "provider": "ionq",
            "secret": api_secret,
        })
        assert save_resp["status"] == "ok"
        assert api_secret not in json.dumps(save_resp)

        # 2. PQC keygen (ML-KEM / ML-DSA / SLH-DSA)
        for scheme in ("ml-kem-768", "ml-dsa-44", "slh-dsa-sha2-128f"):
            kg = handle_pqc_keygen({"scheme": scheme})
            secret_hex = _pqc_keychain().get_secret(kg["key_id"])
            assert secret_hex and len(secret_hex) >= 64
            secret_only_probe = secret_hex[:48] if "slh-dsa" in scheme else secret_hex[128:176]
            assert secret_only_probe not in kg["public_key_hex"]
            secret_probes.append(secret_only_probe)
            kg_json = json.dumps(kg)
            assert secret_hex not in kg_json
            assert secret_only_probe not in kg_json

        # 3. Circuit encrypt + decrypt
        enc = handle_circuit_encrypt({
            "circuit_data": {
                "num_qubits": 2,
                "gates": [{"name": "H", "qubits": [0]}, {"name": "CX", "qubits": [0, 1]}],
            }
        })
        circ_secret_hex = _pqc_keychain().get_secret(enc["key_id"])
        assert circ_secret_hex and len(circ_secret_hex) == 2400 * 2
        enc_json = json.dumps(enc)
        assert circ_secret_hex not in enc_json
        assert circ_secret_hex[-48:] not in enc_json

        dec = handle_circuit_decrypt({
            "ciphertext": enc["ciphertext"],
            "encapsulation": enc["encapsulation"],
            "nonce": enc["nonce"],
            "algorithm": enc["algorithm"],
            "key_id": enc["key_id"],
        })
        assert dec["success"] is True
        assert circ_secret_hex[-48:] not in json.dumps(dec)

        # 4. Run a local circuit job and export QASM/JSON
        c = Circuit(2, "c5_export")
        c.h(0)
        c.cx(0, 1)
        qasm_export = c.to_qasm()
        assert api_secret not in qasm_export
        assert circ_secret_hex[-48:] not in qasm_export

        sub_resp = server.handle_request({
            "action": "execute",
            "circuit": {"num_qubits": 2, "gates": [{"name": "H", "qubits": [0]}, {"name": "CNOT", "qubits": [0, 1]}]},
            "backend": "abirqu_fast",
            "shots": 100,
        })
        assert sub_resp["status"] == "ok"

    # Check all captured logs and exports
    assert api_secret not in caplog.text
    for probe in secret_probes + [circ_secret_hex[-48:]]:
        assert probe not in caplog.text
        assert probe not in qasm_export

    # Check jobs SQLite DB contents
    conn = sqlite3.connect(db_file)
    try:
        rows = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table'").fetchall()
        for tbl_name, _ in rows:
            data = json.dumps(conn.execute(f"SELECT * FROM {tbl_name}").fetchall(), default=str)
            assert api_secret not in data
            for probe in secret_probes + [circ_secret_hex[-48:]]:
                assert probe not in data
    finally:
        conn.close()


def test_secret_buffer_zeroization():
    secret_buf = bytearray(b"super-secret-ephemeral-key-material-32b")
    assert any(b != 0 for b in secret_buf)
    _zero_bytearray(secret_buf)
    assert all(b == 0 for b in secret_buf)
