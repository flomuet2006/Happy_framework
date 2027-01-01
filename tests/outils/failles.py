"""Met en clair le résultat de pip-audit (.github/workflows/failles.yml). N'écrit rien s'il n'y a aucune faille."""
import json
import sys


def rapport(chemin: str) -> str:
    try:
        with open(chemin, encoding="utf-8") as f:
            paquets = json.load(f)["dependencies"]
    except (OSError, ValueError, KeyError, TypeError):
        return "La recherche de failles n'a pas abouti : regarde le détail du dernier passage « Failles connues ».\n"
    lignes = []
    for p in paquets:
        for v in p.get("vulns") or []:
            corrige = ", ".join(v.get("fix_versions") or [])
            lignes.append(f"- **{p['name']} {p['version']}** : {v['id']}, " + (f"corrigée dans {corrige}" if corrige else "pas encore de version corrigée"))
    if not lignes:
        return ""
    return ("Failles connues dans les bibliothèques de HAPPY :\n\n" + "\n".join(dict.fromkeys(lignes))
            + "\n\nVérifie que la version corrigée est bien publiée sur PyPI avant de la demander dans `requirements`.\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(rapport(sys.argv[1]))
