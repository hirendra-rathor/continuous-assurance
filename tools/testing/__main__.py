"""Plan or run a repository checkpoint with explicit scope and per-session evidence."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time

from tools.testing.inventory import ROOT, SelectionError, load_inventory
from tools.testing.selection import STAGES, git, plan_selection


def commands(plan, inventory, *, workers: str, pytest: list[str], extra: list[str], shard: str | None,
             coverage: bool, directory: Path, lane: str | None = None) -> list[tuple[str, list[str]]]:
    result = []
    lane = lane or ("parallel" if shard else "all")
    index, count = (0, 1) if shard is None else map(int, shard.split('/'))
    if plan.documentation_only:
        if index != 0 or lane not in ("all", "parallel"):
            return result
        result.append(('git-diff-check', ['git', 'diff', '--check', plan.comparison, '--']))
        # Git's ordinary diff omits untracked documents, which are also inputs.
        for path in git(ROOT, 'ls-files', '--others', '--exclude-standard', '-z').split('\0'):
            if path and path in plan.changed:
                result.append((f'git-diff-check-untracked-{len(result)}',
                               ['git', 'diff', '--no-index', '--check', '--', os.devnull, path]))
        return result
    if index == 0 and lane in ("all", "parallel"):
        result.extend((target, ['make', '--no-print-directory', target]) for target in plan.checks)
    if not plan.expression:
        return result
    # Local checkpoints run their complete selection. The long journey remains
    # parallel-safe locally; hosted jobs give it an independent execution lane.
    lanes = ('parallel', 'serial') if lane == 'all' else (lane,)
    if plan.stage == 'routine': lanes = ('parallel',)
    elif plan.stage == 'sequential': lanes = ('serial',)
    for selected in lanes:
        category = {'serial': 'serial', 'journey': 'journey',
                    'parallel': 'not serial' if lane == 'all' else 'not serial and not journey'}[selected]
        expression = f'({plan.expression}) and ({category})'
        argv = [*pytest, '-o', 'addopts=-q --strict-markers', '-m', expression,
                '--durations=25', f'--junitxml={directory / (selected + ".xml")}']
        if selected == 'parallel' and workers:
            argv += ['-n', workers, '--dist=worksteal']
        if selected == 'parallel' and shard:
            argv += ['--validation-shard', shard]
        for path in plan.changed:
            if path in inventory.files:
                argv += ['--changed-test', path]
        if coverage:
            argv += ['--cov', f'--cov-config={ROOT / "pyproject.toml"}', '--cov-append', '--cov-report=']
        result.append((selected, argv + extra))
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=STAGES, default='pre-pr')
    parser.add_argument('--base')
    parser.add_argument('--component', action='append', default=[])
    parser.add_argument('--all', action='store_true', help='Select every component within the stage’s test layers.')
    parser.add_argument('--plan', action='store_true', help='Print the plan without executing checks.')
    parser.add_argument('--shard', default=os.environ.get('TEST_SHARD') or None, help='Partition the hosted parallel lane by INDEX/COUNT.')
    parser.add_argument('--lane', choices=('all', 'parallel', 'serial', 'journey'),
                        default=os.environ.get('TEST_LANE') or None,
                        help='Hosted execution category; local delivery checkpoints always run all selected categories.')
    parser.add_argument('--coverage', action='store_true', default=os.environ.get('COVERAGE') == '1')
    parser.add_argument('--report-dir', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.shard:
            try:
                index, count = map(int, args.shard.split('/'))
                if not 0 <= index < count: raise ValueError
            except ValueError as exc:
                raise SelectionError('test-selection.invalid-shard: use INDEX/COUNT with 0 <= INDEX < COUNT') from exc
            if args.stage in ('pre-commit', 'pre-pr'):
                raise SelectionError('test-selection.local-shard: local delivery checkpoints require their complete selection; unset TEST_SHARD')
        args.lane = args.lane or ('parallel' if args.shard else 'all')
        if args.lane not in ('all', 'parallel', 'serial', 'journey'):
            raise SelectionError('test-selection.invalid-lane: use all, parallel, serial, or journey')
        if args.stage in ('pre-commit', 'pre-pr') and args.lane != 'all':
            raise SelectionError('test-selection.local-lane: local delivery checkpoints require their complete selection; unset TEST_LANE')
        if args.shard and args.lane != 'parallel':
            raise SelectionError('test-selection.invalid-lane: only the parallel lane can be sharded')
        if args.lane != 'all' and args.stage in ('routine', 'sequential'):
            raise SelectionError('test-selection.invalid-lane: routine and sequential already select their execution category')
        workers = os.environ.get('PYTEST_WORKERS', '4')
        if workers and (not workers.isdigit() or int(workers) < 0):
            raise SelectionError('test-selection.invalid-workers: use a nonnegative count or an empty value')
        extra = shlex.split(os.environ.get('PYTEST_ARGS', ''))
        if extra and args.stage not in ('component', 'routine', 'sequential'):
            raise SelectionError('test-selection.checkpoint-filter: use make test for filtered investigation; checkpoints do not accept PYTEST_ARGS')
        # Pytest accepts clustered flags such as -qxm, which would replace the
        # lane marker. Recognize clusters before any option taking an argument.
        if any((arg.startswith('-') and not arg.startswith('--') and
                arg[1:].lstrip('qvsxhlV').startswith('m')) or
               arg.startswith(('--ignore', '--deselect')) for arg in extra):
            raise SelectionError('test-selection.checkpoint-filter: use make test for marker or path exclusions')
        inventory = load_inventory(ROOT)
        plan = plan_selection(inventory, ROOT, args.stage, base=args.base,
                              components=tuple(args.component), all_tests=args.all)
        planned = {**plan.as_dict(), 'shard': args.shard, 'lane': args.lane,
                   'workers': workers, 'coverage': args.coverage}
        print(json.dumps(planned, indent=2), flush=True)
        if args.plan:
            return 0
        reports = args.report_dir or ROOT / '.validation-reports'
        reports.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix=args.stage + '-', dir=reports))
        environment = dict(os.environ)
        # Each invocation owns fresh coverage data, even after a failed previous
        # run. Do not inherit pytest filters from a developer's interactive shell.
        environment.pop('PYTEST_ADDOPTS', None)
        environment['COVERAGE_FILE'] = str(directory / '.coverage')
        pytest = [sys.executable, '-m', 'pytest']
        execution = {**planned, 'commands': [], 'ci_run': environment.get('GITHUB_RUN_ID'),
                     'ci_attempt': environment.get('GITHUB_RUN_ATTEMPT')}
        report = directory / 'result.json'
        report.write_text(json.dumps(execution, indent=2) + '\n')
        failed = False
        for name, command in commands(plan, inventory, workers=workers, pytest=pytest, extra=extra,
                                      shard=args.shard, lane=args.lane, coverage=args.coverage, directory=directory):
            print(f'\n{name}: {shlex.join(command)}', flush=True)
            started = time.monotonic()
            has_output = False
            with (directory / (name + '.log')).open('w') as log:
                process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, text=True)
                try:
                    for line in process.stdout:
                        has_output = True
                        print(line, end='', flush=True)
                        log.write(line)
                        log.flush()
                    status = process.wait()
                except BaseException:
                    process.terminate()
                    try: process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    raise
            # A filtered lane/shard may have no selected cases. Other errors,
            # including collection or configuration failures, remain failures.
            empty = name in ('parallel', 'serial', 'journey') and status == 5
            # --no-index reports a clean addition as 1 with no output. A missing
            # file can also return 1, but emits a diagnostic and must fail.
            difference_only = (name.startswith('git-diff-check-untracked-')
                               and status == 1 and not has_output)
            failed |= status != 0 and not empty and not difference_only
            execution['commands'].append({'name': name, 'argv': command, 'exit_code': status,
                                          'empty': empty, 'seconds': round(time.monotonic() - started, 3)})
            if difference_only:
                execution['commands'][-1]['difference_only'] = True
            execution['outcome'] = 'fail' if failed else 'running'
            report.write_text(json.dumps(execution, indent=2) + '\n')
        if args.coverage and (directory / '.coverage').exists():
            for output in ('xml', 'html'):
                destination = directory / ('coverage.xml' if output == 'xml' else 'htmlcov')
                status = subprocess.call([sys.executable, '-m', 'coverage', output,
                                          '--rcfile', str(ROOT / 'pyproject.toml'),
                                          '-o' if output == 'xml' else '-d', str(destination)],
                                         cwd=ROOT, env=environment)
                failed |= status != 0
        execution['outcome'] = 'fail' if failed else 'pass'
        report.write_text(json.dumps(execution, indent=2) + '\n')
        print(f'\nValidation evidence: {report}', flush=True)
        return 1 if failed else 0
    except (SelectionError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
