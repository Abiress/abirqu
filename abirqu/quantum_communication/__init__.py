"""
AbirQu Quantum Communication Module (Simulation & Planning Only)
Copyright 2026 Abir Maheshwari

Educational and planning simulators for Quantum Key Distribution (QKD) protocols
and quantum networking architectures.

WARNING: All protocol implementations use classical PRNGs for simulation and
education only; they cannot generate cryptographically secure keys. For
operational link protection, use standardized NIST PQC (FIPS 203/204/205) per
NSA QKD guidance.

Protocols:
- BB84: First QKD protocol (prepare-and-measure)
- E91: Entanglement-based QKD
- CV-QKD: Continuous-variable QKD
- DI-QKD: Device-independent QKD
- Satellite QKD: Long-distance via satellite
- Quantum Repeaters: Extending range
- Quantum Network: Multi-node simulation

References:
- Bennett & Brassard (1984): BB84 protocol
- Ekert (1991): E91 protocol
- Grosshans & Grangier (2002): CV-QKD
- India's National Quantum Mission: 1,000-km/2,000-km QKD network
"""

from .bb84 import BB84Protocol, BB84Simulator
from .cv_qkd import CVQKDProtocol, GaussianModulation
from .di_qkd import BellTest, DIQKDProtocol
from .e91 import E91Protocol, E91Simulator
from .network import QuantumChannel, QuantumNetwork, QuantumNode
from .repeaters import QuantumRepeater, RepeaterChain
from .satellite import (
    SatelliteLink,
    SatelliteLinkBudgetPlanner,
    SatelliteLinkBudgetResult,
    SatelliteQKD,
)

__all__ = [
    'BB84Protocol', 'BB84Simulator',
    'E91Protocol', 'E91Simulator',
    'CVQKDProtocol', 'GaussianModulation',
    'DIQKDProtocol', 'BellTest',
    'SatelliteLinkBudgetPlanner', 'SatelliteLinkBudgetResult', 'SatelliteQKD', 'SatelliteLink',
    'QuantumRepeater', 'RepeaterChain',
    'QuantumNetwork', 'QuantumNode', 'QuantumChannel',
]
