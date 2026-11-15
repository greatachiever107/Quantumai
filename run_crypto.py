"""Refresh the crypto tab: prices -> event study -> models and forecasts.

    python run_crypto.py            # fresh download, then everything
    python run_crypto.py --keep-cache
Crypto trades every day, so this can run daily (see .github/workflows/crypto_daily.yml).
Stops at the first step that fails (the event study is optional).
"""
import shutil
import subprocess
import sys

if "--keep-cache" not in sys.argv:
    shutil.rmtree("cache_crypto", ignore_errors=True)
for s, optional in (("fetch_crypto.py", False), ("event_study_crypto.py", True), ("model_crypto.py", False)):
    print(f"\n===== {s} =====", flush=True)
    if subprocess.run([sys.executable, s]).returncode != 0:
        if optional:
            print(f"WARNING: {s} failed - continuing.")
            continue
        sys.exit(f"Stopped: {s} failed.")
print("\nCrypto refresh done.")
