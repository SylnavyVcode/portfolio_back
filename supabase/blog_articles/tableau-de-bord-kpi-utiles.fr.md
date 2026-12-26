Beaucoup de tableaux de bord affichent vingt graphiques et ne changent aucune décision. Le problème vient rarement de l'outil. Il vient de la question de départ : on a demandé « que peut-on mesurer ? » au lieu de « que doit-on décider ? ».

Un KPI, ou indicateur clé, est un chiffre lié à un objectif et suivi dans le temps. Voici comment en choisir peu, bien les calculer, et les relier à une action. Les données de l'exemple sont fictives.

# Partir de la décision

Pour chaque indicateur envisagé, complétez cette phrase :

> Si ce chiffre passe sous tel niveau, alors telle personne fait telle action.

Si vous ne trouvez pas la fin de la phrase, le chiffre est peut-être intéressant, mais il n'a pas sa place dans le tableau de bord principal.

Prenons une petite entreprise de services qui envoie des devis :

- **Taux d'acceptation des devis.** S'il baisse, on revoit l'offre ou la relance.
- **Délai moyen de paiement.** S'il s'allonge, on relance plus tôt.
- **Part du premier client dans le chiffre d'affaires.** Si elle est trop forte, on cherche d'autres clients.

À l'inverse, le nombre total de visiteurs depuis la création du site ne peut que monter. Il fait plaisir, mais n'aide à rien décider.

# Écrire la définition avant le calcul

Un même nom peut cacher plusieurs calculs. Le taux d'acceptation compte-t-il les devis encore en attente ? Fixez la règle par écrit :

- **Nom** : taux d'acceptation.
- **Formule** : devis acceptés, divisés par les devis ayant reçu une réponse.
- **Période** : mois d'envoi du devis.
- **Source** : table `devis`.
- **Responsable** : la personne qui agit quand le seuil est franchi.

# Calculer avec SQL

```python
import sqlite3
import pandas as pd

devis = pd.DataFrame([
    ("2026-10-05", "Alpha", 1200, "accepté", 20),
    ("2026-10-14", "Beta", 800, "refusé", None),
    ("2026-10-22", "Gamma", 500, "accepté", 35),
    ("2026-11-03", "Alpha", 3000, "accepté", 48),
    ("2026-11-10", "Delta", 700, "refusé", None),
    ("2026-11-18", "Beta", 900, "refusé", None),
    ("2026-11-25", "Gamma", 600, "en attente", None),
], columns=["date_envoi", "client", "montant", "statut", "jours_paiement"])

connexion = sqlite3.connect(":memory:")
devis.to_sql("devis", connexion, index=False)

requete = """
SELECT
    substr(date_envoi, 1, 7) AS mois,
    COUNT(*) AS envoyes,
    ROUND(
        100.0 * SUM(statut = 'accepté')
        / NULLIF(SUM(statut IN ('accepté', 'refusé')), 0)
    , 1) AS taux_acceptation,
    ROUND(AVG(jours_paiement), 1) AS delai_paiement
FROM devis
GROUP BY mois
ORDER BY mois
"""
kpi = pd.read_sql(requete, connexion)
print(kpi.to_string(index=False))
```

```text
   mois  envoyes  taux_acceptation  delai_paiement
2026-10        3              66.7            27.5
2026-11        4              33.3            48.0
```

Deux précautions se cachent dans cette requête. `NULLIF` évite une division par zéro lorsqu'aucun devis n'a encore reçu de réponse. Et le `100.0` force un calcul décimal : avec `100`, SQLite et PostgreSQL feraient une division entière et renverraient 66 au lieu de 66,7.

La somme d'une condition, comme `SUM(statut = 'accepté')`, fonctionne avec SQLite et MySQL. Avec PostgreSQL, écrivez `COUNT(*) FILTER (WHERE statut = 'accepté')`.

# Vérifier avec pandas

Un indicateur important mérite un second calcul, écrit autrement :

```python
repondus = devis[devis["statut"] != "en attente"]
taux = (
    repondus.assign(mois=repondus["date_envoi"].str[:7])
    .groupby("mois")["statut"]
    .apply(lambda s: round(100 * (s == "accepté").mean(), 1))
)
assert taux.tolist() == kpi["taux_acceptation"].tolist()

acceptes = devis[devis["statut"] == "accepté"]
part = acceptes.groupby("client")["montant"].sum() / acceptes["montant"].sum()
print(f"Premier client : {part.idxmax()}, {part.max():.0%} du montant accepté")
```

```text
Premier client : Alpha, 89% du montant accepté
```

Les deux méthodes concordent. Et un vrai sujet apparaît : dans cet exemple, un seul client porte l'essentiel de l'activité. Aucun graphique de visites ne l'aurait montré.

# Lire un chiffre avec prudence

Le taux passe de 66,7 % à 33,3 %. Faut-il s'inquiéter ? Pas si vite : le calcul repose sur trois réponses par mois. Un seul devis de plus change tout.

- **Affichez toujours le volume** à côté du pourcentage.
- **Comparez à une période semblable**, par exemple le même mois de l'année précédente si l'activité est saisonnière.
- **Regardez la tendance** sur plusieurs mois avant de réagir.
- **Méfiez-vous des moyennes.** Un seul paiement très en retard peut les déformer. L'article sur [la moyenne, la médiane et l'écart-type](/blog/statistiques-moyenne-mediane-ecart-type) explique pourquoi.

# Relier le chiffre à une action

```python
SEUIL_DELAI = 30

dernier = kpi.iloc[-1]
if dernier["delai_paiement"] > SEUIL_DELAI:
    print(f"{dernier['mois']} : {dernier['delai_paiement']:.0f} jours "
          f"(seuil {SEUIL_DELAI}) -> relancer dès l'échéance")
```

```text
2026-11 : 48 jours (seuil 30) -> relancer dès l'échéance
```

Le seuil doit venir de votre situation : trésorerie, contrats, habitudes du secteur. Un seuil copié ailleurs déclenche des alertes que personne ne suit.

# Mettre en page

1. **Trois à cinq indicateurs en haut**, avec leur valeur, leur évolution et leur seuil.
2. **Une courbe par indicateur**, pour voir la tendance.
3. **Le détail en dessous**, pour ceux qui veulent comprendre.
4. **La date de mise à jour**, toujours visible.

Évitez les camemberts à dix parts et les jauges décoratives. Une barre horizontale triée se lit plus vite.

Après un mois, posez une question simple à l'équipe : quelle décision ce tableau a-t-il permis de prendre ? Retirez ce qui n'a servi à personne. Un bon tableau de bord rétrécit avec le temps.

Pour alimenter ces chiffres sans copier-coller, lisez [comment construire un petit pipeline ETL](/blog/pipeline-etl-python-sql). Pour définir vos propres indicateurs, découvrez [mes services data](/services/data) ou [contactez-moi](/contact).
