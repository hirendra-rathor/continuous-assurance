# Job Runner

This small Python source fixture provides synchronous job submission, execution,
and inspection through `python -m job_runner`. It uses only the standard library.
Run commands from this directory and choose a JSON store outside the source tree:

```sh
python -m job_runner --store /absolute/existing-directory/jobs.json submit job-1 uppercase 'Hello world'
python -m job_runner --store /absolute/existing-directory/jobs.json run job-1
python -m job_runner --store /absolute/existing-directory/jobs.json show job-1
```

The CLI prints a JSON result or diagnostic. The service owns admission and state
changes; the store reads and replaces the collection. Use one writer per store.
A missing store starts empty. An existing invalid store is preserved and rejected.
Loading checks record shape; it does not reapply submission's current operation
registry or 200-character admission limit. A structurally valid queued record
can therefore name an unavailable operation. Running it saves `running`, then
records `failed` with `unknown-operation`.

Execution saves `running` before dispatch and a terminal state afterwards. A
process interruption or failed final save can leave a job in `running`; inspection
shows that state, and execution refuses to retry it. Temporary-file replacement
protects ordinary writes from partial JSON content but does not make execution
transactional or provide crash recovery.
