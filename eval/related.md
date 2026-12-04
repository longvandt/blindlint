# Missing related work: leave-one-out on the eval corpus

59 papers, 3149 references found in OpenAlex. Each reference was hidden in turn; the table counts how
often the suggestions made from the other references bring it back.

| ranking | recovered in the top 5 | recovered in the top 10 |
|---|---|---|
| co-citation + 0.6 × coupling (shipped) | 328 (10.4%) | 475 (15.1%) |
| co-citation only | 290 (9.2%) | 423 (13.4%) |
| coupling only | 90 (2.9%) | 139 (4.4%) |
| co-citation + coupling | 327 (10.4%) | 466 (14.8%) |

Papers where at least one hidden reference came back in the top 5: 57 of 59.

Put differently: for a paper with 50 references, about 5 of them would have been suggested in
the top 5 had the authors forgotten them. This is a lower bound: a good suggestion the authors did not cite
counts as a miss here. Coupling alone is weak, but it adds recent papers that co-citation cannot see yet.
