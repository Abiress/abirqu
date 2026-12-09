"""Task F4: Verify core SDK, IDE backend server, tutorials, and PQC work completely with network blocked."""

import socket
import urllib.request

from abirqu import Circuit
from abirqu.backend import FastBackend
from abirqu.gui.server import QuantumServer
from abirqu.gui.tutorials_runner import TutorialsManager
from abirqu.security import MLDSA, MLKEM, CircuitProtector


def test_core_sdk_ide_tutorials_and_pqc_work_completely_offline(monkeypatch, tmp_path):
    def _deny_network(*args, **kwargs):
        raise OSError("Network blocked in offline-mode test")

    monkeypatch.setattr(socket, "socket", _deny_network)
    monkeypatch.setattr(urllib.request, "urlopen", _deny_network)

    # 1. Local circuit simulation
    bell = Circuit(2, "offline_bell")
    bell.h(0)
    bell.cx(0, 1)
    sim_res = FastBackend().run_circuit(bell, shots=256)
    assert sim_res["success"] is True and set(sim_res["counts"].keys()).issubset({"00", "11"})

    # 2. IDE QuantumServer local execute + tutorials offline
    server = QuantumServer(jobs_db_path=str(tmp_path / "offline.db"))
    tutorials = TutorialsManager().list_tutorials()
    assert len(tutorials) >= 200
    assert server.handle_request({
        "action": "execute",
        "circuit": {"num_qubits": 2, "gates": [{"name": "H", "qubits": [0]}, {"name": "CNOT", "qubits": [0, 1]}]},
        "backend": "abirqu_fast",
        "shots": 128,
    })["status"] == "ok"

    # 3. Local NIST PQC offline
    kem = MLKEM(768)
    kp = kem.generate_keypair()
    enc = kem.encapsulate(kp.public_key)
    assert kem.decapsulate(enc, kp.secret_key) == enc.shared_secret

    dsa = MLDSA(44)
    dkp = dsa.generate_keypair()
    sig = dsa.sign(b"offline-doc", dkp.secret_key)
    assert dsa.verify(b"offline-doc", sig, dkp.public_key) is True

    prot = CircuitProtector(768)
    ckp = prot.generate_keys()
    bundle = prot.encrypt_circuit(bell, ckp.public_key)
    assert prot.decrypt_circuit(bundle, ckp.secret_key).num_qubits == 2
