ETL signifie *extract, transform, load* : extraire des données, les transformer, puis les charger dans une base. C'est le trajet que suit un export CSV avant de devenir un tableau de bord fiable.

Un ETL utile n'a pas besoin d'une grosse plateforme. Nous allons en écrire un avec la bibliothèque standard de Python et SQLite, une base qui tient dans un seul fichier. **Rien à installer, données fictives**, et tout se lance sur un ordinateur ordinaire.

# Ce qu'on attend d'un bon pipeline

- **Relançable** : deux exécutions de suite donnent le même résultat qu'une seule.
- **Tout ou rien** : une panne au milieu ne laisse pas une base à moitié remplie.
- **Bavard** : on sait combien de lignes sont entrées, chargées et rejetées.

La première qualité s'appelle l'idempotence. C'est elle qui évite les ventes comptées deux fois parce que quelqu'un a relancé le script « pour être sûr ».

# Les données de départ

```python
from pathlib import Path

Path("commandes.csv").write_text(
    "numero,date,client,montant\n"
    "C001,2026-11-03,Alpha,1200.50\n"
    "C002,2026-11-05,Beta,300\n"
    "C003,2026-11-09,Alpha,abc\n"
    "C004,2026-11-12,,450\n",
    encoding="utf-8",
)
```

Deux lignes posent problème : un montant qui n'est pas un nombre, et un client absent. Un pipeline réel rencontre ce genre de cas toutes les semaines.

# Extraire

```python
import csv

def extraire(chemin):
    with open(chemin, newline="", encoding="utf-8") as fichier:
        yield from csv.DictReader(fichier)
```

La fonction lit le fichier ligne par ligne. Même un gros export ne remplit pas la mémoire.

# Transformer

```python
from datetime import date

def transformer(ligne):
    client = ligne["client"].strip()
    if not client:
        raise ValueError("client manquant")
    return {
        "numero": ligne["numero"].strip(),
        "date": date.fromisoformat(ligne["date"]).isoformat(),
        "client": client,
        "centimes": round(float(ligne["montant"]) * 100),
    }
```

Deux choix méritent une explication. Une ligne invalide provoque une erreur, elle n'est pas corrigée en silence. Et les montants sont stockés en centimes, sous forme d'entiers, pour éviter les petites erreurs d'arrondi des nombres décimaux.

# Charger sans créer de doublons

```python
import sqlite3

CREATION = """
CREATE TABLE IF NOT EXISTS commandes (
    numero   TEXT PRIMARY KEY,
    date     TEXT NOT NULL,
    client   TEXT NOT NULL,
    centimes INTEGER NOT NULL
)
"""

CHARGEMENT = """
INSERT INTO commandes (numero, date, client, centimes)
VALUES (:numero, :date, :client, :centimes)
ON CONFLICT (numero) DO UPDATE SET
    date = excluded.date,
    client = excluded.client,
    centimes = excluded.centimes
"""

def charger(connexion, lignes):
    with connexion:
        connexion.execute(CREATION)
        connexion.executemany(CHARGEMENT, lignes)
```

Tout repose sur la clé primaire `numero`. Si la commande est nouvelle, elle est ajoutée. Si elle existe déjà, elle est mise à jour. PostgreSQL accepte la même syntaxe `ON CONFLICT`.

Le bloc `with connexion` ouvre une transaction : elle est validée si tout se passe bien, annulée en cas d'erreur.

# Assembler, avec un journal

```python
import logging

logging.basicConfig(
    filename="etl.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)

def lancer(source, base):
    valides, rejets = [], 0
    for numero_ligne, ligne in enumerate(extraire(source), start=2):
        try:
            valides.append(transformer(ligne))
        except ValueError as erreur:
            rejets += 1
            logging.warning("ligne %s rejetée : %s", numero_ligne, erreur)

    connexion = sqlite3.connect(base)
    try:
        charger(connexion, valides)
        total = connexion.execute("SELECT COUNT(*) FROM commandes").fetchone()[0]
    finally:
        connexion.close()

    bilan = f"{len(valides)} chargées, {rejets} rejetées, {total} en base"
    logging.info(bilan)
    return bilan

print(lancer("commandes.csv", "ventes.db"))
print(lancer("commandes.csv", "ventes.db"))
```

```text
2 chargées, 2 rejetées, 2 en base
2 chargées, 2 rejetées, 2 en base
```

Le script a tourné deux fois et la base contient toujours deux commandes. Le journal, lui, garde la trace des rejets :

```python
for ligne in Path("etl.log").read_text(encoding="utf-8").splitlines()[:3]:
    print(ligne.split(" ", 2)[2])
```

```text
WARNING ligne 4 rejetée : could not convert string to float: 'abc'
WARNING ligne 5 rejetée : client manquant
INFO 2 chargées, 2 rejetées, 2 en base
```

Le numéro indiqué est celui de la ligne dans le fichier CSV, en-tête compris. La personne qui corrige la source la trouve tout de suite.

# Tester la correction d'une commande

Supposons que la commande C002 passe de 300 à 320 euros dans l'export suivant :

```python
texte = Path("commandes.csv").read_text(encoding="utf-8")
Path("commandes.csv").write_text(texte.replace("Beta,300", "Beta,320"), encoding="utf-8")
print(lancer("commandes.csv", "ventes.db"))

connexion = sqlite3.connect("ventes.db")
for ligne in connexion.execute("SELECT numero, centimes / 100.0 FROM commandes"):
    print(ligne)
connexion.close()
```

```text
2 chargées, 2 rejetées, 2 en base
('C001', 1200.5)
('C002', 320.0)
```

La valeur est mise à jour, sans ligne supplémentaire.

# Avant la mise en production

- **Fixez un seuil d'alerte.** Si plus de 5 % des lignes sont rejetées, arrêtez le chargement : le format de l'export a sans doute changé.
- **Archivez les fichiers sources** avec leur date, pour pouvoir rejouer un mois entier.
- **Sauvegardez la base** avant toute modification de structure.
- **Gardez les mots de passe hors du code**, dans des variables d'environnement.
- **Pensez aux suppressions.** Ce pipeline ajoute et met à jour. Une commande retirée de l'export reste en base.

Passez à un outil plus lourd quand le besoin est là : beaucoup de sources, des dépendances entre traitements, plusieurs personnes à coordonner. Avant cela, un script clair et testé est plus facile à maintenir.

L'étape suivante consiste à le [programmer pour qu'il tourne seul](/blog/automatiser-taches-repetitives-python), puis à en tirer des [indicateurs utiles](/blog/tableau-de-bord-kpi-utiles). Pour relier vos propres outils, voyez [mes services data](/services/data).
