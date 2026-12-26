Chaque début de mois, la même scène se répète dans beaucoup d'entreprises : on exporte les ventes, on copie les lignes dans un classeur, on refait les totaux, on corrige une formule cassée, puis on envoie le fichier. Ce travail suit des règles fixes. C'est exactement ce qu'un script Python fait bien.

Dans cet article, nous construisons un rapport mensuel complet : lecture d'un export CSV, calcul des totaux, fichier Excel mis en forme avec un graphique, puis contrôle du résultat. **Les données sont fictives**, vous pouvez donc copier le code et le lancer tel quel.

# Avant de coder : décrire le rapport

Un bon script commence par trois réponses écrites :

- **D'où viennent les données ?** Ici, un fichier `ventes.csv` exporté du logiciel de gestion.
- **Que doit contenir le rapport ?** Le chiffre d'affaires du mois par agence, et le détail des ventes.
- **Comment savoir qu'il est juste ?** Le total du rapport doit être égal au total du fichier source, sur le même mois.

La troisième question est souvent oubliée. Pourtant, c'est elle qui permet de faire confiance au fichier sans tout recompter à la main.

# Étape 1 : préparer l'environnement

Deux bibliothèques suffisent : pandas pour les calculs, openpyxl pour le fichier Excel. Elles s'installent avec `pip install pandas openpyxl`.

Créons d'abord un petit export d'exemple :

```python
import pandas as pd

pd.DataFrame({
    "date": ["2026-10-28", "2026-11-03", "2026-11-12",
             "2026-11-12", "2026-11-20", "2026-11-27"],
    "agence": ["Nord", "Nord", "Sud", "Nord", "Sud", "Est"],
    "produit": ["Clavier", "Clavier", "Écran", "Écran", "Souris", "Clavier"],
    "quantite": [10, 12, 4, 3, 20, 8],
    "prix_unitaire": [25, 25, 150, 150, 15, 25],
}).to_csv("ventes.csv", index=False)
```

La première ligne date d'octobre. Elle est là exprès : le rapport de novembre devra l'ignorer.

# Étape 2 : lire et calculer

```python
def charger_mois(fichier, mois):
    ventes = pd.read_csv(fichier, parse_dates=["date"])
    ventes["montant"] = ventes["quantite"] * ventes["prix_unitaire"]
    return ventes[ventes["date"].dt.to_period("M") == mois]

def resumer(ventes):
    return (
        ventes.groupby("agence", as_index=False)["montant"]
        .sum()
        .sort_values("montant", ascending=False)
    )

novembre = charger_mois("ventes.csv", "2026-11")
resume = resumer(novembre)
print(resume.to_string(index=False))
print("Total :", resume["montant"].sum())
```

Résultat :

```text
agence  montant
   Sud      900
  Nord      750
   Est      200
Total : 1850
```

Le mois est un paramètre, il n'est pas écrit en dur dans le calcul. Le même script servira donc en décembre, sans modification.

# Étape 3 : produire un fichier Excel lisible

Un tableau brut n'est pas un rapport. Quelques lignes suffisent pour ajouter des titres en gras, un format monétaire, des colonnes à la bonne largeur et un graphique.

```python
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font

def ecrire_rapport(resume, detail, sortie):
    with pd.ExcelWriter(sortie, engine="openpyxl") as classeur:
        resume.to_excel(classeur, sheet_name="Résumé", index=False)
        detail.to_excel(classeur, sheet_name="Détail", index=False)

        feuille = classeur.sheets["Résumé"]
        for cellule in feuille[1]:
            cellule.font = Font(bold=True)
        for (cellule,) in feuille.iter_rows(min_row=2, min_col=2, max_col=2):
            cellule.number_format = '#,##0 "€"'
        feuille.column_dimensions["A"].width = 18
        feuille.column_dimensions["B"].width = 14
        classeur.sheets["Détail"].column_dimensions["A"].width = 20

        fin = feuille.max_row
        graphique = BarChart()
        graphique.title = "Chiffre d'affaires par agence"
        graphique.legend = None
        graphique.add_data(
            Reference(feuille, min_col=2, min_row=1, max_row=fin),
            titles_from_data=True,
        )
        graphique.set_categories(
            Reference(feuille, min_col=1, min_row=2, max_row=fin)
        )
        feuille.add_chart(graphique, "D2")

ecrire_rapport(resume, novembre, "rapport_2026-11.xlsx")
```

Le classeur contient deux feuilles : un résumé pour décider, un détail pour vérifier. Le graphique est un vrai graphique Excel, que votre équipe peut encore modifier.

# Étape 4 : contrôler avant d'envoyer

Le script relit le fichier produit et compare les totaux. Si quelque chose ne colle pas, il s'arrête avec un message clair au lieu d'envoyer un mauvais chiffre.

```python
def controler(sortie, ventes):
    relu = pd.read_excel(sortie, sheet_name="Résumé")
    attendu = ventes["montant"].sum()
    obtenu = relu["montant"].sum()
    if ventes.empty:
        raise ValueError("Aucune vente sur ce mois : export incomplet ?")
    if attendu != obtenu:
        raise ValueError(f"Écart : {attendu} attendu, {obtenu} obtenu")
    print(f"Contrôle OK : {len(ventes)} ventes, {obtenu} €")

controler("rapport_2026-11.xlsx", novembre)
```

```text
Contrôle OK : 5 ventes, 1850 €
```

> Un rapport automatique sans contrôle va simplement plus vite vers l'erreur.

Avec des montants à virgule, comparez avec une petite tolérance, par exemple `abs(attendu - obtenu) < 0.01`. Les nombres décimaux ne sont pas toujours stockés exactement.

# Les erreurs les plus courantes

- **Écraser le fichier du mois précédent.** Mettez le mois dans le nom du fichier, comme ici.
- **Modifier l'export à la main avant de lancer le script.** Si une correction revient chaque mois, écrivez-la dans le code. L'article sur le [nettoyage de données avec pandas](/blog/nettoyer-donnees-pandas) montre comment faire.
- **Laisser des chemins propres à un seul ordinateur.** Regroupez-les au début du script.
- **Tout automatiser d'un coup.** Commencez par un seul rapport, comparez-le à la version manuelle pendant un ou deux mois, puis passez au suivant.

# Et ensuite ?

Une fois le script fiable, il reste à le lancer tout seul le premier de chaque mois. C'est le sujet de l'article [automatiser les tâches répétitives](/blog/automatiser-taches-repetitives-python).

Vous passez du temps chaque mois sur le même fichier Excel ? Regardez ce que je propose en [analyse de données](/services/data), ou [décrivez-moi votre rapport](/contact).
