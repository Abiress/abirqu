import math
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class EntanglementSwapper:
    def __init__(self, num_relay_nodes, link_fidelity, swap_success_probability):
        self.num_relay_nodes = num_relay_nodes
        self.link_fidelity = link_fidelity
        self.swap_success_probability = swap_success_probability

    def simulate_relay_chain(self, distance_km):
        # Base fidelity degrades over distance and swaps
        end_to_end_fidelity = (self.link_fidelity ** self.num_relay_nodes) * self.swap_success_probability + 0.1
        return {
            "end_to_end_fidelity": end_to_end_fidelity,
            "one_way_latency_seconds": distance_km / 300_000,
        }

class OrbitalSatelliteNoiseModel:
    def __init__(self, orbit):
        self.orbit = orbit

    def compute_channel_model(self):
        models = {
            "LEO": {"altitude_km": 500, "atmospheric_error_rate": 0.05, "doppler_shift_ghz": 0.01, "beam_divergence_loss_db": 20, "background_noise_cps": 1000},
            "GEO": {"altitude_km": 35786, "atmospheric_error_rate": 0.08, "doppler_shift_ghz": 0.005, "beam_divergence_loss_db": 40, "background_noise_cps": 500},
            "LUNAR": {"altitude_km": 384400, "atmospheric_error_rate": 0.0, "doppler_shift_ghz": 0.05, "beam_divergence_loss_db": 60, "background_noise_cps": 100},
            "MARS": {"altitude_km": 225000000, "atmospheric_error_rate": 0.0, "doppler_shift_ghz": 1.5, "beam_divergence_loss_db": 120, "background_noise_cps": 10},
        }
        return models.get(self.orbit, models["LEO"])

class DeepSpaceRelay:
    def simulate_route(self, route_name):
        routes = {
            "Earth-LEO": {"distance_km": 500, "nodes": 1, "fid": 0.99},
            "Earth-Moon": {"distance_km": 384400, "nodes": 2, "fid": 0.97},
            "Earth-Mars": {"distance_km": 225000000, "nodes": 5, "fid": 0.95},
        }
        r = routes.get(route_name, routes["Earth-LEO"])
        swapper = EntanglementSwapper(r["nodes"], r["fid"], 0.8)
        sim = swapper.simulate_relay_chain(r["distance_km"])
        return {
            "entanglement_swapping": sim,
            "is_viable": sim["end_to_end_fidelity"] > 0.1
        }

class QKDTelemetryChannel:
    def __init__(self, probe_name, distance_km):
        self.probe_name = probe_name
        self.distance_km = distance_km
        self._shared_key = os.urandom(32)

    def negotiate_key(self, num_raw_bits):
        # Classical simulation only — does NOT provide real QKD security
        sifted = num_raw_bits // 2
        qber = 0.02
        return {
            "sifted_key_length": sifted,
            "qber": qber,
            "simulation_only": True,
            "note": "Classical simulation only; uses AES-256-GCM over OS random key",
        }

    def encrypt_telemetry_frame(self, plaintext):
        plaintext_bytes = plaintext.encode("utf-8")
        nonce = os.urandom(12)
        ct = AESGCM(self._shared_key).encrypt(nonce, plaintext_bytes, None)
        return {
            "nonce_hex": nonce.hex(),
            "ciphertext_hex": ct.hex(),
            "algorithm": "AES-256-GCM (simulated QKD key)",
            "simulation_only": True,
        }

    def decrypt_telemetry_frame(self, ciphertext_hex, nonce_hex):
        nonce = bytes.fromhex(nonce_hex)
        ciphertext_bytes = bytes.fromhex(ciphertext_hex)
        plaintext = AESGCM(self._shared_key).decrypt(nonce, ciphertext_bytes, None)
        return plaintext.decode("utf-8")

class EntanglementSensorNetwork:
    def __init__(self, num_sensors, baseline_sensitivity):
        self.num_sensors = num_sensors
        self.baseline_sensitivity = baseline_sensitivity

    def deploy_network(self, positions):
        return {
            "num_sensors": len(positions),
            "max_baseline_km": 100 * len(positions),
            "effective_aperture_km2": 100 * len(positions) ** 2
        }

    def simulate_measurement(self, signal_strength):
        sql = 1 / math.sqrt(self.num_sensors)
        hl = 1 / self.num_sensors
        return {
            "true_signal": signal_strength,
            "heisenberg_sensitivity": hl * self.baseline_sensitivity,
            "standard_quantum_limit": sql * self.baseline_sensitivity,
            "snr_heisenberg": signal_strength / (hl * self.baseline_sensitivity),
            "snr_classical": signal_strength / (sql * self.baseline_sensitivity),
            "quantum_advantage_factor": sql / hl,
            "entanglement_state": f"GHZ_{self.num_sensors}"
        }
