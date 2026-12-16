# AGENTS.md

A Plurk bot (多喝熱水2.0, `@hotwaterbot`) that answers friends' new plurks with fixed keyword replies or LLM replies. User-facing behaviour is described in `README.md` (Traditional Chinese).

## Commands

- Unit tests: `.venv/bin/pytest`. One test: `pytest tests/unit/service/test_respond_plurk.py::TestRespondPost::test_anonymous_plurk_gets_no_reply`. One YAML case by its `id`: `pytest -k tag-first-command-wins`.
- Lint: `pre-commit run --all-files` (ruff with docstring rules only, Google style).
- CI (`.github/workflows/ci.yml`) also runs `pip check`, `docker build`, and an import check inside the image: `docker run --rm bot python -c "import src.main"`.
- Live commands, each acting on real accounts:
  - `docker compose up -d --build` runs the bot, which posts, replies and likes on Plurk as the account in `.env` (`/docker-rebuild` skill).
  - `tests/eval/eval_llm.py` sends every eval case to the LLM; each input is one request on the Cloudflare daily quota (`/eval-llm` skill, command in `README.md`). Results go to the gitignored `tests/eval/results/`.
  - `tests/plurk/check_connection.py` makes one read-only Plurk call with the `.env` credentials.

## Architecture

```
src/
├── main.py                     # reply thread: long-polls Plurk's comet channel; handle_new_messages replies to each batch, then
│                               # randomly likes it. It is the channel's only reader: a second one takes plurks from it.
│                               # + APScheduler (Asia/Taipei): daily post 18:00, accept friends every 1 min
├── api/
│   ├── plurk_api.py            # PlurkUtils, a wrapper around plurk_oauth
│   ├── llm_api.py              # OpenAI-compatible client for Cloudflare Workers AI (Gemma)
│   └── gemini_api.py           # unused
├── service/
│   ├── respond_plurk.py        # one plurk: skip anonymous (owner 99999) and non-friends → parse_command → LLM reply,
│   │                           # else keyword reply or the 10% random reply; every reply logs one "Replied to plurk".
│   │                           # new_plurk messages, plus mentions read from alerts on update_notification (see below)
│   ├── gen_content/
│   │   ├── llm_gen.py          # prompts from prompts.json; a cut-off reply or one over REPLY_MAX_CHARS is dropped and the
│   │   │                       # bot posts LLM_ERROR_MSG; an empty question gets handle_empty_reply with no LLM call
│   │   └── tarot.py            # JSON reply (TAROT_RESPONSE_FORMAT) → 4 posts of at most POST_LIMIT chars
│   └── post/                   # the scheduled jobs (scheduled.py) and random likes (bot_actions.py, called from main.py)
└── utils/logging_config.py     # JSON logs on stdout; on the VM the gcplogs driver ships them to Cloud Logging
prompts.json                    # LLM prompts and fixed replies
tests/
├── unit/                       # pytest, mirrors src/; parse_command's trigger rules are cases/parse_command.yaml
├── eval/                       # live LLM eval: cases/*.json in, results/ out (gitignored)
└── plurk/check_connection.py   # live, read-only Plurk call
infra/terraform/                # GCP VM, Artifact Registry, Secret Manager (holds .env), GitHub OIDC; own README
.github/workflows/              # ci.yml, deploy.yml
```

- One command, four names: the `!要不要` command is style `random_post` in code and `decision` in `prompts.json` and in the eval cases.
- `plurk_oauth`'s `callAPI` returns `None` on an HTTP error and raises nothing; the reason is in `plurk.error()`. Check the result of every call.
- A plurk that tags the bot never arrives as `new_plurk`, which Plurk's API docs don't mention. The comet channel sends only an `update_notification`, and Plurk adds a `mentioned` alert (`response_id` null when the tag is in the plurk itself, not in a response). `PlurkUtils.get_new_mentions` reads those alerts and keeps one cursor, the `posted` time of the newest alert handled. Tested on 2026-12-16:
  - A new alert is in `/APP/Alerts/getActive` first and moves to `getHistory` later, so read both.
  - `/APP/Polling/getPlurks` and `getPlurks`/`getUnreadPlurks` with `filter=mentioned` miss tagged plurks; the plain `/APP/Timeline/getPlurks` has them.
  - The alert of a deleted plurk drops out of the history some time after the deletion.
  - Polling `offset` is UTC, `limit` is capped at 50.
- Unit tests need the `__init__.py` files in `tests/` and `tests/unit/`: the `oauth2` dependency installs its own top-level `tests` package, which shadows ours without them.
- Deploy: a push to `master` touching `src/`, the prompt files, `requirements.txt` or the `Dockerfile` runs `deploy.yml`, which pushes the image to Artifact Registry and runs `/opt/hot-water-bot/deploy.sh` on the VM over IAP SSH; the VM reads `.env` from Secret Manager. GitHub OIDC is accepted only for runs on `master`.
- The image holds only `src/`, `prompts.json` and `tarot_zhtw.json`; `tests/` is not in it. Docker uses Python 3.15, CI uses 3.12.

## Debugging a post the bot didn't answer

The bot logs only replies, so no log line means the plurk was dropped before a reply: never received, not a friend, or no command and no random reply. Times in the logs are UTC, and the owner posts in UTC+8.

1. Search the VM logs: `gcloud logging read 'logName="projects/plurkbot/logs/gcplogs-docker-driver" AND jsonPayload.message:"<text from the post>"' --project plurkbot --freshness=1d`.
2. Fetch the plurk with a read-only call (`/APP/Timeline/getPlurk`, credentials from `.env`) for `content_raw`, `qualifier`, `plurk_type`, `mentioned` and `responded` (whether the bot replied), and run `parse_command` on that text locally.
3. If the code handles that plurk, check what the comet channel delivers. It must have one reader, so stop the VM first: `gcloud compute instances stop hot-water-bot --project plurkbot --zone us-central1-a`. Add temporary logging of each comet message's `type` in `respond_post`, start the bot with `/docker-rebuild`, follow `docker compose logs -f hot-water-bot`, and have the owner post again.
4. Afterwards remove the temporary logging, run `docker compose down`, and start the VM: `gcloud compute instances start hot-water-bot --project plurkbot --zone us-central1-a`.

## Known issues

Unfixed on purpose: the owner will deal with them later. Leave them as they are unless a task names one, and delete an entry once it is fixed.

### user input

How the bot handles a friend's post.

1. **All spaces are removed.** `content.replace(' ', '')` runs before every LLM command. That is fine for Chinese, but English questions run together (`willitrain`). Full-width spaces (`　`) are kept.
