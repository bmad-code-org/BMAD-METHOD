# Code Review Guidelines

- SQL queries in `src/queries/` must never interpolate untrusted parameters directly into SQL strings.
