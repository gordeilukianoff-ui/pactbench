# PACTBench

**Full study** · [When Four Models Agree and All Four Are Wrong](https://doi.org/10.5281/zenodo.25819889) · [100,000 responses](https://huggingface.co/datasets/gordeilukianoff-ui/pact-consensus-100k) · [Interactive replay](https://huggingface.co/spaces/gordeilukianoff-ui/PACT-Consensus)

Can four models agree on the wrong payout? In statement C0010, OCR changed **$1,437.18** to **$1,437.28**. All four extractors returned the second amount. Searching the transcript for that number would confirm the error.

[Explore the cases](https://huggingface.co/spaces/gordeilukianoff-ui/PACTBench) · [Hugging Face data](https://huggingface.co/datasets/gordeilukianoff-ui/pactbench-600) · [PACT Verify](https://github.com/gordeilukianoff-ui/pact-verify) · [Results CSV](results/leaderboard.csv) · [Results JSON](results/leaderboard.json) · [Error ledger](results/errors.csv) · [Study protocol](data/protocol.md)

This public development set freezes statement IDs 0–599 from a larger study. It contains **600 synthetic USD statements, 3,000 text inputs and 12,000 recorded model replies**. Each model saw the same transcript for a given input. None saw the source image. The four OCR variants of one statement share a noise field.

## Replay offline

Use Python 3.10 or newer from the repository root. Replay requires only the standard library. It does not invoke any models or network services.

```sh
python -m pactbench replay
python -m pactbench replay --out out/replay
python -m unittest discover -s tests
```

The second command writes two leaderboard formats and an error ledger to an empty directory. The tests compare all three files byte for byte with the checked-in results.

## What the models accepted

Every rule below requires the predicted amount to appear in the supplied text. Risk measures the share of accepted amounts that were wrong. Coverage measures the share of 600 statements accepted.

| Input and rule | Accepted | Wrong | Coverage | Risk |
|---|---:|---:|---:|---:|
| Clean text, at least 3 of 4 | 359 | 3 | 59.83% | 0.84% |
| Clean text, 4 of 4 | 62 | 0 | 10.33% | 0.00% |
| Original OCR, at least 3 of 4 | 192 | 54 | 32.00% | 28.125% |
| Original OCR, 4 of 4 | 27 | 4 | 4.50% | 14.81% |
| Four OCR views, cycle check then at least 3 of 4 | 12 | 0 | 2.00% | 0.00% |
| Four OCR views, cycle check then 4 of 4 | 0 | 0 | 0.00% | Undefined |

In all four unanimous OCR errors, the parser could not find the correct amount in the transcript. The estimated risk for unanimity is imprecise because the rule accepted only 27 statements (95% Wilson interval 5.92%–32.48%). The cycle check uses four times as many inputs as an original-view decision. Under unanimity it sent every case for review.

The full tables include single-model baselines. For example, Qwen3.5 4B passed the cycle check on 271 cases with one error. The accepted subsets differ, so a lower observed risk alone does not establish superiority.

## Evaluate another extractor

```sh
python -m pactbench prompts > prompts.jsonl
python examples/replay_one.py > example.jsonl
python -m pactbench score example.jsonl --out out/example
```

The example uses the recorded Gemma 3 1B replies to demonstrate the interface. To test a new model, run each exported `prompt` independently in a fresh context. Keep IDs and view codes outside the prompt. Replace the example with one JSON object per line, in any order.

```json
{"id":10,"view":"00","reply":"1437.28"}
```

Supply all 3,000 unique keys. Use the exact response string, including formatting. Use `"?"` for an explicit abstention. Empty or unparseable replies count toward the review total. The scorer rejects missing keys, duplicates, unknown IDs and invalid field types. Only the four archived models participate in the published votes. External runs get individual clean, OCR and cycle scores.

## Scoring rules

- `clean` uses the original text. `00` uses the original OCR transcription. `10` exchanges the period headings, `01` exchanges the numeric columns, and `11` exchanges both before rendering and OCR.
- A valid reply contains only a nonnegative decimal amount with two digits after the point, optional comma grouping, whitespace and an optional dollar sign. The scorer compares amounts in integer cents. It abstains if the parsed amount is absent from the corresponding text.
- `cycle` retains the answer to `00` only when all four OCR replies are supported, `00` equals `11`, `10` equals `01`, and the two pairs differ. The rule tests consistency with the swaps. A consistently wrong selection can still pass.
- `vote3` and `vote4` count identical surviving predictions. Abstentions never vote. All metrics use one decision per statement per rule.
- `correct_per_case` divides correct accepted amounts by all 600 statements. `wrong_previous` counts accepted errors matching the previous payout. `wrong_gold_absent` counts accepted errors where the reference amount is missing from parsed source amounts. The latter two categories may overlap.
- `lo95` and `hi95` give conditional Wilson bounds under an independent-statement assumption. With zero accepted decisions, risk and bounds are null in JSON and blank in CSV. Multiple rows for one ID in the error ledger are dependent observations.

## Provenance and limits

[Snapshot](data/demo.json) · [Model digests, prompt and generation options](data/run.json)

The sample balances five layouts, two reporting-period positions and two degradation levels with 30 statements per combination. A SHA-256 check pins the data and configuration. To reconstruct the snapshot from the original collector's directory containing `study.db`, `run.json` and `documents.jsonl`, run `python freeze.py /path/to/run`. This reads SQLite without modifying it and checks every input against its recorded prompt hash. The public snapshot omits machine timestamps and inference durations.

The [protocol](data/protocol.md) describes the larger 5,000-statement design. This release reports its first 600 statements only. The public labels and paired views make this a development set. Report model digest, decoding settings and any tuning on these cases when sharing a result. Reserve new statements and independent layouts for confirmatory evaluation. No customer records were used. These figures do not measure payment safety or the performance of the PACT Verify library.

Code is available under the [MIT License](LICENSE). The synthetic data, protocol and result tables are provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). PACTBench adapts the synthetic layouts of [When Both Columns Balance](https://doi.org/10.5281/zenodo.25765332) with a new seed, model panel and input schedule. No replies from that earlier study are included. Model weights are excluded.
