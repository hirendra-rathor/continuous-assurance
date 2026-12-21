"""Place shared qualification cases on available GitHub runners without narrowing coverage."""

from copy import deepcopy

from .contracts import QualificationError, digest, validate
from .plan import WINDOWS_TARGET, validate_plan

RUNNERS = {
    "Linux-x86_64": "ubuntu-24.04",
    "Linux-aarch64": "ubuntu-24.04-arm",
    "Darwin-x86_64": "macos-15-intel",
    "Darwin-arm64": "macos-15",
    WINDOWS_TARGET: "windows-2025",
}
# Public PyPA manifest bytes and Docker-Content-Digest agreed when pinned.
# These are execution facilities; distribution/opa/release.json owns support claims.
IMAGES = {
    ("Linux-x86_64", "glibc", "2.17"): "quay.io/pypa/manylinux2014_x86_64@sha256:62eeff30ef134a85ec0f97109e008a319b0315ca5e8a6d754ee771556c02622a",
    ("Linux-aarch64", "glibc", "2.17"): "quay.io/pypa/manylinux2014_aarch64@sha256:101d2292840109c9d329fcfcd7b89b46f59e19ca23cbfdcf059fb389994665fc",
    ("Linux-x86_64", "musl", "1.2"): "quay.io/pypa/musllinux_1_2_x86_64@sha256:cf82db9d8dc8c5c2cb27f422208baf266ebc8ad70be4ab1bc79bcc8807a6432d",
    ("Linux-aarch64", "musl", "1.2"): "quay.io/pypa/musllinux_1_2_aarch64@sha256:6cdf1dca55fa6fb1e689e7516e465b51eed1f822167386d61102116c49235d6f",
}


def smoke_placements(plan):
    """Place each wheel smoke case on its native runner or record the missing facility."""
    jobs, blocked = [], []
    for case in plan["cases"]:
        target, environment = case["target"], case["environment"]
        runner = RUNNERS.get(target)
        image = IMAGES.get((target, environment, case.get("minimum")), "")
        # A pinned macOS runner can exercise its own release series without a container.
        if environment == "macos":
            major = case["minimum"].removesuffix(".0")
            suffix = "-intel" if target == "Darwin-x86_64" else ""
            if runner != f"macos-{major}{suffix}":
                runner = None
        elif environment != "native" and not image:
            runner = None
        if not case["wheel_platforms"]:
            reason = "The target has no declared packaged wheel."
        elif not runner:
            reason = "No configured host establishes this required OS/libc environment."
        else:
            jobs.append({"id": "smoke-" + case["id"], "operation": "smoke", "case_id": case["id"],
                         "runner": runner, "python": case["python"], "container": image})
            continue
        blocked.append({"case_id": case["id"], "reason": reason})
    return jobs, blocked


def make_execution(plan, *, revision, run_id, attempt, origin="github"):
    """Retain every planned case, either as an executable job or a stated blocker."""
    validate_plan(plan)
    if "journeys" not in plan:
        raise QualificationError("hosted-journeys", "Select the reference journeys and an explicit upgrade baseline.")
    jobs, blocked = smoke_placements(plan)
    reference = plan["journeys"]["case_id"]
    placement = next((job for job in jobs if job["case_id"] == reference), None)
    if placement is None:
        raise QualificationError("hosted-reference", "The journey reference case has no executable placement.")
    jobs.append({**placement, "id": "journey-" + reference, "operation": "journey"})
    execution = {"plan": deepcopy(plan), "revision": revision, "run_id": run_id, "attempt": attempt, "origin": origin,
                 "jobs": jobs, "blocked": blocked}
    execution["execution_id"] = digest(execution)
    validate("execution", execution)
    return execution


def validate_execution(execution, *, revision, run_id, attempt):
    validate("execution", execution)
    if (execution["revision"], execution["run_id"], execution["attempt"]) != (revision, run_id, attempt):
        raise QualificationError("execution-attempt", "Use one revision, workflow run and complete attempt; rerun all jobs.")
    expected = make_execution(execution["plan"], revision=revision, run_id=run_id, attempt=attempt,
                              origin=execution["origin"])
    if execution != expected:
        raise QualificationError("execution-mismatch", "The execution manifest or runner placement changed; create a new plan.")


def find_job(execution, job_id):
    job = next((item for item in execution["jobs"] if item["id"] == job_id), None)
    if job is None:
        raise QualificationError("unknown-job", job_id)
    return job
