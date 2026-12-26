"The average delivery time is 8 days." The sentence sounds clear. Yet it can be true while almost every customer receives their order in 4 days. To read a number properly, you need to know what it summarises, and what it hides.

This article explains four tools: the mean, the median, the standard deviation and the confidence interval. No complicated formulas, just one fictional example that we will follow to the end.

# An example: ten delivery times

```python
from statistics import mean, median, stdev

days = [3, 4, 4, 4, 5, 3, 4, 5, 4, 44]

print("Mean:", mean(days))
print("Median:", median(days))
```

```text
Mean: 8
Median: 4.0
```

Nine orders arrived in 3 to 5 days. A single one took 44 days. It is enough to double the mean.

# Mean or median?

The **mean** shares the total out equally. It is useful when the total matters: a budget, a stock, revenue.

The **median** is the middle value once the data is sorted. Half of the orders are below it, half above. It describes the usual case better, and an extreme value barely moves it.

- To forecast the month's total cost, use the mean.
- To tell a customer the usual delivery time, look at the median.
- When the two are far apart, show both and find out why.

Should we delete the 44-day delivery? Not automatically. If it is a typing error, correct it. If it is real, it may be the most important information in the file.

# Measuring the spread

Two carriers can have the same mean and offer a very different service:

```python
steady = [5, 5, 6, 5, 4, 5]
erratic = [1, 9, 2, 10, 3, 5]

for name, values in [("Steady", steady), ("Erratic", erratic)]:
    print(f"{name}: mean {mean(values)}, standard deviation {stdev(values):.1f}")
```

```text
Steady: mean 5, standard deviation 0.6
Erratic: mean 5, standard deviation 3.7
```

The **standard deviation** tells you how far values usually are from the mean. It uses the same unit, here days. The larger it is, the less reliable the mean is as a promise.

Like the mean, the standard deviation reacts strongly to extreme values. In that case, quartiles are more telling. They frame the middle half of the data:

```python
from statistics import quantiles

q1, _, q3 = quantiles(days, n=4, method="inclusive")
print(f"Standard deviation: {stdev(days):.1f} days")
print(f"The middle half runs from {q1} to {q3} days")
```

```text
Standard deviation: 12.7 days
The middle half runs from 4.0 to 4.75 days
```

A standard deviation of more than 12 days for deliveries that almost all took 4 days: the number is correct, but it mostly describes the late order.

# How certain is the result?

We usually measure only a sample. Another week would have given a slightly different mean. The **confidence interval** gives a range that is compatible with the data.

```python
from math import sqrt
from scipy.stats import t

def interval_95(values):
    n = len(values)
    margin = float(t.ppf(0.975, n - 1)) * stdev(values) / sqrt(n)
    return round(mean(values) - margin, 1), round(mean(values) + margin, 1)

scores = [7, 8, 6, 9, 7, 8, 7, 6, 8, 9]
print("Mean:", mean(scores))
print("10 answers:", interval_95(scores))
print("40 answers:", interval_95(scores * 4))
```

```text
Mean: 7.5
10 answers: (6.7, 8.3)
40 answers: (7.2, 7.8)
```

The mean satisfaction score is 7.5 out of 10. With ten answers, the true mean could reasonably lie between 6.7 and 8.3. For illustration, we then repeated the same scores four times: with the same spread, the interval is about half as wide. In real life, never duplicate your data, you need new answers.

What does "95%" mean? If you repeated the survey many times using the same method, about 95% of the resulting intervals would contain the true mean. It does not fix a bad sample: asking only loyal customers gives a precise and misleading result.

The calculation also assumes independent answers, and no extreme values when the sample is small. It would therefore suit our ten delivery times poorly.

# Five common traps

1. **Averaging averages.** A branch with 10 customers and one with 1,000 do not carry the same weight. Go back to the underlying data.
2. **Concluding from very few cases.** Going from 1 to 2 complaints is "+100%". Always give the counts.
3. **Confusing correlation and cause.** Two lines rising together may depend on a third factor, such as the season.
4. **Forgetting who is missing.** A survey says nothing about those who did not answer.
5. **Choosing the indicator afterwards.** Decide on the measure before seeing the results, not after.

The first trap can be checked in a few lines:

```python
customers = [10, 1000]
satisfaction = [9.0, 6.0]

simple = mean(satisfaction)
weighted = sum(c * s for c, s in zip(customers, satisfaction)) / sum(customers)
print(f"Mean of means: {simple:.2f}")
print(f"Mean per customer: {weighted:.2f}")
```

```text
Mean of means: 7.50
Mean per customer: 6.03
```

# The right reflex

Before sharing a number, ask four questions: how many cases? What is the median? How wide is the spread? Where does the data come from? A complete sentence looks like this: "Across 10 orders, the median delivery time is 4 days; one order took 44 days and needs a closer look."

It is longer than "8 days on average", but it lets you act.

These ideas are useful every day for [choosing useful KPIs](/blog/tableau-de-bord-kpi-utiles) and for [cleaning a file](/blog/nettoyer-donnees-pandas). To practise them, see [the courses](/courses). To have your data analysed, take a look at [my data services](/services/data).
