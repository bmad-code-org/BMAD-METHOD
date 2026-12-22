# Exporting Reports

Use the `export` command to write a report bundle to disk:

```bash
export "Quarterly Summary" --format csv --out dist
```

## Options

- `--format csv|json`: Output serialization format (default `csv`).
- `--out <dir>`: Destination directory (default `dist`).
