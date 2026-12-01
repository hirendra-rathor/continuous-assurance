# Stored job

## state-definition

### state-description

Stored jobs retain submitted work and its execution outcome for later inspection.

### evidence

- [Service transitions](corpus:job-runner:service)
- [store validation](corpus:job-runner:store)

## state-implementation

### structure-and-representation

The selected JSON file stores job records. The service loads them as Python dictionaries containing the requested operation, input, status and outcome.

### state-operations

Submit adds a queued job; run updates execution status and outcome; show reads the current record.

### evidence

- [Persistence](corpus:job-runner:store)
- [execution](corpus:job-runner:service)
