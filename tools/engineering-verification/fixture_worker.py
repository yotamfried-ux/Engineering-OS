"""Execute the fixed compile fixture in a bounded operator-owned subprocess."""

import json
from pathlib import Path
import sys

from fixture_dispatch import WorkerUncertain, _validate_result, dispatch_run_id
from isolated_fixture import ObservationBlocked, bounded_stdout, run_fixture
from research_api import _unique_fields


_MAX_SECONDS = 90
_MAX_BYTES = 128 * 1024


def collect_worker(command, *, timeout=_MAX_SECONDS, byte_limit=_MAX_BYTES):
    """Collect one bounded worker reply, holding dispatch when its outcome is uncertain."""
    try:
        output, status = bounded_stdout(command, timeout=timeout, byte_limit=byte_limit, process_group=True)
        if status:
            raise WorkerUncertain("WORKER_EXIT")
        document = json.loads(output, object_pairs_hook=_unique_fields)
        json.dumps(document, allow_nan=False)
        return document
    except (OSError, ValueError, RecursionError, ObservationBlocked) as exc:
        raise WorkerUncertain("WORKER_OUTCOME_UNVERIFIED") from exc


def supervise_fixture(job):
    command = [sys.executable, "-EBs", str(Path(__file__).resolve()), dispatch_run_id(job), job["tenant"]]
    result = collect_worker(command)
    if not _validate_result(result, job):
        raise WorkerUncertain("WORKER_RESULT_UNVERIFIED")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(2)
    print(json.dumps(run_fixture(run_id=sys.argv[1], tenant=sys.argv[2]), sort_keys=True))
