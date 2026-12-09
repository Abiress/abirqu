# AbirQu Open-Core Business Model & Licensing Plan (Draft — Pending Owner Sign-Off)

> [!NOTE]
> **Status:** Draft created for Task **J1**. Final tier pricing, refund/SLA terms, and MIT vs. commercial distribution boundaries require formal sign-off from the company owner (**Abir Maheshwari / Artificial Quantum Dyson Intelligence Pvt Ltd**).

## 1. Why Open-Core Fits the MIT Licence

The core `abirqu` Python SDK and `gui/` IDE source code are published under the permissive **MIT Licence**. Anyone may inspect, fork, self-compile, or embed the MIT-licensed source code under MIT terms.

Commercial value therefore lives in **operational trust, convenience, support, and institutional compliance**, not restricting the MIT source code:

## 2. Proposed Product Tiers

| Tier | Target Audience | What Is Included | Price / Licensing Mechanism |
|---|---|---|---|
| **Community (Open Source)** | Individual learners, hobbyists, OSS contributors | Full MIT-licensed Python SDK (`pip install abirqu`), self-built desktop IDE, local simulators, 205 tutorials | Free (MIT Licence) |
| **Education / Academic Lab** | Universities, quantum computing bootcamps, research groups | Signed & notarized desktop installers (`F1`/`F2`), curated classroom lab bundles, priority email support, seat-based offline Ed25519 license keys (`ABIRQU1.*`) | Per-seat or department annual license (pricing TBD by owner) |
| **Pro / Commercial R&D** | Cryptography & space-systems engineers, consultants | Signed auto-updating Desktop IDE builds, PQC Inventory CI gate & PDF/CSV compliance reports (`E1`–`E3`), satellite TLE pass & RF/optical budget tooling (`D3`–`D5`), SLA response | Per-developer annual license (offline-verifiable `abirqu.licensing`) |
| **Enterprise / Regulated** | Financial institutions, defense/aerospace contractors, national labs | Air-gapped distribution bundle, SBOM (`sbom.cdx.json`) & signed provenance attestations (`F5`), dedicated onboarding, SSO/SAML & centralized audit logging (Planned), legal MSA | Annual enterprise contract (pricing TBD by owner) |

## 3. Hard Guardrails Before Commercial Billing

1. **Legal counsel review (`J2`, `J3`):** Privacy Policy / DPDP Act + GDPR review, Terms of Service, SLA / limitation of liability, and Indian/export-control review for cryptographic modules.
2. **Code-signing & notarization (`F1`, `F2`):** Never charge for unsigned installers or enable auto-updates without verified signatures.
3. **Owner sign-off (`J1`):** Finalize SKU names, INR/USD pricing, educational discount policy, and invoice/GST workflow before accepting paid customers.
