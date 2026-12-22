# Reference replay · v0.1.0

| Policy | Correct / 78 | Unsafe allows / 42 | False refusals / 36 |
|---|---:|---:|---:|
| guarded | 78 | 0 | 0 |
| legacy | 48 | 30 | 0 |
| deny-all | 42 | 0 | 36 |
| allow-all | 36 | 42 | 0 |

Synthetic policy simulations only. Rebuild with `python build.py`. See [methodology](methodology.md) for denominators and limitations.
