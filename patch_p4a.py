import pathlib, PySide6

target = pathlib.Path(PySide6.__file__).parent / "scripts" / "deploy_lib" / "android" / "buildozer.py"
src = target.read_text()
anchor = 'self.set_value("app", "p4a.branch", "develop")'
assert anchor in src, "anchor not found - buildozer.py changed upstream"
pin = 'self.set_value("app", "p4a.commit", "3762c88c56e3443efb8eba2a02a2604b680240fd")'
if "p4a.commit" not in src:
    target.write_text(src.replace(anchor, anchor + "\n        " + pin))
    print("patched:", target)
else:
    print("already patched")
