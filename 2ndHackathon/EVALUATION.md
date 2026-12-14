# Does the extract include the rule a support agent needs?

The main result is **39 → 42 of 48** fresh questions with the right section and required detail. Both versions found the right section 45 times. The improvement was in the sentences displayed. The test covers new phrasings of familiar policies. It cannot establish real customer accuracy.

## Why the earlier version scored 20/24

The [original questions](evaluation/holdout.json) include 24 answerable questions and six unrelated ones. For an answerable question we require a nonempty extract from the labeled section containing the labeled phrase, ignoring case. A warning still counts as an extract. This checks phrase coverage. A good answer in different words can fail, and a quote containing the phrase can still omit a condition.

| Question about | Earlier behavior | Evidence now included in Auto |
| --- | --- | --- |
| Last chance to edit a shipping address | Missing parcels scored 0.51196 and Changing an address scored 0.50697. The wrong passage won. | The warehouse prints the shipping label. |
| Card refund or store balance | The draft repeated the option “store balance” from the question. | The refund uses the original payment method. |
| Another copy of a business invoice | The extract selected checkout and download instructions. | Support can resend the invoice by email. |
| Several packages for one order | The draft suggested a loss. The extract omitted the reason for separate shipments. | Items can come from different warehouses. |

Three misses came from choosing the wrong sentence pair inside the right passage. In a three-sentence passage the middle sentence contributes to both pairs. Only the two outer sentences can change the winner. Small changes to a draft can therefore hide an important detail.

The new [ranking and extraction rules](ARCHITECTURE.md) use word overlap for close matches, a shorter question-focused prompt and a check for unsupported phrases copied from the question. These changes were tested together. We cannot attribute the full gain to any one of them.

## Testing the revision

The old set is now a regression test. A new set of [48 questions](evaluation/blind.json), two per section, and [12 questions lacking an answer](evaluation/absent.json) was written separately from the fictional handbooks. The revised engine was frozen at 32964f7 before examining these cases. We compared single requests in Auto against the earlier engine at 59ec71d. An independent rerun reproduced the main counts.

| Answerable questions | First section, before → after | Detail, before → after | Review warnings after |
| --- | ---: | ---: | ---: |
| Development | 24 → 24 / 24 | 24 → 24 / 24 | 11 |
| Former holdout, now regression | 23 → 24 / 24 | 20 → 24 / 24 | 10 |
| Fresh questions | 45 → 45 / 48 | 39 → 42 / 48 | 9 |

The fresh score rose from 81.25% to 87.50%. Four gains concerned cancellation timing, tent fabric, gift credit and expired points. One answer lost the instruction to use the original boot box. Six misses remain overall.

- The system declined a missed-pickup question.
- It selected other sections for rental return time and extensions.
- It omitted a requested detail about invoice email, boot packaging or when points appear.

There are 162 distinct normalized questions across all files. The documents are the same six fictional handbooks. Of the 48 new questions, 34 target sentences already tested. Five changed outcomes give limited evidence of a general improvement. A stronger test would use new policies and support agents grading complete decisions.

**Questions without an answer remain a risk.** On the 12 fresh examples both versions declined three, showed seven weak matches and returned two extracts without a weak-match warning. The handbooks never specify who pays boot return shipping or whether gift credit works in a physical store. On the earlier 18 missing-answer examples, ten were declined and eight showed warnings. Indirect questions found the right section in 9/12 cases. See [stress results](evaluation/stress.json).

## Standard metrics

The [24 basic cases](evaluation/cases.json) each have one relevant passage and one separately written reference. The [saved results](evaluation/results.json) exclude uploads.

| Measure | Before | After |
| --- | ---: | ---: |
| Precision@1 and recall@1 | 1.0000 | 1.0000 |
| Precision@3 | 0.3333 | 0.3333 |
| Recall@3 | 1.0000 | 1.0000 |
| Mean ROUGE-L F1, extract | 0.5315 | 0.5330 |
| Corpus BLEU, extract | 23.58 | 23.81 |
| Mean ROUGE-L F1, internal draft | 0.2484 | 0.2069 |
| Corpus BLEU, internal draft | 4.15 | 4.48 |
| Conditional reference perplexity | 6.29 | 7.15 |

With one labeled relevant passage, precision@3 can reach at most one third. Ranking uses the retrieved results before abstention. ROUGE-L uses stemming and BLEU uses SacreBLEU with effective order. Both measure overlap. Reference perplexity is the exponential of summed teacher-forced negative log likelihood divided by the reference token count including EOS, given the retrieval prompt. The new prompt worsened draft ROUGE-L and perplexity even as final phrase coverage improved. Perplexity evaluates the generator only.

The revised engine indexed the demo in 41 ms and took a median 15 ms per basic question on the test Mac with models loaded. Measurements exclude HTTP, rendering, cold start and reference scoring. Timings vary.

## Reproduction and sensitivity

Follow [README](README.md) to run the tests. The [comparison script](compare.py) checks labels and duplicates, reads [frozen baseline outputs](evaluation/baseline.json), runs the current engine and saves [paired outputs and batch results](evaluation/comparison.json). The primary metric follows the interactive single-query path. Batches of two in Auto scored 43/48, batches of four scored 42/48, and batches of two with fixed Top 3 scored 42/48. Quantized inference can change with batch composition. More context can also hurt. In the browser, “Can you email me another copy of my business invoice?” included the email rule in Auto and omitted it with Top 3.

The suite covers uploads, malformed documents, wrapped negation, source isolation, removal, concurrent use, model checksums, the four regressions and batch handling. The launcher was tested on macOS. Other platforms have setup instructions only.
