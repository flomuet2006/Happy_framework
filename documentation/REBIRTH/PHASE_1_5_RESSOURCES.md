# HAPPY REBIRTH — Phase 1.5 : gestionnaire central des ressources

## Livré

- Nouveau module `happy_ressources.py` : gestionnaire partagé des tâches du noyau.
- Pool de travailleurs borné (2 à 4 par défaut selon le nombre de cœurs) et file d'attente bornée (32 par défaut). Une saturation entraîne un refus immédiat explicite plutôt qu'une accumulation illimitée.
- Admission préventive lorsque CPU atteint 95 % ou RAM atteint 94 %, si `psutil` est disponible. En l'absence de `psutil`, la limitation de concurrence/file continue de fonctionner sans mesure système.
- Instantané des ressources : CPU, RAM, nombre de processus/threads, tâches actives/en attente, tâches longues et processus explicitement enregistrés.
- API d'enregistrement/retrait des PID pour permettre aux modules de déclarer les processus qu'ils gèrent.
- Le parallélisme des appels d'outils en lecture seule dans `happy.py` passe par ce gestionnaire, tout en conservant l'ordre des résultats et le contexte du tour.

## Limites et précautions

- Cette phase ne remplace pas encore tous les `threading.Thread`, `Popen` ou pools historiques du projet. Les intégrer tous d'un coup risquerait de changer les cycles de vie et le comportement de modules déjà fonctionnels.
- Les PID ne sont suivis que si un module les enregistre explicitement ; le gestionnaire ne tue jamais de processus de sa propre initiative.
- Les seuils sont des valeurs prudentes codées par défaut, pas encore des réglages dans l'interface.
- Le seuil CPU dépend de l'échantillonnage `psutil.cpu_percent(interval=None)` et reste une protection best-effort, pas un quota OS.
- Le gestionnaire ne peut pas interrompre de force une tâche Python déjà en cours. Les tâches longues sont signalées dans l'instantané.
- Tests exécutés sur l'environnement Linux disponible ; le comportement Windows natif reste à valider.

## Validation

Lancer : `PYTHONPATH=. python -m unittest tests.ressources.test_ressources_phase15 -v`
