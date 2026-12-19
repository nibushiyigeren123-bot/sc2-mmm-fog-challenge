"""Read local Blizzard assets without writing to the installation."""
import argparse
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import fnmatch
from pathlib import Path


class Casc:
    def __init__(self, library, install):
        self.dll = dll = c.WinDLL(str(library.resolve()), use_last_error=True)
        for name, result, args in (
            ("CascOpenStorage", c.c_bool, [c.c_char_p, w.DWORD, c.POINTER(w.HANDLE)]),
            ("CascGetStorageInfo", c.c_bool, [w.HANDLE, c.c_int, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t)]),
            ("CascFindFirstFile", w.HANDLE, [w.HANDLE, c.c_char_p, c.c_void_p, c.c_char_p]),
            ("CascFindNextFile", c.c_bool, [w.HANDLE, c.c_void_p]),
            ("CascFindClose", c.c_bool, [w.HANDLE]),
            ("CascOpenFile", c.c_bool, [w.HANDLE, c.c_char_p, w.DWORD, w.DWORD, c.POINTER(w.HANDLE)]),
            ("CascGetFileSize", w.DWORD, [w.HANDLE, c.POINTER(w.DWORD)]),
            ("CascReadFile", c.c_bool, [w.HANDLE, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)]),
            ("CascCloseFile", c.c_bool, [w.HANDLE]),
            ("CascCloseStorage", c.c_bool, [w.HANDLE]),
        ):
            fn = getattr(dll, name)
            fn.restype, fn.argtypes = result, args
        self.storage = handle = w.HANDLE()
        if not dll.CascOpenStorage(str(install).encode("mbcs"), 0xffffffff, c.byref(handle)):
            raise OSError(f"CascOpenStorage {install}: {c.get_last_error()}")

    def names(self, pattern):
        dll, size, needed = self.dll, w.DWORD(), c.c_size_t()
        if not dll.CascGetStorageInfo(self.storage, 1, c.byref(size), c.sizeof(size), c.byref(needed)):
            raise OSError(f"CascGetStorageInfo: {c.get_last_error()}")
        row = c.create_string_buffer(4096)
        find = dll.CascFindFirstFile(self.storage, b"*", row, None)
        if find in (None, c.c_void_p(-1).value):
            raise OSError(f"CascFindFirstFile: {c.get_last_error()}")
        try:
            for i in range(size.value):
                name = row.value.decode("mbcs")
                if fnmatch.fnmatchcase(name.casefold(), pattern.casefold()):
                    yield name
                if i + 1 < size.value and not dll.CascFindNextFile(find, row):
                    break
        finally:
            dll.CascFindClose(find)

    def read(self, name):
        dll, handle, high, received = self.dll, w.HANDLE(), w.DWORD(), w.DWORD()
        if not dll.CascOpenFile(self.storage, name.encode("mbcs"), 0xffffffff, 0, c.byref(handle)):
            raise FileNotFoundError(f"{name} (CascOpenFile {c.get_last_error()})")
        try:
            size = dll.CascGetFileSize(handle, c.byref(high))
            if size in (0, 0xffffffff) or high.value:
                raise ValueError(f"Missing or unsupported-size archive asset: {name} ({high.value}:{size})")
            buffer = c.create_string_buffer(size)
            if not dll.CascReadFile(handle, buffer, size, c.byref(received)) or received.value != size:
                raise OSError(f"CascReadFile {name}: {received.value}/{size} bytes, error {c.get_last_error()}")
            return buffer.raw
        finally:
            dll.CascCloseFile(handle)

    def close(self):
        self.dll.CascCloseStorage(self.storage)


@contextmanager
def open_casc(library, install):
    store = Casc(library, install)
    try:
        yield store
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dll", required=True, type=Path)
    parser.add_argument("--install", required=True, type=Path)
    select = parser.add_mutually_exclusive_group(required=True)
    select.add_argument("--list", metavar="PATTERN")
    select.add_argument("--extract", nargs=2, action="append", metavar=("ASSET", "OUTPUT"))
    args = parser.parse_args()
    with open_casc(args.dll, args.install) as store:
        if args.list is not None:
            print("\n".join(store.names(args.list)))
        else:
            for name, target in args.extract:
                blob = store.read(name)
                path = Path(target).resolve()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blob)
                print(f"{len(blob)} bytes {name} -> {path}")


if __name__ == "__main__":
    main()
