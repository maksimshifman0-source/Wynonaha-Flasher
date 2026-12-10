import subprocess
from pathlib import Path

# Папка репозитория — на уровень выше app/
REPO_DIR = Path(__file__).resolve().parent.parent


def sync_firmware(message: str = "Обновление прошивок") -> tuple[bool, str]:
    """Коммитит и пушит только firmware/ в ветку main."""
    try:
        def run(args: list) -> tuple[int, str]:
            r = subprocess.run(["git", *args], cwd=REPO_DIR,
                               capture_output=True, text=True)
            return r.returncode, (r.stdout + r.stderr).strip()

        rc, out = run(["add", "firmware"])
        if rc != 0:
            return False, f"git add: {out}"

        # Если в firmware/ ничего не изменилось — пушить нечего
        rc, out = run(["diff", "--cached", "--quiet"])
        if rc == 0:
            return True, "Изменений в прошивках нет — нечего отправлять"

        rc, out = run(["commit", "-m", message])
        if rc != 0:
            return False, f"git commit: {out}"

        rc, out = run(["push", "origin", "main"])
        if rc != 0:
            return False, f"git push: {out}"

        return True, "Прошивка добавлена и отправлена в main"
    except Exception as e:
        return False, str(e)
