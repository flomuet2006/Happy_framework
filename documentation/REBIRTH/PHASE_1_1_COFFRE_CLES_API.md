# Happy REBIRTH — Phase 1.1 : coffre de clés API

## Portée

Cette intervention modifie uniquement le stockage des clés de fournisseurs IA dans
`happy_passerelle.py` et ajoute des tests ciblés dans
`tests/security/test_passerelle_coffre_securise.py`.

## Changements

- Suppression du repli vers une entrée `clair` contenant du Base64 réversible.
- Sous Windows, les clés sont chiffrées avec DPAPI. Une erreur DPAPI interrompt
  l'enregistrement ; aucun repli non chiffré n'est effectué.
- Sur les systèmes non Windows, le stockage exige un backend `keyring` actif et
  non identifié comme backend de secours/fichier (`keyrings.alt` ou backend fail).
- L'écriture via `keyring` est relue pour vérifier que le coffre a bien enregistré
  la clé.
- Si aucun coffre fiable n'est disponible, la connexion du fournisseur est refusée.
- Les anciennes entrées `clair` du fichier `coffre.dat` sont migrées au démarrage
  lorsque le coffre sécurisé est disponible. Si la migration échoue, l'entrée
  d'origine est conservée et n'est pas utilisée automatiquement.
- La migration de l'ancien champ de configuration `secours_cle` n'efface pas
  l'ancien réglage tant que le stockage sécurisé a échoué.

## Compatibilité et conséquences

- Les clés déjà stockées avec DPAPI ou `keyring` restent prises en charge.
- Les anciennes clés Base64 ne sont plus lues directement. Elles sont migrées
  automatiquement lors de l'initialisation si un coffre sécurisé est disponible.
- Si aucun coffre sécurisé n'est installé/configuré, les anciennes clés restent
  conservées pour éviter une perte, mais les fournisseurs correspondants peuvent
  apparaître comme non connectés jusqu'à ce que le coffre soit disponible ou que
  la clé soit saisie à nouveau.
- Aucun secret réel de l'utilisateur n'a été lu, copié ou inclus dans cette
  livraison.

## Tests exécutés

Commande : `python -m unittest discover -s tests/security -v`

Résultat : **5 tests réussis**.

Couverture :
1. Refus du stockage sans coffre sécurisé.
2. Non-lecture des anciennes entrées Base64.
3. Écriture et lecture via un faux trousseau système.
4. Migration d'une ancienne entrée Base64 vers le trousseau.
5. Absence de repli lorsque DPAPI échoue.

La compilation syntaxique de `happy_passerelle.py` et du nouveau test a également
réussi.

## Limites restantes

- Les tests DPAPI sont simulés : ils ne remplacent pas un test sur Windows réel.
- Le comportement du trousseau doit être validé sur les systèmes cibles (par
  exemple Secret Service sous Linux et Keychain sous macOS).
- La détection du backend `keyring` est une mesure de prudence, pas une preuve
  formelle de sécurité du backend. Le déploiement doit documenter le backend
  effectivement sélectionné.
- Cette étape ne traite pas les autres emplacements historiques potentiels de
  secrets dans les fichiers de configuration ou journaux ; ils feront l'objet
  d'un audit distinct avant la suite de la phase 1.
