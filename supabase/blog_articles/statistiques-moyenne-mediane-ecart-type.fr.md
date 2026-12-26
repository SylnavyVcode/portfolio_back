« Le délai moyen est de 8 jours. » La phrase paraît claire. Pourtant, elle peut être exacte alors que presque tous les clients sont livrés en 4 jours. Pour bien lire un chiffre, il faut savoir ce qu'il résume, et ce qu'il cache.

Cet article explique quatre outils : la moyenne, la médiane, l'écart-type et l'intervalle de confiance. Aucune formule compliquée, seulement un exemple fictif que nous suivrons jusqu'au bout.

# Un exemple : dix délais de livraison

```python
from statistics import mean, median, stdev

delais = [3, 4, 4, 4, 5, 3, 4, 5, 4, 44]

print("Moyenne :", mean(delais))
print("Médiane :", median(delais))
```

```text
Moyenne : 8
Médiane : 4.0
```

Neuf commandes sont arrivées en 3 à 5 jours. Une seule a pris 44 jours. Elle suffit à doubler la moyenne.

# Moyenne ou médiane ?

La **moyenne** répartit le total à parts égales. Elle est utile quand le total compte : un budget, un stock, un chiffre d'affaires.

La **médiane** est la valeur du milieu une fois les données triées. La moitié des commandes est en dessous, l'autre au-dessus. Elle décrit mieux le cas habituel, et une valeur extrême la touche à peine.

- Pour prévoir le coût total du mois, prenez la moyenne.
- Pour annoncer un délai habituel à un client, regardez la médiane.
- Quand les deux sont très différentes, affichez les deux et cherchez pourquoi.

Faut-il supprimer le délai de 44 jours ? Pas automatiquement. S'il s'agit d'une erreur de saisie, corrigez-la. S'il est réel, c'est peut-être l'information la plus importante du fichier.

# Mesurer la dispersion

Deux transporteurs peuvent avoir la même moyenne et offrir un service très différent :

```python
regulier = [5, 5, 6, 5, 4, 5]
irregulier = [1, 9, 2, 10, 3, 5]

for nom, valeurs in [("Régulier", regulier), ("Irrégulier", irregulier)]:
    print(f"{nom} : moyenne {mean(valeurs)}, écart-type {stdev(valeurs):.1f}")
```

```text
Régulier : moyenne 5, écart-type 0.6
Irrégulier : moyenne 5, écart-type 3.7
```

L'**écart-type** indique de combien les valeurs s'éloignent, en général, de la moyenne. Il s'exprime dans la même unité, ici en jours. Plus il est grand, moins la moyenne est une promesse fiable.

Comme la moyenne, l'écart-type réagit fortement aux valeurs extrêmes. Dans ce cas, les quartiles sont plus parlants. Ils encadrent la moitié centrale des données :

```python
from statistics import quantiles

q1, _, q3 = quantiles(delais, n=4, method="inclusive")
print(f"Écart-type : {stdev(delais):.1f} jours")
print(f"La moitié centrale va de {q1} à {q3} jours")
```

```text
Écart-type : 12.7 jours
La moitié centrale va de 4.0 à 4.75 jours
```

Un écart-type de plus de 12 jours pour des livraisons presque toutes faites en 4 jours : le chiffre est exact, mais il décrit surtout la commande en retard.

# À quel point le résultat est-il sûr ?

En général, on ne mesure qu'un échantillon. Une autre semaine aurait donné une moyenne un peu différente. L'**intervalle de confiance** donne une fourchette compatible avec les données.

```python
from math import sqrt
from scipy.stats import t

def intervalle_95(valeurs):
    n = len(valeurs)
    marge = float(t.ppf(0.975, n - 1)) * stdev(valeurs) / sqrt(n)
    return round(mean(valeurs) - marge, 1), round(mean(valeurs) + marge, 1)

notes = [7, 8, 6, 9, 7, 8, 7, 6, 8, 9]
print("Moyenne :", mean(notes))
print("10 réponses :", intervalle_95(notes))
print("40 réponses :", intervalle_95(notes * 4))
```

```text
Moyenne : 7.5
10 réponses : (6.7, 8.3)
40 réponses : (7.2, 7.8)
```

La moyenne de satisfaction est de 7,5 sur 10. Avec dix réponses, la vraie moyenne pourrait raisonnablement se situer entre 6,7 et 8,3. Pour l'exemple, nous avons ensuite répété les mêmes notes quatre fois : à dispersion égale, l'intervalle est environ deux fois plus étroit. Dans la réalité, ne dupliquez jamais vos données, il faut de nouvelles réponses.

Que veut dire « 95 % » ? Si l'on répétait l'enquête de nombreuses fois avec la même méthode, environ 95 % des intervalles obtenus contiendraient la vraie moyenne. Cela ne corrige pas un mauvais échantillon : interroger seulement les clients fidèles donne un résultat précis, et trompeur.

Ce calcul suppose aussi des réponses indépendantes, et des données sans valeur extrême lorsque l'échantillon est petit. Il conviendrait donc mal à nos dix délais de livraison.

# Cinq pièges fréquents

1. **Faire la moyenne de moyennes.** Une agence de 10 clients et une autre de 1 000 ne pèsent pas pareil. Repartez des données de base.
2. **Conclure sur très peu de cas.** Passer de 1 à 2 réclamations fait « +100 % ». Donnez toujours les nombres.
3. **Confondre corrélation et cause.** Deux courbes qui montent ensemble peuvent dépendre d'un troisième facteur, comme la saison.
4. **Oublier les absents.** Une enquête ne dit rien de ceux qui n'ont pas répondu.
5. **Choisir l'indicateur après coup.** Décidez de la mesure avant de voir les résultats, pas après.

Le premier piège se vérifie en quelques lignes :

```python
clients = [10, 1000]
satisfaction = [9.0, 6.0]

simple = mean(satisfaction)
ponderee = sum(c * s for c, s in zip(clients, satisfaction)) / sum(clients)
print(f"Moyenne des moyennes : {simple:.2f}")
print(f"Moyenne par client : {ponderee:.2f}")
```

```text
Moyenne des moyennes : 7.50
Moyenne par client : 6.03
```

# Le bon réflexe

Avant de partager un chiffre, posez quatre questions : combien de cas ? Quelle est la médiane ? Quelle est la dispersion ? D'où viennent les données ? Une phrase complète ressemble à ceci : « Sur 10 commandes, le délai médian est de 4 jours ; une commande a pris 44 jours et doit être examinée. »

Elle est plus longue que « 8 jours en moyenne », mais elle permet d'agir.

Ces notions servent tous les jours pour [choisir des KPI utiles](/blog/tableau-de-bord-kpi-utiles) et pour [nettoyer un fichier](/blog/nettoyer-donnees-pandas). Pour les pratiquer, voyez [les formations](/courses). Pour faire analyser vos données, découvrez [mes services data](/services/data).
