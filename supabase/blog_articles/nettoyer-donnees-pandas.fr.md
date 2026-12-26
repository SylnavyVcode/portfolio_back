Un fichier réel est rarement propre. Des espaces invisibles, des dates écrites de trois façons, un client saisi deux fois, un montant enregistré comme du texte : chaque défaut est petit, mais tous faussent les totaux.

Voici une méthode en six étapes avec pandas. Elle suit une règle simple : **on ne corrige rien sans mesurer l'effet de la correction**. Les données sont fictives et le code peut être lancé tel quel.

# Le fichier de départ

```python
import pandas as pd

brut = pd.DataFrame({
    "commande": ["C001", "C002", "C002", "C003", "C004", "C005", "C006"],
    "client": [" Alpha SARL", "beta", "beta", "ALPHA SARL", "Gamma ", "Beta", None],
    "date": ["03/11/2026", "05/11/2026", "05/11/2026", "2026-11-09",
             "12/11/2026", "31/11/2026", "18/11/2026"],
    "montant": ["1 200,50", "300", "300", "450,00", "n/a", "80", "95,5"],
})
print(brut.to_string(index=False))
```

```text
commande      client       date  montant
    C001  Alpha SARL 03/11/2026 1 200,50
    C002        beta 05/11/2026      300
    C002        beta 05/11/2026      300
    C003  ALPHA SARL 2026-11-09   450,00
    C004      Gamma  12/11/2026      n/a
    C005        Beta 31/11/2026       80
    C006        None 18/11/2026     95,5
```

Sept lignes, et déjà cinq problèmes : une commande en double, des noms écrits différemment, deux formats de date, des montants en texte et un 31 novembre qui n'existe pas.

# Étape 1 : garder l'original intact

On travaille toujours sur une copie. Le fichier brut reste la référence en cas de doute, et il permet de rejouer tout le nettoyage.

```python
propre = brut.copy()
print(propre.dtypes.to_string())
print(propre.isna().sum().to_string())
```

```text
commande    object
client      object
date        object
montant     object
commande    0
client      1
date        0
montant     0
```

Le type `object` indique du texte. Tant que `montant` est du texte, aucune somme n'est possible. Notez aussi que pandas ne compte ici qu'une valeur manquante : le « n/a » est vu comme un texte. En lisant un fichier, `read_csv` reconnaît certains codes de ce genre, mais pas « à voir », « inconnu » ou un simple tiret.

# Étape 2 : harmoniser les textes

```python
propre["client"] = (
    propre["client"].str.strip().str.replace(r"\s+", " ", regex=True).str.upper()
)
print(propre["client"].value_counts(dropna=False).to_string())
```

```text
client
BETA          3
ALPHA SARL    2
GAMMA         1
None          1
```

« Alpha SARL » et « ALPHA SARL » forment maintenant un seul client. Pour des fautes de frappe plus complexes, utilisez une petite table de correspondance relue par quelqu'un qui connaît les clients. Un rapprochement automatique peut fusionner deux entreprises différentes.

# Étape 3 : convertir les montants

```python
texte = (
    propre["montant"]
    .str.replace(r"\s", "", regex=True)
    .str.replace(",", ".", regex=False)
)
propre["montant"] = pd.to_numeric(texte, errors="coerce")

illisibles = brut.loc[propre["montant"].isna(), ["commande", "montant"]]
print(illisibles.to_string(index=False))
```

```text
commande montant
    C004     n/a
```

L'option `errors="coerce"` remplace ce qui n'est pas convertible par une valeur manquante. Elle est pratique, mais silencieuse. C'est pourquoi on affiche aussitôt les lignes concernées.

# Étape 4 : convertir les dates

Le piège classique est le 05/11 : 5 novembre ou 11 mai ? Ne laissez pas l'outil deviner. Donnez chaque format attendu.

```python
francais = pd.to_datetime(propre["date"], format="%d/%m/%Y", errors="coerce")
iso = pd.to_datetime(propre["date"], format="%Y-%m-%d", errors="coerce")
propre["date"] = francais.fillna(iso)

invalides = brut.loc[propre["date"].isna(), ["commande", "date"]]
print(invalides.to_string(index=False))
```

```text
commande       date
    C005 31/11/2026
```

Le 31 novembre est détecté. On ne le remplace pas par le 30 : on le signale à la personne qui peut vérifier la commande.

# Étape 5 : supprimer les vrais doublons

```python
doublons = propre.duplicated(subset="commande", keep=False)
print(propre[doublons].to_string(index=False))

propre = propre.drop_duplicates()
assert propre["commande"].is_unique, "Même commande, contenus différents"
print(len(brut), "lignes ->", len(propre), "lignes")
```

```text
commande client       date  montant
    C002   BETA 2026-11-05    300.0
    C002   BETA 2026-11-05    300.0
7 lignes -> 6 lignes
```

`drop_duplicates()` ne retire que les lignes strictement identiques. Si deux lignes portent le même numéro avec des montants différents, l'`assert` arrête le script. Ce n'est plus un doublon, c'est une question à poser.

# Étape 6 : séparer le bon du douteux

Supprimer les lignes incomplètes donne un tableau propre, et un total faux. Mieux vaut deux tableaux :

```python
incomplet = propre[["client", "date", "montant"]].isna().any(axis=1)
valides = propre[~incomplet]
a_verifier = propre[incomplet]

assert len(valides) + len(a_verifier) == len(propre)
assert (valides["montant"] > 0).all()

print("Valides :", len(valides), "| Total :", valides["montant"].sum())
print("À vérifier :", ", ".join(a_verifier["commande"]))
```

```text
Valides : 3 | Total : 1950.5
À vérifier : C004, C005, C006
```

Le total est accompagné de ce qui lui manque. La personne qui lit le rapport sait que trois commandes attendent une réponse, et peut décider en connaissance de cause.

# Faut-il remplir les valeurs manquantes ?

Parfois, mais jamais par réflexe. Avant de remplacer un vide par zéro ou par une moyenne, demandez-vous pourquoi il manque :

- **Oubli de saisie** : retrouvez la vraie valeur à la source.
- **Vide qui signifie zéro** : remplacez par zéro, et écrivez cette règle.
- **Information inconnue** : gardez le vide. Une moyenne inventée ressemble à une mesure, mais n'en est pas une.

# La liste à garder sous la main

1. Conserver le fichier brut.
2. Harmoniser les textes.
3. Convertir les montants, puis afficher les échecs.
4. Convertir les dates avec un format explicite.
5. Traiter les doublons sur un identifiant.
6. Séparer les lignes valides des lignes à vérifier.

Ces étapes écrites dans un script se rejouent en quelques secondes sur le fichier du mois suivant. C'est la base d'un [rapport Excel automatique](/blog/automatiser-rapport-excel-python) ou d'un [pipeline ETL](/blog/pipeline-etl-python-sql).

Pour apprendre pas à pas, consultez [les formations](/courses). Pour confier un fichier compliqué, [écrivez-moi](/contact).
