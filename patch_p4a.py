import pathlib, PySide6

base = (
    pathlib.Path(PySide6.__file__).parent
    / "scripts"
    / "deploy_lib"
    / "android"
    / "buildozer.py"
)
src = base.read_text()

# 1) пин p4a на коммит с рецептом python 3.11
anchor = 'self.set_value("app", "p4a.branch", "develop")'
assert anchor in src, "anchor not found - buildozer.py changed upstream"
pin = 'self.set_value("app", "p4a.commit", "3762c88c56e3443efb8eba2a02a2604b680240fd")'
if "p4a.commit" not in src:
    src = src.replace(anchor, anchor + "\n        " + pin)
    print("patched: p4a.commit")

# 2) добавляем pyserial в requirements
req_anchor = 'self.set_value("app", "requirements", "python3,shiboken6,PySide6")'
assert req_anchor in src, "requirements anchor not found"
new_req = 'self.set_value("app", "requirements", "python3,shiboken6,PySide6,pyserial")'
if "pyserial" not in src:
    src = src.replace(req_anchor, new_req)
    print("patched: requirements += pyserial")

# Include the tracked local binaries, without packing settings or private JSON.
src = src.replace(
    'self.set_value("app", "source.include_exts", include_exts,',
    'self.set_value("app", "source.include_exts", include_exts + ",bin,webp,txt",',
)
src = src.replace(
    'self.set_value("app", "android.permissions", permissions)',
    'self.set_value("app", "android.permissions", ", ".join(filter(None, [permissions, "android.permission.INTERNET"])))',
)

# Use an absolute path because Buildozer changes the working directory.
hook = pathlib.Path(__file__).with_name("android_hooks.py").resolve()
if 'self.set_value("app", "p4a.hook",' not in src:
    src = src.replace(
        anchor,
        anchor + f'\n        self.set_value("app", "p4a.hook", {str(hook)!r})',
        1,
    )

base.write_text(src)
print("patched:", base)

# Generate the embedded Android metadata from the same revision as the GitHub catalog.
root = pathlib.Path(__file__).resolve().parent
catalog = (root / "firmware/catalog.json").read_text(encoding="utf-8")
(root / "app/catalog_data.py").write_text("CATALOG_JSON = " + repr(catalog) + "\n", encoding="utf-8")
