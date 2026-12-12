import pathlib, PySide6

base = pathlib.Path(PySide6.__file__).parent / "scripts" / "deploy_lib" / "android" / "buildozer.py"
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

base.write_text(src)
print("patched:", base)
