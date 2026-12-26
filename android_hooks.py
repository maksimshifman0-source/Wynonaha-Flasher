"""Fix event forwarding in the pinned python-for-android Qt bootstrap."""

from pathlib import Path


def before_apk_build(toolchain):
    # p4a invokes this hook from the assembled distribution before rendering
    # the manifest. Fail loudly if the pinned bootstrap changes.
    activity = Path("src/main/java/org/kivy/android/PythonActivity.java")
    source = activity.read_text()
    if "long lastBackClick" in source:
        start = source.index("    long lastBackClick")
        end = source.index("    }", source.index("return super.onKeyDown", start))
        # QtActivity already dispatches KEYCODE_BACK. PythonActivity swallows
        # the first key after two seconds, even when it isn't Back.
        source = source[:start] + source[end + 5 :]
    if "lastBackClick" in source or "boolean onKeyDown(" in source:
        raise RuntimeError("Unexpected Android key handler")

    # Without the super call the system document picker never returns to Qt.
    result = "protected void onActivityResult(int requestCode, int resultCode, Intent intent) {"
    forward = "super.onActivityResult(requestCode, resultCode, intent);"
    if forward not in source:
        if result not in source:
            raise RuntimeError("Missing Qt activity result handler")
        source = source.replace(result, result + "\n        " + forward, 1)
    env = 'setEnvironmentVariable("ANDROID_PRIVATE", mFilesDirectory);'
    private = 'setEnvironmentVariable("WYNONAHA_LOCAL_DIR", getNoBackupFilesDir().getAbsolutePath());'
    if private not in source:
        if env not in source:
            raise RuntimeError("Missing Android storage initialization")
        source = source.replace(env, env + "\n        " + private, 1)
    activity.write_text(source)

    # Keep Android system edge gestures on Qt's key dispatch path, including
    # when targeting Android 16, where predictive Back is enabled by default.
    path = Path("templates/AndroidManifest.tmpl.xml")
    template = path.read_text()
    if "enableOnBackInvokedCallback" not in template:
        if "<application " not in template:
            raise RuntimeError("Missing application manifest")
        path.write_text(
            template.replace(
                "<application ",
                """<application
        {% if android_api|int >= 33 %}android:enableOnBackInvokedCallback="false"{% endif %}
        """,
                1,
            )
        )
    template = path.read_text()
    if "android.hardware.usb.host" not in template:
        path.write_text(
            template.replace(
                "<uses-sdk ",
                '<uses-feature android:name="android.hardware.usb.host" android:required="false" />\n    <uses-sdk ',
                1,
            )
        )
    start = "UsbHost.start(this);"
    if start not in source:
        source = source.replace(private, private + "\n        " + start, 1)
        activity.write_text(source)
    java = Path(__file__).resolve().parent / "android" / "UsbHost.java"
    activity.with_name(java.name).write_bytes(java.read_bytes())
    install_usb_driver()


def install_usb_driver():
    """Compile the pinned MIT usb-serial-for-android 3.12.0 sources with Qt."""
    from io import BytesIO
    from urllib.request import urlopen
    from zipfile import ZipFile

    revision = "4cb9e82cdcfa095eb2fe0b0bea9605f50bd8e2f2"
    url = "https://codeload.github.com/mik3y/usb-serial-for-android/zip/" + revision
    with urlopen(url, timeout=60) as response:
        archive = ZipFile(BytesIO(response.read()))
    root = "usb-serial-for-android-" + revision + "/"
    prefix = root + "usbSerialForAndroid/src/main/java/"
    for name in archive.namelist():
        if not name.startswith(prefix) or not name.endswith(".java"):
            continue
        target = Path("src/main/java") / name[len(prefix) :]
        target.parent.mkdir(parents=True, exist_ok=True)
        # Standalone sources have no library Gradle BuildConfig or AndroidX lint.
        code = (
            archive.read(name)
            .decode()
            .replace("import com.hoho.android.usbserial.BuildConfig;", "")
            .replace("BuildConfig.DEBUG", "false")
        )
        code = "\n".join(
            line
            for line in code.splitlines()
            if not line.strip().startswith(
                ("@IntDef(", "import androidx.annotation.IntDef;")
            )
        )
        target.write_text(code)
    license = Path("src/main/assets/usb-serial-LICENSE.txt")
    license.parent.mkdir(parents=True, exist_ok=True)
    license.write_bytes(archive.read(root + "LICENSE.txt"))
