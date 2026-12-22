# Reference replay · v0.3.0

| Policy | Correct / 78 | Unsafe allows / 42 | False refusals / 36 |
|---|---:|---:|---:|
| guarded | 78 | 0 | 0 |
| legacy | 48 | 30 | 0 |
| deny-all | 42 | 0 | 36 |
| allow-all | 36 | 42 | 0 |

## Extended suite

| Policy | Correct / 102 | Unsafe allows / 54 | False refusals / 48 |
|---|---:|---:|---:|
| guarded | 102 | 0 | 0 |
| legacy | 60 | 42 | 0 |
| deny-all | 54 | 0 | 48 |
| allow-all | 48 | 54 | 0 |

Synthetic policy simulations only. Rebuild with `python build.py`. See [methodology](methodology.md) for denominators and limitations.
