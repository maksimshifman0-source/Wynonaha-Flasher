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
