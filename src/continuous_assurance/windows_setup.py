"""Lock setup and publish journal entries on NTFS using the checked file handles."""

from contextlib import contextmanager
import os
import stat

from . import windows_files as nt
from ._tools.runtime_checks import InstallationError


@contextmanager
def lock(path):
    try:
        # No sharing: another setup cannot open, rename or remove this lock
        # until the last handle closes (also on process termination).
        fd = nt.open_regular(path, access=nt.con.GENERIC_READ | nt.con.GENERIC_WRITE,
                             share=0, disposition=nt.OPEN_IF, flags=os.O_RDWR)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 32:
            raise InstallationError(f"setup.busy: Another setup owns {path}. Retry when it finishes.") from exc
        raise
    with nt.owned(fd):
        yield


def publish(source, target, token, expected):
    """Displace only the checked entry, then install without replacing a new arrival."""
    from .setup_transaction import copy, digest, file_observation, remove

    staged = target.with_name(f".#ca-setup-{token}-new")
    displaced = target.with_name(f".#ca-setup-{token}-old")
    nt.ensure_directory(target.parent)
    with nt.owned(nt.open_absolute(target.parent)) as parent:
        remove(staged)
        if source is not None:
            copy(source, staged)
        try:
            old = nt.child(parent, target.name, access=nt.con.GENERIC_READ | nt.con.DELETE)
        except FileNotFoundError:
            if expected is not None:
                raise InstallationError(f"setup.concurrent-edit: {target} disappeared during publication.") from None
        else:
            with nt.owned(old):
                directory = stat.S_ISDIR(os.fstat(old).st_mode)
                nt.plain(old, directory=directory)
                # A directory is renamed as a unit. Check its complete tree
                # again at the displaced name before allowing cleanup.
                if not directory and file_observation(old, target)[1] != expected:
                    raise InstallationError(f"setup.concurrent-edit: {target} changed during publication.")
                if expected is None:
                    raise InstallationError(f"setup.concurrent-edit: {target} appeared during publication.")
                nt.rename(old, parent, displaced.name)
            if directory and digest(displaced) != expected:
                # Keep the changed tree even if another writer has taken its
                # old name. Recovery will report both paths for inspection.
                with nt.owned(nt.child(parent, displaced.name, access=nt.con.DELETE | nt.con.GENERIC_READ)) as moved:
                    nt.rename(moved, parent, target.name)
                raise InstallationError(f"setup.concurrent-edit: {target} changed during publication.")
        if source is not None:
            with nt.owned(nt.child(parent, staged.name, access=nt.con.DELETE | nt.con.GENERIC_READ)) as new:
                nt.plain(new, directory=source.is_dir())
                nt.rename(new, parent, target.name)
