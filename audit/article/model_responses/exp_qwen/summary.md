# LLM explanation experiment: ollama qwen2.5:7b

15 recommendations (LEA, seed 42, top 3 of each query); prompts explain_v1 / extract_v1; temperature 0; 0 API calls, 60 cache hits.

| condition | claims | per expl. | supported | contradicted | insufficient | unsupported rate | application claims | fully supported expl. |
|---|---|---|---|---|---|---|---|---|
| C1_bare | 78 | 5.2 | 0 | 7 | 71 | 100.0% | 47 | 0/15 |
| C2_values | 84 | 5.6 | 55 | 3 | 26 | 34.5% | 13 | 2/15 |
| C3_provenance | 84 | 5.6 | 45 | 10 | 29 | 46.4% | 18 | 0/15 |
| C4_feedback | 70 | 4.7 | 41 | 7 | 22 | 41.4% | 13 | 1/15 |
