Vous corrigez une fonction, tout semble marcher, et deux jours plus tard une autre partie du programme tombe en panne. Un test automatisé sert à éviter cela : c'est un petit programme qui vérifie que votre code fait toujours ce qu'il doit faire.

Dans cet article, nous testons une fonction Python avec pytest, et le test va trouver un vrai défaut. Il faut seulement savoir écrire une fonction.

# La fonction à tester

Un export comptable contient des montants écrits en texte, comme `1 250,50 €`. Nous voulons un nombre. Voici `montants.py` :

```python
from decimal import Decimal


def lire_montant(texte):
    propre = texte.replace("€", "").replace(" ", "").replace(",", ".")
    return Decimal(propre)
```

Nous utilisons `Decimal` et non `float`, car les nombres à virgule flottante arrondissent mal l'argent : en Python, `0.1 + 0.2` donne `0.30000000000000004`.

# Le premier test

Installez l'outil avec `pip install pytest`, puis créez `test_montants.py` à côté :

```python
from decimal import Decimal

from montants import lire_montant


def test_lit_un_montant_simple():
    assert lire_montant("1 250,50 €") == Decimal("1250.50")
```

Lancez `pytest -q` dans le dossier :

```text
.                                                                        [100%]
1 passed
```

Pytest trouve seul les fichiers dont le nom commence par `test_`, puis exécute les fonctions qui commencent aussi par `test_`. Le mot `assert` veut dire : ceci doit être vrai, sinon le test échoue.

# Tester plusieurs cas sans se répéter

Un seul exemple ne prouve pas grand-chose. Avec `parametrize`, le même test s'exécute sur une liste de cas :

```python
from decimal import Decimal

import pytest

from montants import lire_montant


@pytest.mark.parametrize("texte, attendu", [
    ("1 250,50 €", "1250.50"),
    ("80", "80"),
    ("-15,00 €", "-15.00"),
    ("1\u202f250,50\u00a0€", "1250.50"),
])
def test_lit_les_formats_courants(texte, attendu):
    assert lire_montant(texte) == Decimal(attendu)
```

Le dernier cas a l'air étrange. `\u202f` et `\u00a0` sont des espaces insécables : ils ressemblent à une espace normale, mais ce sont d'autres caractères. Les tableurs et les sites web en mettent souvent dans les montants. Résultat :

```text
...F                                                                     [100%]
1 failed, 3 passed
```

Le test vient de trouver un défaut invisible à l'œil. Sans lui, le programme se serait arrêté sur le premier vrai fichier.

# Corriger, puis relancer

En Python, `split()` sans argument coupe sur toutes les espaces, y compris les insécables. On s'en sert pour les retirer :

```python
from decimal import Decimal


def lire_montant(texte):
    sans_espaces = "".join(texte.replace("€", "").split())
    return Decimal(sans_espaces.replace(",", "."))
```

```text
....                                                                     [100%]
4 passed
```

Le test reste dans le projet. Si quelqu'un réécrit la fonction dans un an et oublie ce cas, il le saura tout de suite.

# Vérifier aussi les erreurs

Que doit faire la fonction avec `"à vérifier"` ? Surtout pas renvoyer zéro : un total faux est pire qu'un arrêt. Nous voulons une erreur claire, et un test qui l'exige :

```python
from decimal import InvalidOperation

import pytest

from montants import lire_montant


@pytest.mark.parametrize("texte", ["à vérifier", "", "12,5,0"])
def test_refuse_un_texte_qui_n_est_pas_un_montant(texte):
    with pytest.raises(InvalidOperation):
        lire_montant(texte)
```

```text
...                                                                      [100%]
3 passed
```

# Que tester en premier ?

Inutile de viser 100 % du code. Commencez là où une erreur coûte cher :

1. **Les calculs d'argent, de dates et de droits d'accès.**
2. **Les défauts déjà rencontrés.** Écrivez d'abord le test qui échoue, puis corrigez.
3. **Les cas limites** : texte vide, zéro, valeur négative, très grand nombre.
4. **Ce que vous vous apprêtez à modifier**, pour savoir si vous cassez quelque chose.

# Les erreurs qui rendent les tests inutiles

- **Recopier le calcul dans le test.** Si la formule est fausse, le test l'est aussi. Écrivez le résultat attendu à la main.
- **Tout vérifier dans un seul test.** Quand il échoue, on ne sait pas pourquoi.
- **Dépendre d'Internet ou de la date du jour.** Le test échoue alors sans que le code ait changé.
- **Garder un test qui échoue « parfois ».** L'équipe finit par ignorer tous les autres. Réparez-le ou retirez-le.

# Et ensuite ?

Lancez les tests avant chaque envoi de code, puis laissez un serveur le faire pour vous. Pour tester un site entier dans un vrai navigateur, lisez [l'article sur Playwright](/blog/playwright-automation). Pour un script qui traite des fichiers, combinez ces tests avec [les règles d'une automatisation sans risque](/blog/automatiser-taches-repetitives-python).

Vous voulez fiabiliser une application existante ? Voyez [mon service de test logiciel](/services/qa) ou [décrivez-moi votre projet](/contact).
