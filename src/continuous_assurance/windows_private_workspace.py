"""Create a private NTFS directory with an inheritable user-only DACL at creation."""

from contextlib import closing
from pathlib import Path
from uuid import uuid4

import ntsecuritycon as rights
import pywintypes
import win32api
import win32con as con
import win32file
import win32profile
import win32security as security

from .protected_state import trusted_directory


def _check_parent(parent, user):
    # Walk from the volume down. Another account with DELETE_CHILD on a
    # parent can replace even a child with a protected DACL.
    trusted = (user, security.CreateWellKnownSid(security.WinLocalSystemSid),
               security.CreateWellKnownSid(security.WinBuiltinAdministratorsSid),
               security.LookupAccountName(None, r"NT SERVICE\TrustedInstaller")[0])
    replace = (con.DELETE | con.WRITE_DAC | con.WRITE_OWNER | rights.FILE_DELETE_CHILD
               | rights.FILE_WRITE_ATTRIBUTES | con.GENERIC_ALL | con.GENERIC_WRITE)
    for part in (*reversed(parent.parents), parent):
        descriptor = security.GetNamedSecurityInfo(
            str(part), security.SE_FILE_OBJECT,
            security.OWNER_SECURITY_INFORMATION | security.DACL_SECURITY_INFORMATION,
        )
        acl = descriptor.GetSecurityDescriptorDacl()
        if descriptor.GetSecurityDescriptorOwner() not in trusted or acl is None:
            raise PermissionError(f"Unprotected profile path at {part}.")
        unsafe = replace
        if part == parent:
            unsafe |= rights.FILE_ADD_FILE | rights.FILE_ADD_SUBDIRECTORY
        for index in range(acl.GetAceCount()):
            ace = acl.GetAce(index)
            kind, flags = ace[0]
            if flags & con.INHERIT_ONLY_ACE or kind == security.ACCESS_DENIED_ACE_TYPE:
                continue
            if ace[1] & unsafe and ace[-1] not in trusted:
                raise PermissionError(f"Another account can modify the profile path at {part}.")
    # Verify the local NTFS volume and every directory component by handle.
    trusted_directory(parent)


def create_directory(prefix):
    try:
        with closing(security.OpenProcessToken(win32api.GetCurrentProcess(), con.TOKEN_QUERY)) as token:
            user = security.GetTokenInformation(token, security.TokenUser)[0]
            parent = Path(win32profile.GetUserProfileDirectory(token))
        _check_parent(parent, user)
        sid = security.ConvertSidToStringSid(user)
        attributes = pywintypes.SECURITY_ATTRIBUTES()
        attributes.SECURITY_DESCRIPTOR = security.ConvertStringSecurityDescriptorToSecurityDescriptor(
            f"D:P(A;OICI;FA;;;{sid})", security.SDDL_REVISION_1,
        )
        directory = parent / (prefix + uuid4().hex)
        win32file.CreateDirectory(str(directory), attributes)
        return directory
    except pywintypes.error as exc:
        raise OSError(str(exc)) from exc
