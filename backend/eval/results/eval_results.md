# Evaluation results

- Test set: 12 questions (code=2, doc=3, multi-hop=2, sql=4, web=1)
- Provider: `openai` / `gpt-4o-mini`

## With critic vs without critic

| Metric                    | With critic | Without critic |
|---------------------------|-------------|----------------|
| LLM-judge mean (1-5)      | 5.0         | n/a            |
| LLM-judge pass rate (>=4) | 1.0         | n/a            |
| Exact match on key figure | 1.0         | n/a            |
| Routing accuracy          | 1.0         | n/a            |
| Mean revisions            | 1.0         | n/a            |
| Mean latency (s)          | 13.5        | n/a            |

## Per category (with critic)

| Category | Judge mean | Exact match |
|----------|------------|-------------|
| code     | 5.00       | 2/2         |

## Per question (with critic)

| Question | Judge | Exact |
|----------|-------|-------|
| code-01  | 5/5   | pass  |
| code-02  | 5/5   | pass  |
