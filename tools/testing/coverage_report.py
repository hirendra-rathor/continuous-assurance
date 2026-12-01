"""Combine Python coverage after every lane of the full software suite succeeds."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from tools.testing.inventory import SelectionError


def shard_files(root: Path, count: int, *, revision: str, run: str, attempt: str) -> list[Path]:
    """Require every fixed lane, choosing its latest attempt within this workflow run."""
    if count < 1 or not all((revision, run, attempt)) or not attempt.isdigit() or int(attempt) < 1:
        raise SelectionError('test-selection.incomplete-coverage: require a revision, CI run, attempt, and positive shard count')
    expected = [('parallel', f'{i}/{count}') for i in range(count)] + [('serial', None), ('journey', None)]
    reports, seen = {}, set()
    for path in sorted(root.rglob('result.json')):
        report = json.loads(path.read_text())
        partition = report.get('lane'), report.get('shard')
        reported_attempt = str(report.get('ci_attempt', ''))
        if (partition not in expected or not reported_attempt.isdigit()
                or not 1 <= int(reported_attempt) <= int(attempt)
                or (partition, int(reported_attempt)) in seen
                or report.get('stage') != 'main' or not report.get('full')
                or not report.get('coverage') or report.get('revision') != revision
                or report.get('ci_run') != run):
            raise SelectionError(f'test-selection.incomplete-coverage: incompatible evidence in {path}')
        seen.add((partition, int(reported_attempt)))
        previous = reports.get(partition)
        if previous is None or int(reported_attempt) > int(previous[1]['ci_attempt']):
            reports[partition] = (path, report)
    files = {}
    for partition, (path, report) in reports.items():
        # Successful jobs need not rerun. A failed latest attempt must never be
        # replaced by that partition's earlier passing coverage.
        if report.get('outcome') != 'pass':
            raise SelectionError(f'test-selection.incomplete-coverage: failed latest attempt in {path}')
        data = path.parent / '.coverage'
        sessions = [item['name'] for item in report.get('commands', [])
                    if item['name'] in ('parallel', 'serial', 'journey')]
        if not data.is_file() or sessions != [partition[0]]:
            raise SelectionError(f'test-selection.incomplete-coverage: missing or overlapping session/data in {path}')
        files[partition] = data
    if files.keys() != set(expected):
        missing = [partition for partition in expected if partition not in files]
        raise SelectionError(f'test-selection.incomplete-coverage: missing partitions {missing}')
    return [files[partition] for partition in expected]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--shards', required=True, type=int)
    args = parser.parse_args(argv)
    try:
        files = shard_files(args.directory, args.shards, revision=os.environ.get('GITHUB_SHA', ''),
                            run=os.environ.get('GITHUB_RUN_ID', ''), attempt=os.environ.get('GITHUB_RUN_ATTEMPT', ''))
        environment = {**os.environ, 'COVERAGE_FILE': str(Path('.coverage').resolve())}
        for arguments in (['combine', '--keep', *map(str, files)], ['xml'], ['html']):
            subprocess.run([sys.executable, '-m', 'coverage', *arguments], env=environment, check=True)
        return 0
    except (SelectionError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
