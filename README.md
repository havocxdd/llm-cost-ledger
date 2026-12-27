# LLM Cost Ledger

Analyze LLM token usage and estimate provider-neutral costs from local JSONL with user-supplied prices.

**Status:** alpha · MIT license · self-contained CLI

[Quick demo](docs/demo.md) · [Report an issue](https://github.com/havocxdd/llm-cost-ledger/issues) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

![Terminal demonstration; text version available in docs/demo.md](docs/demo.svg)

## Install directly from GitHub

With Git and Python installed, try the latest source without cloning manually:

```bash
python -m pip install "git+https://github.com/havocxdd/llm-cost-ledger.git"
llm-cost-ledger --help
```

Prefer isolated CLI tools? If you already use pipx, run `pipx install "git+https://github.com/havocxdd/llm-cost-ledger.git"`.

The project is not being advertised as a published PyPI package. For the included example files, clone the repository instead:

```bash
git clone https://github.com/havocxdd/llm-cost-ledger.git
cd llm-cost-ledger
python -m pip install .
```

## Who this is for

- Compare known costs by project or model using exported usage records.
- Detect usage with missing price information before relying on a budget report.


A lightweight offline CLI for tracking and comparing LLM token usage across models, projects and dates. It uses rates you provide, avoiding hard-coded provider prices that become stale. No API keys, accounts, telemetry, or model calls.

## Install and run

Requires Python 3.10+.

```bash
python -m pip install .
llm-cost-ledger examples/usage.jsonl --rates examples/rates.json
llm-cost-ledger examples/usage.jsonl --rates examples/rates.json --group-by project --format json
llm-cost-ledger examples/usage.jsonl --rates examples/rates.json --from 2026-12-01 --to 2026-12-31 --format csv
```

Example output uses fictional pricing and usage:

```text
demo-model: 2 calls, 1020000 in, 210000 out, USD 3.120000 known cost
unpriced-demo: 1 calls, 2000 in, 1000 out, USD 0.000000 known cost
Known total: USD 3.120000 | unpriced records: 1
Unpriced models: unpriced-demo
```

## Data contract

Each JSONL record has a date (YYYY-MM-DD), model label, optional project, input_tokens, output_tokens, and optional cached_input_tokens. Token counts are nonnegative integers, and cached input is a subset of total input. See examples/usage.jsonl.

Supply rates in USD per million tokens in your own rates.json. Each model needs input and output, optionally cached_input. Missing cached_input uses input pricing. Example rates are fictional.

Cost = ((input - cached) × input rate + cached × cached-input rate + output × output rate) / 1,000,000.

Calculates with Decimal and rounds totals to six decimal places only for display. Unknown models are explicitly unpriced; known cost is a partial total, not zero-cost usage. Add --strict to return exit 1 if a rate is missing. Malformed inputs return exit 2.

## Limitations

Not a billing verifier: excludes subscriptions, discounts, taxes, tool calls, request fees, reasoning-specific rates, cache writes and other provider-specific billing unless represented by the supplied records. Import only data you are authorized to handle.

## Development

`python -m pip install -e .` then `python -m unittest discover -s tests -v`.

MIT license. Initial alpha. See CONTRIBUTING.md for ways to help.

## Related tools

- [agent-skill-lint](https://github.com/havocxdd/agent-skill-lint)
- [webhook-fixture-kit](https://github.com/havocxdd/webhook-fixture-kit)

[Find a beginner-friendly contribution](https://github.com/havocxdd/llm-cost-ledger/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) or share a real reproducible use case.
