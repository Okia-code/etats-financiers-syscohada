# États Financiers SYSCOHADA — application desktop

Application de bureau (Windows, macOS, Linux) pour **éditer les états financiers annuels
SYSCOHADA révisé – Système Normal** à partir des balances N et N-1 :

| Module | Contenu |
|---|---|
| Tableau de bord | Chiffres clés N / N-1, indicateurs de gestion (marge, EBE, FR, BFR, trésorerie, ratios), synthèse des contrôles |
| Identification | Dénomination, sigle, NCC, NTD, RCCM, CNPS, adresse, exercice, durée, signataire |
| Balance N / N-1 | Import Excel/CSV, saisie et correction, recherche, ajout/suppression de comptes, recalcul SF = SI + mouvements, totaux et équilibre en direct |
| Bilan Actif | Brut, amortissements/dépréciations, net N, net N-1 (postes AD à BZ) |
| Bilan Passif | Net N, net N-1 (postes CA à DZ), résultat repris du compte de résultat |
| Compte de résultat | Postes TA à XI et soldes intermédiaires (XA à XI) |
| TFT | Méthode indirecte (CAFG → ZH), écart de contrôle avec la trésorerie du bilan |
| Contrôles | Équilibre des balances, cohérence SI+mouvements=SF, continuité N-1→N, Actif=Passif, compte 13, trésorerie TFT, comptes non affectés |
| Éditions | Export **Excel** mis en forme, export **PDF** (un état par page A4), aperçu et impression |

Fonctions utiles au réviseur :
* **Double-clic sur un montant** → détail des comptes de la balance qui le composent.
* **Clic droit → saisie manuelle** d'un montant (retraitement, flux du TFT à justifier…) ;
  les montants saisis apparaissent en orange italique et sont enregistrés dans le dossier.
* Dossier de travail enregistré au format `.efs` (JSON lisible).

## Démarrage rapide

### Windows (sans compilation)
1. Installer Python 3.10 ou plus récent depuis python.org (cocher « Add Python to PATH »).
2. Double-cliquer sur `lancer_windows.bat` (installe les dépendances au premier lancement).

### Créer un exécutable Windows (.exe)
Double-cliquer sur `build_windows.bat` → `dist\EtatsFinanciersSYSCOHADA\EtatsFinanciersSYSCOHADA.exe`
(dossier autonome à copier sur n'importe quel poste, sans Python).

### macOS / Linux
```bash
pip install -r requirements.txt
python3 main.py
```
ou `./build_unix.sh` pour produire un exécutable.

## Utilisation
1. **Données → Importer une liasse Excel** : lit les feuilles `ENTITE`, `BALANCE N` et `BALANCE N-1`
   (format du classeur fourni). Pour une balance issue d'un logiciel comptable, utiliser
   **Importer la balance N / N-1** : les colonnes sont reconnues par leur intitulé
   (Compte, Intitulé, SI Débit/Crédit, Mouvements Débit/Crédit, SF Débit/Crédit ou Solde débiteur/créditeur).
2. Vérifier la page **Contrôles** et corriger la balance si nécessaire (les états se recalculent instantanément).
3. Compléter l'**Identification**.
4. **Exporter en PDF / Excel** ou **Imprimer**.
5. **Enregistrer** le dossier (`.efs`) pour le reprendre plus tard.

Sans balance N-1, la colonne N-1 du bilan est reconstituée à partir des soldes initiaux de la balance N.

## Règles d'affectation
Toutes les correspondances comptes → postes sont centralisées dans `efs/rules.py`
(syntaxe `"+211D+2181D-2391D"` : signe, racine de compte, D = solde débiteur / C = solde créditeur).
Elles reprennent les formules de la liasse Excel d'origine, avec les corrections suivantes :
* les colonnes **N-1** sont réellement calculées (dans le classeur, les plages nommées `_cum21`, `_cum31`…
  sont absentes : toutes les colonnes N-1 valaient 0, ce qui faussait aussi le TFT) ;
* le total Passif **DZ** inclut l'écart de conversion-Passif (DV) ;
* la production stockée **TE** est prise avec le bon signe (73 créditeur = stockage) ;
* les comptes 2919 et 2939 ne sont plus comptés plusieurs fois ;
* les produits et charges sont pris en solde net (crédit − débit) ;
* le TFT calcule les variations à partir des bilans N et N-1 et isole les dettes/créances
  sur immobilisations (404, 481, 482, 485).

## Structure
```
main.py                 point d'entrée
efs/model.py            entité, balance, dossier (.efs)
efs/rules.py            définition des états SYSCOHADA (postes, règles, totaux)
efs/engine.py           moteur de calcul, TFT, contrôles, indicateurs, détail des comptes
efs/importer.py         import Excel / CSV
efs/exporter.py         export Excel et HTML
efs/ui/                 interface Qt (PySide6)
tests/                  tests automatiques (python -m pytest tests)
```
