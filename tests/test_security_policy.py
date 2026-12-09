"""Task G4: Verify RFC 9116 .well-known/security.txt and vulnerability disclosure policy in SECURITY.md."""

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_security_txt_rfc9116_and_disclosure_policy():
    sec_txt = (ROOT / ".well-known" / "security.txt").read_text(encoding="utf-8")
    assert "Contact: mailto:abhirsxn@gmail.com" in sec_txt
    assert "Contact: https://github.com/Abiress/abirqu/security/advisories/new" in sec_txt
    assert "Policy: https://github.com/Abiress/abirqu/blob/master/SECURITY.md" in sec_txt

    expires_line = next(l for l in sec_txt.splitlines() if l.startswith("Expires:"))
    expires_dt = datetime.fromisoformat(expires_line.split(":", 1)[1].strip().replace("Z", "+00:00"))
    assert expires_dt > datetime.now(timezone.utc)

    sec_md = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "https://github.com/Abiress/abirqu/security/advisories/new" in sec_md
    assert "abhirsxn@gmail.com" in sec_md
    assert "1.3.x" in sec_md
