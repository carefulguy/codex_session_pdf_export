::: {.contents}
# Prompts

- [1 · How can a document cache reduce the number of database queries?](#codex-message-1)
:::

## 1 · User {#codex-message-1}

How can a document cache reduce the number of database queries?

## 2 · Assistant {#codex-message-2}

### Processing

```mermaid
flowchart LR
N0["Request"]
N1["Cache lookup"]
N2["Response"]
N0 --> N1 --> N2
```

For $N=200$ requests, the database handled $k=3$ queries. The fraction served from cache was

\[
\begin{aligned}
R &= 1-\frac{k}{N} \\
  &= 1-\frac{3}{200} = 98.5\%
\end{aligned}
\]

### Cache lookup

```mermaid
flowchart TD
 A{Cache hit?} -->|Yes| B[Return cached result]
 A -->|No| C[Query database]
```

On a miss, store the database result for the next request.
