"""Own job admission, durable state transitions, and operation dispatch."""

from . import JobError
from .store import load, save
from .sum_integers import sum_integers

MAX_INPUT_LENGTH = 200
OPERATIONS = {"uppercase": str.upper, "sum-integers": sum_integers}


def submit(path, job_id, operation, text):
    if not job_id.strip():
        raise JobError("invalid-id", "The job ID must contain a non-space character.")
    if operation not in OPERATIONS:
        raise JobError("unknown-operation", "Choose a supported operation.")
    if not text or len(text) > MAX_INPUT_LENGTH:
        raise JobError("invalid-input", f"Input must contain 1–{MAX_INPUT_LENGTH} characters.")
    jobs = load(path)
    if job_id in jobs:
        raise JobError("duplicate-id", "The job ID already exists in this store.")
    job = {"id": job_id, "operation": operation, "input": text,
           "status": "queued", "result": None, "error": None}
    jobs[job_id] = job
    save(path, jobs)
    return job


def selected(jobs, job_id):
    if job_id not in jobs:
        raise JobError("job-not-found", "The selected job is absent from this store.")
    return jobs[job_id]


def show(path, job_id):
    return selected(load(path), job_id)


def run(path, job_id):
    jobs = load(path)
    job = selected(jobs, job_id)
    if job["status"] != "queued":
        raise JobError("job-not-queued", "Only a queued job can run.")
    job["status"] = "running"
    save(path, jobs)
    try:
        operation = OPERATIONS.get(job["operation"])
        if operation is None:
            raise JobError("unknown-operation", "The stored operation is unavailable.")
        job["result"] = operation(job["input"])
        job["status"] = "succeeded"
    except JobError as error:
        job["status"] = "failed"
        job["error"] = error.as_dict()
    save(path, jobs)
    return job
