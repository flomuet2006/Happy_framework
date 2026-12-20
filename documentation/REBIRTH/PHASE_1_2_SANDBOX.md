# HAPPY REBIRTH — Phase 1.2 : durcissement initial de la sandbox Python

Date : 16 décembre 2026

## Périmètre modifié

Fichier modifié : `happy_python_isole.py`.

La phase 1.2 est volontairement limitée à un premier durcissement compatible avec l'architecture existante. Aucun outil, format de mission ou point d'intégration agentique n'a été supprimé.

## Modifications

1. **Sortie bornée pendant l'écriture** : stdout/stderr utilisent maintenant un flux plafonné à `SORTIE_MAX` (20 000 caractères). Auparavant, le résultat final était tronqué après capture, mais le tampon intermédiaire pouvait croître sans limite.
2. **Échec fermé du Job Object Windows** : si la création du Job Object ou l'application de ses limites échoue, l'exécution est refusée. Le code utilisateur n'est plus lancé en mode dégradé sans ces limites noyau.
3. **Affectation obligatoire au Job Object** : sous Windows, le processus enfant est arrêté si son affectation au Job Object échoue. Les limites configurées comprennent une limite d'un processus actif, une limite mémoire de 1,5 Gio et l'arrêt des processus du Job à la fermeture du handle.
4. **Gestion d'erreurs plus sûre** : les erreurs de lancement sont transformées en résultat d'échec sans exposer de détails sensibles ; le processus enfant est arrêté en cas d'erreur.

## Tests effectués dans cet environnement Linux

- Compilation syntaxique de `happy_python_isole.py` : réussie.
- Test unitaire du flux de sortie borné : réussi.
- Suite existante `tests/suites/t_python_isole.py` : les cas fonctionnels ont été exécutés. Calcul, imports NumPy/Pandas, génération de graphique et lecture/écriture dans le dossier de travail ont fonctionné. Les cas de lecture/écriture hors dossier, réseau, subprocess, `os.system`, `ctypes`, boucle infinie, accès relatif hors dossier et introspection interdite ont été refusés ; le fichier témoin extérieur est resté présent.

## Limites importantes — ne pas présenter cette version comme une sandbox forte

- **Le Job Object Windows ne constitue pas à lui seul une isolation de système de fichiers ou de réseau.** Il limite certains aspects des processus et des ressources, mais les restrictions de fichiers/réseau reposent encore principalement sur les crochets d'audit Python et ne doivent pas être considérées comme une frontière de sécurité contre du code hostile.
- **La voie POSIX (Linux/macOS) n'a pas reçu de confinement noyau dans cette intervention.** Les crochets Python ne constituent pas une frontière de sécurité robuste contre du code hostile.
- Les tests Windows réels n'ont pas pu être exécutés ici. La création du Job Object, l'affectation effective, le comportement en environnement Windows imbriqué et les limites mémoire doivent être validés sur le poste cible.
- Aucun test d'intrusion ne peut démontrer l'absence de contournement. Une sandbox destinée à exécuter du code réellement hostile nécessite un confinement OS dédié (par exemple AppContainer/Restricted Token ou VM sous Windows, et namespaces/seccomp/bubblewrap ou conteneur correctement configuré sous Linux), avec politique réseau et système de fichiers appliquée par le noyau.

## Décision de sécurité

Cette livraison est un **durcissement intermédiaire**, pas une certification de sécurité. Ne pas utiliser cette sandbox pour exécuter du code non fiable ou hostile en production avant la mise en place et la validation d'un confinement OS complet. La prochaine sous-étape doit spécifier puis implémenter ce confinement par plateforme, avec tests Windows réels.
