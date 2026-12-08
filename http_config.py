"""Verified TLS on both Raspberry Pi/Linux and Windows."""
import os
from pathlib import Path
import certifi

SYSTEM_CA = Path("/etc/ssl/certs/ca-certificates.crt")
CA_BUNDLE = (os.environ.get("REQUESTS_CA_BUNDLE")
             or os.environ.get("CURL_CA_BUNDLE")
             or (str(SYSTEM_CA) if SYSTEM_CA.is_file() else certifi.where()))
