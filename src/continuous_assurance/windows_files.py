"""Acquire local NTFS entries by handle, independently of the process working directory.

Only the drive root is opened by absolute name. NtCreateFile accepts a directory
handle and one child name; pywin32 supplies enumeration, link inspection, and
disposition on the acquired handles. Return CRT descriptors so callers use the same
fstat, bounded reads, and close semantics as on POSIX.
"""

from contextlib import closing, contextmanager
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
import msvcrt
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import struct
from types import SimpleNamespace

import pywintypes
import win32api
import win32con as con
import win32file as fs
import winioctlcon

from .repository_files import InputError


class _UnicodeString(C.Structure):
    _fields_ = [("length", W.USHORT), ("capacity", W.USHORT), ("buffer", W.LPWSTR)]


class _ObjectAttributes(C.Structure):
    _fields_ = [("length", W.ULONG), ("parent", W.HANDLE), ("name", C.POINTER(_UnicodeString)),
                ("attributes", W.ULONG), ("security", W.LPVOID), ("quality", W.LPVOID)]


class _IoStatus(C.Structure):
    _fields_ = [("status", W.LPVOID), ("information", C.c_size_t)]


class _RenameInformation(C.Structure):
    # FileName starts directly after FileNameLength, before tail padding.
    _fields_ = [("replace", W.BOOLEAN), ("parent", W.HANDLE), ("length", W.ULONG),
                ("name", W.WCHAR * 256)]


_nt = C.WinDLL("ntdll")
_create = _nt.NtCreateFile
_create.argtypes = [C.POINTER(W.HANDLE), W.DWORD, C.POINTER(_ObjectAttributes), C.POINTER(_IoStatus),
                    W.LPVOID, W.ULONG, W.ULONG, W.ULONG, W.ULONG, W.LPVOID, W.ULONG]
_create.restype = W.LONG
_set_info = _nt.NtSetInformationFile
_set_info.argtypes = [W.HANDLE, C.POINTER(_IoStatus), W.LPVOID, W.ULONG, W.ULONG]
_set_info.restype = W.LONG
_nt.RtlNtStatusToDosError.argtypes = [W.LONG]
_nt.RtlNtStatusToDosError.restype = W.ULONG

# NtCreateFile uses NT dispositions, not the Win32 CREATE_* constants.
OPEN, CREATE, OPEN_IF = 1, 2, 3
_SYNC, _OPEN_REPARSE_POINT = 0x20, 0x00200000
_CASE_INSENSITIVE = 0x40
# FILE_READ_ATTRIBUTES with FILE_READ_DATA/LIST_DIRECTORY or FILE_TRAVERSE.
_READ_ATTRIBUTES = 0x80
_READ = 0x80 | 0x01
_TRAVERSE = 0x80 | 0x20
_SHARE_READ = con.FILE_SHARE_READ
_SHARE_DIRECTORY = _SHARE_READ | con.FILE_SHARE_WRITE


def _call(operation, *args):
    try:
        return operation(*args)
    except pywintypes.error as exc:
        # Translate missing entries, name collisions and permissions to the
        # same OSError subclasses the portable callers handle.
        raise C.WinError(exc.winerror) from exc


def _check_status(status):
    if status < 0:
        raise C.WinError(_nt.RtlNtStatusToDosError(status))


def _reserved(name):
    if hasattr(os.path, "isreserved"):
        return os.path.isreserved(name)
    return PureWindowsPath(name).is_reserved()  # Python 3.11 and 3.12


def component(name):
    if (not name or name in {".", ".."} or name.endswith((" ", "."))
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or _reserved(name) or len(name.encode("utf-16-le")) > 510):
        raise OSError(f"Expected a single NTFS filename, got {name!r}.")
    return name


def _descriptor(handle, flags):
    try:
        return msvcrt.open_osfhandle(handle, flags | os.O_BINARY | os.O_NOINHERIT)
    except BaseException:
        win32api.CloseHandle(handle)
        raise


def child(parent, name, *, access=_READ, share=_SHARE_READ, disposition=OPEN, flags=os.O_RDONLY,
          directory=False):
    """Open the entry itself. The caller decides whether its type is permitted."""
    return _open_relative(parent, component(name), access, share, disposition, flags, directory)


def _open_relative(parent, name, access, share, disposition, flags, directory):
    buf = C.create_unicode_buffer(name)
    size = len(name.encode("utf-16-le"))
    string = _UnicodeString(size, size + 2, C.cast(buf, W.LPWSTR))
    attrs = _ObjectAttributes(C.sizeof(_ObjectAttributes), msvcrt.get_osfhandle(parent), C.pointer(string),
                              _CASE_INSENSITIVE, None, None)
    handle = W.HANDLE()
    status = _create(C.byref(handle), access | con.SYNCHRONIZE, C.byref(attrs), C.byref(_IoStatus()), None,
                     con.FILE_ATTRIBUTE_NORMAL, share, disposition,
                     _SYNC | _OPEN_REPARSE_POINT | (1 if directory else 0), None, 0)
    _check_status(status)
    return _descriptor(handle.value, flags)


@contextmanager
def owned(fd):
    try:
        yield fd
    finally:
        os.close(fd)


def plain(fd, *, directory):
    info = os.fstat(fd)
    if (not info.st_ino or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise OSError("Expected an ordinary directory." if directory else "Expected an ordinary file.")
    return info


def descend(parent, parts):
    fd = os.dup(parent)
    try:
        for i, part in enumerate(parts):
            following = child(fd, part, access=_READ if i + 1 == len(parts) else _TRAVERSE,
                              directory=True, share=_SHARE_DIRECTORY)
            os.close(fd)
            fd = following
            plain(fd, directory=True)
        return fd
    except BaseException:
        os.close(fd)
        raise


def open_absolute(path):
    if not re.fullmatch(r"[A-Za-z]:\\", path.anchor):
        raise OSError("Select an absolute directory on a local NTFS drive.")
    if (_call(fs.GetDriveType, path.anchor) not in (con.DRIVE_FIXED, con.DRIVE_REMOVABLE)
            or _call(win32api.GetVolumeInformation, path.anchor)[-1] != "NTFS"):
        raise OSError("Select a local NTFS drive.")
    access = _TRAVERSE if len(path.parts) > 1 else _READ
    handle = _call(fs.CreateFile, path.anchor, access, _SHARE_DIRECTORY | con.FILE_SHARE_DELETE,
                   None, con.OPEN_EXISTING, con.FILE_FLAG_BACKUP_SEMANTICS | fs.FILE_FLAG_OPEN_REPARSE_POINT, None)
    with owned(_descriptor(handle.Detach(), os.O_RDONLY)) as drive:
        plain(drive, directory=True)
        return descend(drive, path.parts[1:])


@dataclass(frozen=True)
class DirectoryEntry:
    name: str
    attributes: int
    metadata: dict

    def stat(self, *, follow_symlinks):
        assert not follow_symlinks
        # Inventory uses the metadata in this handle's directory enumeration.
        # Do not reopen a path to stat a name which may have been replaced.
        data = self.metadata
        reparse = self.attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        mode = (stat.S_IFLNK if reparse else stat.S_IFDIR if self.attributes & stat.FILE_ATTRIBUTE_DIRECTORY
                else stat.S_IFREG)
        return SimpleNamespace(st_mode=mode, st_size=data["EndOfFile"], st_ino=data["FileId"],
                               st_mtime_ns=int(data["LastWriteTime"].timestamp() * 1_000_000_000),
                               st_ctime_ns=int(data["ChangeTime"].timestamp() * 1_000_000_000))

    def is_dir(self, *, follow_symlinks):
        assert not follow_symlinks
        return bool(self.attributes & stat.FILE_ATTRIBUTE_DIRECTORY
                    and not self.attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _directory_entries(fd):
    handle = msvcrt.get_osfhandle(fd)
    while batch := _call(fs.GetFileInformationByHandleEx, handle, fs.FileIdBothDirectoryInfo):
        for item in batch:
            if item["FileName"] not in {".", ".."}:
                yield DirectoryEntry(item["FileName"], item["FileAttributes"], item)


def _entries(fd):
    # An empty NT name opens the directory identified by fd itself. Each scan
    # gets its own enumeration cursor even when readers share a pinned root.
    with owned(_open_relative(fd, "", _READ, _SHARE_DIRECTORY, OPEN, os.O_RDONLY, directory=True)) as scan_fd:
        yield from _directory_entries(scan_fd)


def scandir(fd):
    return closing(_entries(fd))


def open_member(parent, name, *, directory, spelling):
    """Return a descriptor or an internal relative link read from the same handle."""
    fd = child(parent, name, share=_SHARE_DIRECTORY)
    try:
        if not spelling:
            raise InputError("corpus.input-path-invalid", f"Path component {name!r} does not match its directory entry.")
        info = os.fstat(fd)
        if stat.S_ISDIR(info.st_mode) and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return fd, None
        # Reopen the pinned object with write sharing denied before inspecting
        # reparse data or returning a readable file to the caller.
        pinned = _open_relative(fd, "", _READ, _SHARE_READ, OPEN, os.O_RDONLY, directory=False)
        os.close(fd)
        fd = pinned
        info = os.fstat(fd)
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            tag = _call(fs.GetFileInformationByHandleEx, msvcrt.get_osfhandle(fd), fs.FileAttributeTagInfo)
            if tag["ReparseTag"] != stat.IO_REPARSE_TAG_SYMLINK:
                raise InputError("corpus.input-path-invalid", f"Refusing a junction or unsupported reparse point at {name!r}.")
            raw = _call(fs.DeviceIoControl, msvcrt.get_osfhandle(fd), winioctlcon.FSCTL_GET_REPARSE_POINT,
                        None, 16 * 1024)
            # REPARSE_DATA_BUFFER: use the substitute name (the target NTFS
            # would resolve), never the optional display name.
            if len(raw) < 20:
                raise InputError("corpus.input-path-invalid", f"Symlink {name!r} has invalid reparse data.")
            offset, length, _, _, flags = struct.unpack_from("<HHHHI", raw, 8)
            if flags != 1 or offset % 2 or not length or length % 2 or 20 + offset + length > len(raw):
                raise InputError("corpus.input-path-invalid", f"Symlink {name!r} has no relative target.")
            try:
                link = raw[20 + offset:20 + offset + length].decode("utf-16-le").replace("\\", "/")
            except UnicodeError as exc:
                raise InputError("corpus.input-path-invalid", f"Symlink {name!r} has an invalid target.") from exc
        else:
            if directory and not stat.S_ISDIR(info.st_mode):
                raise NotADirectoryError(name)
            return fd, None
    except BaseException:
        os.close(fd)
        raise
    os.close(fd)
    return None, link


def rename(fd, parent, name, *, replace=False):
    # Pass a single NT filename and the destination directory handle directly.
    # Do not let a Win32 pathname conversion resolve against the process cwd.
    name = component(name)
    info = _RenameInformation(replace, msvcrt.get_osfhandle(parent), len(name.encode("utf-16-le")), name)
    _check_status(_set_info(msvcrt.get_osfhandle(fd), C.byref(_IoStatus()), C.byref(info),
                            C.sizeof(info), 10))  # FileRenameInformation


def discard(fd):
    _call(fs.SetFileInformationByHandle, msvcrt.get_osfhandle(fd), fs.FileDispositionInfo, True)


def remove_entry(parent, name):
    """Delete setup's staged tree without changing read-only attributes on other hard links."""
    try:
        fd = child(parent, name, access=_READ | con.DELETE)
    except FileNotFoundError:
        return
    with owned(fd):
        directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        plain(fd, directory=directory)
        if directory:
            names = [entry.name for entry in _directory_entries(fd)]
            for member in names:
                remove_entry(fd, member)
        # FileDispositionInformationEx supports DELETE | POSIX_SEMANTICS |
        # IGNORE_READONLY_ATTRIBUTE on the selected local NTFS volume.
        flags = W.ULONG(0x01 | 0x02 | 0x10)
        _check_status(_set_info(msvcrt.get_osfhandle(fd), C.byref(_IoStatus()), C.byref(flags),
                                C.sizeof(flags), 64))


def entry_stat(parent, name):
    with owned(child(parent, name, access=_READ_ATTRIBUTES, share=_SHARE_DIRECTORY)) as fd:
        return os.fstat(fd)


def ensure_child_directory(parent, name, *, exist_ok):
    fd = child(parent, name, directory=True, disposition=OPEN_IF if exist_ok else CREATE, share=_SHARE_DIRECTORY)
    try:
        plain(fd, directory=True)
        return fd
    except BaseException:
        os.close(fd)
        raise


def atomic_write_at(parent, name, content, *, replace, staging_name):
    component(name)
    if replace:
        try:
            existing = child(parent, name)
        except FileNotFoundError:
            pass
        else:
            with owned(existing):
                plain(existing, directory=False)
    with owned(child(parent, staging_name, access=con.GENERIC_WRITE | con.DELETE,
                     disposition=CREATE, flags=os.O_WRONLY, share=0)) as staged:
        try:
            with os.fdopen(staged, "wb", closefd=False) as stream:
                stream.write(content)
                stream.flush()
                os.fsync(staged)
            rename(staged, parent, name, replace=replace)
        except BaseException:
            discard(staged)
            raise


def open_regular(path, *, access=_READ, share=_SHARE_READ, disposition=OPEN, flags=os.O_RDONLY):
    with owned(open_absolute(path.parent)) as parent:
        fd = child(parent, path.name, access=access, share=share, disposition=disposition, flags=flags)
    try:
        plain(fd, directory=False)
        return fd
    except BaseException:
        os.close(fd)
        raise


def ensure_directory(path):
    """Create missing children beneath checked handles; never traverse a junction."""
    with owned(open_absolute(Path(path.anchor))) as root:
        fd = os.dup(root)
        try:
            for name in path.parts[1:]:
                following = child(fd, name, directory=True, disposition=OPEN_IF, share=_SHARE_DIRECTORY)
                os.close(fd)
                fd = following
                plain(fd, directory=True)
        finally:
            os.close(fd)


def make_directory(path):
    with owned(open_absolute(path.parent)) as parent:
        with owned(child(parent, path.name, directory=True, disposition=CREATE)) as fd:
            plain(fd, directory=True)
