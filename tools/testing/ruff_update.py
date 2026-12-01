"""Recognize a change confined to the development Ruff pin and its locked release."""

import tomllib


def _without_ruff_release(project_text: str, lock_text: str) -> tuple[str, dict, dict]:
    project = tomllib.loads(project_text)
    lock = tomllib.loads(lock_text)
    packages = lock['package']
    ruff, = (package for package in packages if package['name'] == 'ruff')
    local, = (package for package in packages if package['source'] == {'editable': '.'})
    version = ruff.pop('version')
    project['dependency-groups']['dev'].remove(f'ruff=={version}')
    local['metadata']['requires-dev']['dev'].remove({'name': 'ruff', 'specifier': f'=={version}'})
    local['dev-dependencies']['dev'].remove({'name': 'ruff'})
    for package in packages:
        groups = [package.get('dependencies', []), *package.get('optional-dependencies', {}).values(),
                  *package.get('dev-dependencies', {}).values()]
        if any(dep['name'] == 'ruff' for group in groups for dep in group):
            raise ValueError('another locked dependency uses Ruff')
    # Keep Ruff's registry, dependency edges and the rest of the lock in the comparison.
    ruff.pop('sdist')
    ruff.pop('wheels')
    return version, project, lock


def only_ruff_version_changed(old_project: str, old_lock: str, new_project: str, new_lock: str) -> bool:
    try:
        old_version, old_manifest, old_resolution = _without_ruff_release(old_project, old_lock)
        new_version, new_manifest, new_resolution = _without_ruff_release(new_project, new_lock)
    except (AttributeError, KeyError, TypeError, ValueError):
        return False
    return old_version != new_version and old_manifest == new_manifest and old_resolution == new_resolution
