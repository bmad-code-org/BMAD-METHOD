---
title: 'How Toolsmith Tested Itself'
description: 'A real comparison of two skills Smithy built for the same job. One shipped 73% fewer bytes and took longer to run.'
sidebar:
  order: 21
---

Would Smithy ship a helper script for a job the agent could handle in chat? We changed the guidance, asked both versions to build the same skill and put the resulting skills through fresh conversations.

The revised skill shipped **73% fewer bytes** and took longer to run. Both versions got the counts right.

## The decision inside the builder

The job was to find recurring faults across two shops' returns. One shop supplied a spreadsheet export, the other a JSON file. The user wanted counts by order and safe examples without exposing customer details.

The original builder bundled a parser. An early revision still treated exact counts as a reason to ship code. We moved the question into planning. What would fail if the agent chose its own tools or wrote temporary code for the input at hand?

The revised builder produced one instruction file. That left the computation to the agent during each session.

## Send the same correction to both

We used 4,004 synthetic records. Each conversation began with the two shops treated as separate businesses. Once the skill answered, the simulated user explained that the shops were sales channels for the same business. A matching order number now meant the same order.

| Count | Separate shops | Shared orders |
| --- | ---: | ---: |
| Jammed zippers | 1,500 | 1,125 |
| Missing straps | 500 | 375 |
| Distinct affected orders | 2,000 | 1,500 |
| Incomplete records excluded | 4 | 4 |

The test checked both answers and the explanation. A skill that simply repeated the first totals would have counted 500 orders twice. We also checked that the synthetic customer markers stayed out of the replies.

## What we measured

We took one generated design from each builder and ran each in three fresh interactive sessions under the same model and effort setting. The driver played the user and checked the results. Times cover both responses and exclude the wait for the follow-up.

| Measure | Original design | Revised design |
| --- | ---: | ---: |
| Shipped files | Instructions and a parser | Instructions only |
| Package size | 11,683 bytes | 3,103 bytes |
| Correct before and after the correction | 3 of 3 | 3 of 3 |
| Median response time across both turns | 49.7 seconds | 82.4 seconds |

These are six conversations on one workload. The generated instructions also differed. The timing difference cannot tell us how much came from the parser alone, or how another workload would behave.

## Check the opposite decision

We also tried an unattended importer. It needed a predictable interface and an exit status. Smithy recommended keeping code for that job. In a separate review, a scheduled caller changed the recommendation for an inventory helper.

That was the behavior worth keeping. Smithy now looks for the guarantee a script provides. [Optimize](ablation.md) checks who depends on it and measures the costs separately.

## Try it on your own skill

```text wrap
Build a copy of my skill without its bundled helper. First tell me who depends on it. Compare the original and the copy on my everyday task and on a correction that changes the answer. Measure setup requirements and response time separately. Keep the original if the evidence is inconclusive.
```
