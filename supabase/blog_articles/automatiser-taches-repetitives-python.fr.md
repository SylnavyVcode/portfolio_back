Renommer des fichiers, ranger un dossier, copier des chiffres d'un outil à l'autre : ces gestes prennent quelques minutes, plusieurs fois par semaine. Python peut s'en charger. Encore faut-il choisir les bonnes tâches, et construire un script qui prévient quand il échoue.

Cet article suit un exemple complet : ranger automatiquement un dossier de documents, garder une trace, puis programmer l'exécution. Les fichiers utilisés sont fictifs.

# D'abord, la tâche mérite-t-elle un script ?

Une estimation simple suffit : le temps gagné par an, comparé au temps de création et d'entretien.

```python
def bilan_heures(minutes, fois_par_an, creation_h, entretien_h_par_an):
    gagnees = minutes * fois_par_an / 60
    return round(gagnees - creation_h - entretien_h_par_an, 1)

print("Rangement quotidien :", bilan_heures(10, 220, 6, 4), "h")
print("Rapport annuel :", bilan_heures(60, 1, 8, 2), "h")
```

```text
Rangement quotidien : 26.7 h
Rapport annuel : -9.0 h
```

Dix minutes par jour ouvré représentent plus de 36 heures par an. Le premier script est rentable dès la première année. Le second coûte plus qu'il ne rapporte.

N'automatisez pas, ou pas encore, quand :

- **la règle change à chaque fois** ou dépend d'un jugement humain ;
- **le processus est mal défini** : un script accélère aussi le désordre ;
- **une erreur coûte cher et ne se rattrape pas**, comme un paiement ou une suppression, sauf si une personne valide avant ;
- **l'outil sait déjà le faire** : une règle de messagerie ou une option du logiciel vaut mieux qu'un script à entretenir.

# Écrire un script prudent

Le script classe les fichiers par type. Il commence toujours par une simulation, et ne remplace jamais un fichier existant.

```python
from pathlib import Path

DOSSIERS = {
    ".pdf": "Documents",
    ".xlsx": "Tableaux",
    ".csv": "Tableaux",
    ".jpg": "Images",
    ".png": "Images",
}

def ranger(dossier, simulation=True):
    actions = []
    for fichier in sorted(Path(dossier).iterdir()):
        cible = DOSSIERS.get(fichier.suffix.lower())
        if not fichier.is_file() or cible is None:
            continue
        destination = fichier.parent / cible / fichier.name
        if destination.exists():
            actions.append(f"IGNORÉ {fichier.name} : existe déjà")
            continue
        if not simulation:
            destination.parent.mkdir(exist_ok=True)
            fichier.rename(destination)
        actions.append(f"{fichier.name} -> {cible}/")
    return actions
```

Essayons-le sur un dossier de test :

```python
depot = Path("depot")
depot.mkdir()
for nom in ["facture.pdf", "ventes.XLSX", "photo.jpg", "notes.txt"]:
    (depot / nom).touch()

for action in ranger(depot):
    print("[simulation]", action)
```

```text
[simulation] facture.pdf -> Documents/
[simulation] photo.jpg -> Images/
[simulation] ventes.XLSX -> Tableaux/
```

`notes.txt` n'apparaît pas : son type n'est pas prévu, donc le script n'y touche pas. Dans le doute, ne rien faire est le bon réglage par défaut.

Le résultat convient ? On lance pour de vrai :

```python
ranger(depot, simulation=False)
print(sorted(str(f.relative_to(depot).as_posix()) for f in depot.rglob("*") if f.is_file()))
```

```text
['Documents/facture.pdf', 'Images/photo.jpg', 'Tableaux/ventes.XLSX', 'notes.txt']
```

# Garder une trace

Un script programmé tourne sans témoin. Sans journal, une panne peut passer inaperçue pendant des semaines.

```python
import logging
from logging.handlers import RotatingFileHandler

journal = logging.getLogger("rangement")
journal.setLevel(logging.INFO)
sortie = RotatingFileHandler(
    "rangement.log", maxBytes=500_000, backupCount=3, encoding="utf-8"
)
sortie.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
journal.addHandler(sortie)

def principal(dossier):
    try:
        actions = ranger(dossier, simulation=False)
        journal.info("%s fichier(s) traité(s)", len(actions))
        return 0
    except Exception:
        journal.exception("échec du rangement")
        return 1

print("Code de sortie :", principal("depot"))
print("Code de sortie :", principal("dossier_absent"))
```

```text
Code de sortie : 0
Code de sortie : 1
```

Trois détails font la différence :

- le journal tourne : au plus quatre fichiers de 500 Ko, le disque ne se remplit pas ;
- `journal.exception` enregistre l'erreur complète, avec la ligne en cause ;
- le code de sortie vaut 0 en cas de succès et 1 en cas d'échec. Le planificateur peut ainsi repérer une panne.

Dans votre fichier `ranger.py`, terminez par `raise SystemExit(principal("/chemin/du/dossier"))` pour transmettre ce code.

# Programmer l'exécution

Sous Linux ou macOS, `cron` lance une commande à heure fixe. Ouvrez la liste des tâches avec `crontab -e`, puis ajoutez une ligne. Celle-ci s'exécute du lundi au vendredi à 7 h 30 :

```text
30 7 * * 1-5 /usr/bin/python3 /home/moi/scripts/ranger.py
```

Sous Windows, le Planificateur de tâches fait le même travail, par son interface ou en ligne de commande :

```text
schtasks /Create /TN "Rangement" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 07:30 /TR "C:\Python\python.exe C:\scripts\ranger.py"
```

Adaptez les chemins à votre machine. Trois causes expliquent la plupart des tâches qui marchent à la main, mais pas une fois programmées :

1. **Des chemins relatifs.** Le planificateur ne démarre pas dans votre dossier. Écrivez des chemins complets.
2. **Le mauvais Python.** Indiquez l'exécutable exact, celui où vos bibliothèques sont installées.
3. **Un ordinateur éteint.** Avec `cron`, une exécution manquée n'est pas rattrapée. Pour une tâche importante, préférez un serveur.

# Prévoir la vie du script

Une automatisation reste un petit logiciel. Notez en quelques lignes ce qu'elle fait, où elle tourne et qui la surveille. Consultez le journal après une semaine, puis une fois par mois. Et gardez la procédure manuelle quelque part : elle servira le jour où l'outil source changera.

Le bon premier projet est petit, fréquent et sans risque. Ensuite, vous pourrez passer à un [rapport Excel mensuel](/blog/automatiser-rapport-excel-python) ou à un [pipeline de données](/blog/pipeline-etl-python-sql).

Vous hésitez sur la tâche à automatiser en premier ? [Parlons-en](/contact). Vous préférez apprendre à le faire ? Les [formations](/courses) partent de cas concrets.
