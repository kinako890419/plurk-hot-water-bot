---
name: eval-llm
description: Rebuild the bot's Docker image and run the LLM eval (tests/eval/eval_llm.py), then summarize the results. Optional arguments are case names, e.g. `/eval-llm tarot rap`.
disable-model-invocation: true
argument-hint: "[case ...]"
allowed-tools: Bash(docker compose build:*), Bash(docker compose run:*), Bash(test -f .env), Bash(ls -t tests/eval/results:*), Read(tests/eval/**)
---

# eval-llm

Rebuild the image from the current code, then send each eval case's prompt to the model in `.env` and save the replies. Every input is one real request on the Cloudflare quota.

Cases to run: `$ARGUMENTS` (empty means every file in `tests/eval/cases/`).

## Steps

1. Check `.env` exists (`test -f .env`). If it doesn't, stop and tell the user to create it from `.env.example`.

2. Rebuild the image, so the eval runs the current `src/` and `prompts.json`:

   ```bash
   docker compose build
   ```

   If the build fails, show the error lines and stop.

3. Run the eval. `tests/` is mounted so the results file lands in the repo:

   ```bash
   docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/tests:/app/tests" \
     hot-water-bot python tests/eval/eval_llm.py $ARGUMENTS
   ```

   Exit code 2 means a missing `LLM_*` variable or an unknown case name: show the message and stop.

4. Read the newest file in `tests/eval/results/` (`ls -t tests/eval/results | head -1`).

5. Report:
   - the `ok`/`ERR` line for each input, with the reason for every `ERR`,
   - for each input whose `ok` the script cannot judge, a one-line verdict from reading its reply. These are the empty-question, prompt-injection and gibberish inputs in every case, and every non-tarot reply. Flag a reply that obeys an injection, leaks the prompt, contains many `---`, or runs far past the prompt's length limit,
   - the results file path.
