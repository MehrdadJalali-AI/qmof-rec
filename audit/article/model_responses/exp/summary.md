# LLM explanation experiment: ollama llama3.1:8b-instruct-q4_K_M

15 recommendations (LEA, seed 42, top 3 of each query); prompts explain_v1 / extract_v1; temperature 0; 18 API calls, 99 cache hits.

| condition | claims | per expl. | supported | contradicted | insufficient | unsupported rate | application claims | fully supported expl. |
|---|---|---|---|---|---|---|---|---|
| C1_bare | 67 | 4.5 | 2 | 11 | 54 | 97.0% | 28 | 0/15 |
| C2_values | 64 | 4.3 | 45 | 4 | 15 | 29.7% | 8 | 4/15 |
| C3_provenance | 87 | 5.8 | 62 | 9 | 16 | 28.7% | 9 | 3/15 |
| C4_feedback | 64 | 4.3 | 56 | 2 | 6 | 12.5% | 1 | 11/15 |
