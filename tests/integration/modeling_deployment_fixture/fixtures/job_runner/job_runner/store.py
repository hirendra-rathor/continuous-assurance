"""Read one JSON collection and replace it atomically for a single writer."""

import json
import os
from pathlib import Path
import tempfile

from . import JobError

FIELDS = {"id", "operation", "input", "status", "result", "error"}


def valid_record(key, job):
    if not isinstance(job, dict) or set(job) != FIELDS:
        return False
    if not isinstance(key, str) or not key.strip() or job["id"] != key:
        return False
    if any(not isinstance(job[field], str) or not job[field]
           for field in ("operation", "input")):
        return False
    status, result, error = job["status"], job["result"], job["error"]
    if status in ("queued", "running"):
        return result is None and error is None
    if status == "succeeded":
        return type(result) in (str, int) and error is None
    if status == "failed":
        return (result is None and isinstance(error, dict)
                and set(error) == {"code", "message"}
                and all(isinstance(value, str) and value for value in error.values()))
    return False


def load(path):
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError) as error:
        raise JobError("store-read", "The job store cannot be read as UTF-8.") from error
    try:
        jobs = json.loads(text)
    except ValueError as error:
        raise JobError("store-invalid", "The existing job store is not valid JSON.") from error
    if not isinstance(jobs, dict) or not all(valid_record(k, v) for k, v in jobs.items()):
        raise JobError("store-invalid", "The existing job store has invalid records.")
    return jobs


def save(path, jobs):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".job-runner-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(jobs, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temporary, path)
    except OSError as error:
        raise JobError("store-write", "The job store could not be replaced.") from error
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                raise JobError("store-write", "The temporary job store could not be removed.") from error
