# Testing Guide

- Run the full suite with `PYTHONPATH=src python3 -m unittest discover -s tests`.
- Write behavior tests with independent, hand-checked `Decimal` expected values rather than recomputing the production formula inside the test.
