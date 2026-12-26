"""Android admin edits of existing catalog entries. No access to personal files."""

import base64
import http.client
import json
from pathlib import Path
import re
import ssl
from urllib.parse import quote

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QProgressDialog, QMessageBox

FIELDS = {
    "name",
    "version",
    "author",
    "description",
    "form_factor",
    "chip",
    "flash_size",
    "psram",
    "status",
}


class SyncError(Exception):
    pass


def request(path, token, body=None):
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs():
        for directory in (
            "/apex/com.android.conscrypt/cacerts",
            "/system/etc/security/cacerts",
        ):
            if Path(directory).is_dir():
                ctx.load_verify_locations(capath=directory)
                # Android uses the old subject hash, unlike OpenSSL 3.
                for root in Path(directory).glob("*.[0-9]"):
                    try:
                        ctx.load_verify_locations(cafile=str(root))
                    except OSError:
                        continue
                break
    conn = http.client.HTTPSConnection("api.github.com", context=ctx, timeout=15)
    try:
        conn.request(
            "GET" if body is None else "PUT",
            path,
            None if body is None else json.dumps(body).encode(),
            {
                "Authorization": "Bearer " + token,
                "User-Agent": "Wynonaha-Android",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github+json",
            },
        )
        response = conn.getresponse()
        if response.status not in (200, 201):
            reason = {
                401: "Проверьте токен.",
                403: "Проверьте право Contents: Read and write и защиту ветки.",
                404: "Проверьте репозиторий, ветку, firmware/catalog.json и доступ.",
                409: "Каталог изменился. Проверьте конфликты.",
                422: "GitHub отклонил изменение. Проверьте правила ветки.",
            }
            raise SyncError(
                f"GitHub HTTP {response.status}. "
                + reason.get(response.status, "Повторите позже.")
            )
        return json.loads(response.read(2_000_000))
    finally:
        conn.close()


def sync(repo, branch, token, changes):
    if (
        not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-][a-zA-Z0-9._-]*", repo)
        or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./-]*", branch)
        or ".." in branch
    ):
        raise SyncError("Укажите репозиторий вида owner/repo и ветку в настройках.")
    if not token:
        raise SyncError("Введите токен каталога в настройках администратора.")
    path = f"/repos/{repo}/contents/firmware/catalog.json"
    remote = request(path + "?ref=" + quote(branch, safe=""), token)
    catalog = json.loads(base64.b64decode(remote["content"]))
    cards = catalog["firmwares"]
    dirty = False
    for key, (old, new) in changes.items():
        if (
            key.startswith("personal-")
            or old.get("id") != key
            or (new and new.get("id") != key)
        ):
            raise SyncError("Некорректный идентификатор карточки.")
        matches = [item for item in cards if item.get("id") == key]
        if len(matches) != 1:
            if not matches and new is None:
                continue
            raise SyncError("На GitHub не найдена однозначная карточка: " + key)
        card = matches[0]
        if new is None:
            if card != old:
                raise SyncError(
                    "Карточка на GitHub изменилась. Удаление отменено: " + key
                )
            cards.remove(card)
            dirty = True
            continue
        if old.get("bin", "") != new.get("bin", "") or old.get(
            "wiring_images", []
        ) != new.get("wiring_images", []):
            raise SyncError(
                "Замена файлов доступна только локально. Отправляются только поля карточек."
            )
        for k in FIELDS:
            if old.get(k) == new.get(k) or new.get(k) == card.get(k):
                continue
            if old.get(k) != card.get(k):
                raise SyncError(
                    f"Конфликт GitHub: {key} / {k}. Удалённая версия сохранена."
                )
            card[k] = new[k]
            dirty = True
    if dirty:
        text = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
        result = request(
            path,
            token,
            {
                "branch": branch,
                "message": "Update catalog metadata from Android",
                "sha": remote["sha"],
                "content": base64.b64encode(text.encode()).decode(),
            },
        )

        # Verify the exact commit, even if another editor advances the branch.
        commit = (result.get("commit") or {}).get("sha", "")
        if not re.fullmatch("[0-9a-f]{40,64}", commit):
            raise SyncError("GitHub не вернул номер коммита. Повторите проверку.")
        saved = request(path + "?ref=" + commit, token)
        if base64.b64decode(saved.get("content", "")) != text.encode():
            raise SyncError(
                "GitHub вернул другую версию каталога. Изменения остались в очереди."
            )
        return commit
    return None


class Upload(QThread):
    def __init__(self, args):
        super().__init__()
        self.args = args
        self.result = (False, "Проверьте сеть и формат каталога.")

    def run(self):
        try:
            commit = sync(*self.args)
            self.result = (
                True,
                (
                    f"GitHub · запись проверена · {commit[:8]}"
                    if commit
                    else "GitHub уже содержит эти изменения."
                ),
            )
        except SyncError as e:
            self.result = (False, str(e))
        except ssl.SSLError:
            self.result = (
                False,
                "Не удалось проверить защищённое соединение с GitHub.",
            )
        except (OSError, http.client.HTTPException):
            self.result = (
                False,
                "Нет ответа GitHub. Проверьте сеть и повторите отправку.",
            )
        except (ValueError, TypeError, KeyError, AttributeError):
            self.result = (
                False,
                "Не удалось проверить ответ GitHub или формат firmware/catalog.json.",
            )
        finally:
            self.args = None


def send(window):
    if not window.is_dev:
        return False, "Требуется режим администратора."
    if not window.pending_cards:
        return True, "Изменений нет."
    repo = window.inp_cards.text().strip()
    branch = window.inp_branch.text().strip()
    token = window.inp_cards_token.text().strip()
    if not repo or not token:
        return (
            False,
            "Укажите репозиторий, ветку и токен каталога в настройках. Затем нажмите «Повторить отправку».",
        )
    names = "\n".join(
        ("Удалить " if new is None else "Изменить ") + old["name"]
        for old, new in window.pending_cards.values()
    )
    if (
        QMessageBox.question(
            window,
            "GitHub",
            f"Отправить в {repo} / {branch}?\n{names}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        != QMessageBox.Yes
    ):
        return False, "Отправка отменена."
    job = Upload((repo, branch, token, window.pending_cards))
    dialog = QProgressDialog("GitHub · " + repo + " / " + branch, "", 0, 0, window)
    dialog.setCancelButton(None)
    dialog.setMinimumDuration(0)
    job.finished.connect(dialog.accept)
    job.start()
    dialog.exec()
    job.wait()
    dialog.deleteLater()
    if job.result[0]:
        window.pending_cards.clear()
    return job.result
