from __future__ import annotations

from dataclasses import dataclass

EICAR_SIGNATURE = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
BLOCKED_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (EICAR_SIGNATURE, "EICAR_TEST_SIGNATURE"),
    (b"MZ\x90\x00", "EXECUTABLE_BINARY_HEADER"),
    (b"/JavaScript", "PDF_EMBEDDED_JAVASCRIPT"),
    (b"/Launch", "PDF_LAUNCH_ACTION"),
)


@dataclass(frozen=True)
class ScanResult:
    clean: bool
    reason: str | None = None


class MalwareScanner:
    """Local signature scanner adapter. Replace with ClamAV daemon in staging/production."""

    def scan_bytes(self, payload: bytes) -> ScanResult:
        for sig, reason in BLOCKED_SIGNATURES:
            if sig in payload:
                return ScanResult(clean=False, reason=reason)
        return ScanResult(clean=True, reason=None)
