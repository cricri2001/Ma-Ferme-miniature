"""Mise à jour de la version source depuis le dépôt GitHub officiel."""
import subprocess
from pathlib import Path

from PySide6.QtWidgets import QMessageBox

REPOSITORY_URL = "https://github.com/cricri2001/Ma-Ferme-miniature.git"


def _git(project_dir, *args):
    return subprocess.run(
        ["git", *args],
        cwd=project_dir,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )


def check_for_updates(parent=None):
    """Vérifie origin et propose un git pull en conservant la base SQLite."""
    project_dir = Path(__file__).resolve().parent

    if not (project_dir / ".git").exists():
        QMessageBox.information(
            parent,
            "Mises à jour",
            "Cette installation ne contient pas le dossier Git. "
            "La mise à jour automatique est disponible pour la version installée "
            "depuis les sources. La mise à jour des versions compilées sera ajoutée "
            "avec un système de publications (Releases).",
        )
        return

    status = _git(project_dir, "status", "--porcelain")
    if status.returncode != 0:
        QMessageBox.warning(parent, "Mises à jour", status.stderr.strip() or "Impossible de lire l'état Git.")
        return
    if status.stdout.strip():
        QMessageBox.warning(
            parent,
            "Mise à jour reportée",
            "Des fichiers locaux ont été modifiés. Pour éviter d'écraser ton travail, "
            "enregistre ou sauvegarde ces modifications avant de recommencer.",
        )
        return

    branch = _git(project_dir, "branch", "--show-current")
    if branch.returncode != 0 or not branch.stdout.strip():
        QMessageBox.warning(parent, "Mises à jour", "Impossible de déterminer la branche Git actuelle.")
        return
    branch_name = branch.stdout.strip()

    fetch = _git(project_dir, "fetch", "origin")
    if fetch.returncode != 0:
        QMessageBox.warning(
            parent,
            "Vérification impossible",
            "Impossible de contacter GitHub. Vérifie ta connexion Internet et réessaie.\n\n"
            + (fetch.stderr.strip() or fetch.stdout.strip()),
        )
        return

    comparison = _git(
        project_dir, "rev-list", "--left-right", "--count",
        f"HEAD...origin/{branch_name}"
    )
    if comparison.returncode != 0:
        QMessageBox.warning(parent, "Mises à jour", "La branche distante est introuvable.")
        return

    try:
        ahead, behind = [int(value) for value in comparison.stdout.split()]
    except (ValueError, TypeError):
        QMessageBox.warning(parent, "Mises à jour", "La réponse de Git est invalide.")
        return

    if behind == 0 and ahead == 0:
        QMessageBox.information(parent, "MiniFarm Manager", "Tu utilises déjà la dernière version disponible.")
        return
    if ahead:
        QMessageBox.warning(
            parent,
            "Mise à jour non appliquée",
            "Ta copie contient des commits locaux qui ne sont pas sur GitHub. "
            "La mise à jour automatique est interrompue pour éviter tout conflit.",
        )
        return

    answer = QMessageBox.question(
        parent,
        "Mise à jour disponible",
        f"{behind} nouvelle(s) mise(s) à jour disponible(s).\n"
        "Veux-tu les télécharger maintenant ? Ta base de données minifarm.db ne sera pas supprimée.",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.Yes,
    )
    if answer != QMessageBox.Yes:
        return

    pull = _git(project_dir, "pull", "--ff-only", "origin", branch_name)
    if pull.returncode != 0:
        QMessageBox.warning(
            parent,
            "Échec de la mise à jour",
            "Git n'a pas pu appliquer la mise à jour. Aucun écrasement forcé n'a été effectué.\n\n"
            + (pull.stderr.strip() or pull.stdout.strip()),
        )
        return

    QMessageBox.information(
        parent,
        "Mise à jour terminée",
        "MiniFarm Manager a été mis à jour. Ferme puis relance le logiciel "
        "pour utiliser la nouvelle version.\n\n" + pull.stdout.strip(),
    )
