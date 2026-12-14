"""Functional tests for SC5: run the real program, the way a dispatcher does (docs/spec.md).

What is a functional test?
    It runs the WHOLE program, like a user in a terminal, and checks what it
    prints and its exit code. It is slower than a unit test, and it does not
    tell you which function is wrong. It checks what the user sees.

How to run only this file:
    uv run pytest tests/functional -v

The exit code is how a program says what happened (0 = fine):
    0  the delivery is feasible
    1  the delivery is not feasible
    2  the input was refused (the program prints "error: ..." on stderr)

How to read a test below:
      Rule   - the rule of the spec that the test checks (also in the test name: test_sc5_...).
      Given  - the command we run.
      Check  - what must be true. If it is not true, the test FAILS.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(*args):
    """Helper (not a test): run `python drone.py <args>` and return the finished process.

    The result has three parts we check: .returncode (the exit code),
    .stdout (what the program printed) and .stderr (its error messages).
    """
    return subprocess.run([sys.executable, "drone.py", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=30)


def test_sc5_feasible_delivery():
    """Rule:  SC5. The program prints 7 lines, in this order, and exits with 0 when feasible.
    Given:  uv run drone.py --distance 10 --payload 2
    Check:  exit code 0, and exactly these 7 lines (one decimal each).
    """
    result = run("--distance", "10", "--payload", "2")
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "distance: 10.0 km",
        "payload: 2.0 kg",
        "headwind: 0.0 m/s",
        "energy used: 177.8 Wh",
        "battery left: 322.2 Wh",
        "reserve: 100.0 Wh",
        "feasible: yes",
    ]


def test_sc5_too_far_exits_with_1():
    """Rule:  SC5. The program exits with 1 when the delivery is not feasible.
    Given:  uv run drone.py --distance 30 --payload 2   (30 km is too far)
    Check:  exit code 1, and the output says "feasible: no".
    """
    result = run("--distance", "30", "--payload", "2")
    assert result.returncode == 1
    assert "feasible: no" in result.stdout


def test_sc5_refused_input_exits_with_2():
    """Rule:  SC5. The program exits with 2 when the input is refused, and prints the error on stderr.
    Given:  uv run drone.py --distance 10 --payload 9   (9 kg is over the 3 kg limit)
    Check:  exit code 2, stderr starts with "error:", and nothing is printed on stdout.
    """
    result = run("--distance", "10", "--payload", "9")
    assert result.returncode == 2
    assert result.stderr.startswith("error:")
    assert result.stdout == ""


def test_sc2_program_says_no_at_23_km():
    result = run("--distance", "23", "--payload", "2")   # run the program, like a dispatcher
    assert result.returncode == 1                          # exit code 1 = not feasible
    assert "battery left: 91.1 Wh" in result.stdout        # from the SC2 table
    assert "feasible: no" in result.stdout


def test_sc2_program_says_yes_at_22_km():
    result = run("--distance", "22", "--payload", "2")
    assert result.returncode == 0                          # exit code 0 = feasible
    assert "battery left: 108.9 Wh" in result.stdout       # from the SC2 table
    assert "feasible: yes" in result.stdout
    