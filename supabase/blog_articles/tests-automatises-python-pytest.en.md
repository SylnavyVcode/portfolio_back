You fix one function, everything seems to work, and two days later another part of the program breaks. An automated test is there to prevent this: it is a small program that checks that your code still does what it should.

In this article, we test a Python function with pytest, and the test will find a real defect. You only need to know how to write a function.

# The function to test

An accounting export contains amounts written as text, such as `€1 250.50`. We want a number. Here is `amounts.py`:

```python
from decimal import Decimal


def read_amount(text):
    clean = text.replace("€", "").replace(" ", "")
    return Decimal(clean)
```

We use `Decimal` rather than `float`, because floating-point numbers round money badly: in Python, `0.1 + 0.2` gives `0.30000000000000004`.

# The first test

Install the tool with `pip install pytest`, then create `test_amounts.py` next to it:

```python
from decimal import Decimal

from amounts import read_amount


def test_reads_a_simple_amount():
    assert read_amount("€1 250.50") == Decimal("1250.50")
```

Run `pytest -q` in the folder:

```text
.                                                                        [100%]
1 passed
```

Pytest finds files whose name starts with `test_` on its own, then runs the functions that also start with `test_`. The word `assert` means: this must be true, otherwise the test fails.

# Test several cases without repeating yourself

One example does not prove much. With `parametrize`, the same test runs on a list of cases:

```python
from decimal import Decimal

import pytest

from amounts import read_amount


@pytest.mark.parametrize("text, expected", [
    ("€1 250.50", "1250.50"),
    ("80", "80"),
    ("-15.00 €", "-15.00"),
    ("1\u202f250.50\u00a0€", "1250.50"),
])
def test_reads_common_formats(text, expected):
    assert read_amount(text) == Decimal(expected)
```

The last case looks strange. `\u202f` and `\u00a0` are non-breaking spaces: they look like a normal space, but they are different characters. Spreadsheets and websites often put them in amounts. Result:

```text
...F                                                                     [100%]
1 failed, 3 passed
```

The test has just found a defect the eye cannot see. Without it, the program would have stopped on the first real file.

# Fix, then run again

In Python, `split()` without an argument splits on every kind of space, including non-breaking ones. We use it to remove them:

```python
from decimal import Decimal


def read_amount(text):
    return Decimal("".join(text.replace("€", "").split()))
```

```text
....                                                                     [100%]
4 passed
```

The test stays in the project. If someone rewrites the function in a year and forgets this case, they will know right away.

# Check errors too

What should the function do with `"to check"`? Certainly not return zero: a wrong total is worse than a stop. We want a clear error, and a test that requires it:

```python
from decimal import InvalidOperation

import pytest

from amounts import read_amount


@pytest.mark.parametrize("text", ["to check", "", "12.5.0"])
def test_rejects_text_that_is_not_an_amount(text):
    with pytest.raises(InvalidOperation):
        read_amount(text)
```

```text
...                                                                      [100%]
3 passed
```

# What should you test first?

There is no need to aim for 100% of the code. Start where a mistake is expensive:

1. **Money, date and access-rights calculations.**
2. **Defects you have already met.** Write the failing test first, then fix the code.
3. **Edge cases**: empty text, zero, a negative value, a very large number.
4. **What you are about to change**, so you know if you break something.

# Mistakes that make tests useless

- **Copying the calculation into the test.** If the formula is wrong, so is the test. Write the expected result by hand.
- **Checking everything in one test.** When it fails, you do not know why.
- **Depending on the Internet or today's date.** The test then fails although the code has not changed.
- **Keeping a test that fails "sometimes".** The team ends up ignoring all the others. Repair it or remove it.

# What next?

Run the tests before each push, then let a server do it for you. To test a whole website in a real browser, read [the Playwright article](/blog/playwright-automation). For a script that handles files, combine these tests with [the rules of safe automation](/blog/automatiser-taches-repetitives-python).

Would you like to make an existing application more reliable? See [my software testing service](/services/qa) or [tell me about your project](/contact).
