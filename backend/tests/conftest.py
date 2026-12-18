import os
import sys
import tempfile
from pathlib import Path

# Configure the app BEFORE it is imported anywhere.
_tmp = tempfile.mkdtemp(prefix="opscrew-test-")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_tmp}/test.db",
    "SECRET_KEY": "test-secret",
    "OPENAI_API_KEY": "",            # force deterministic demo mode
    "TASK_RUNNER": "thread",
    "APPROVAL_POLL_SECONDS": "0.1",
    "APPROVAL_TIMEOUT_SECONDS": "30",
    "VECTOR_STORE_ENABLED": "false",
    "SEED_DEMO_DATA": "true",
})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
