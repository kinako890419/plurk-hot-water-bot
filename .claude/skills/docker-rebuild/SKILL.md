---
name: docker-rebuild
description: Rebuild the bot's Docker image and (re)start the container in the background, then show its status and first logs.
disable-model-invocation: true
allowed-tools: Bash(docker compose:*), Bash(timeout 15 docker compose logs:*), Bash(test -f .env)
---

# docker-rebuild

Rebuild the image from the current code and restart the bot with `docker compose`.
The running bot is live: it posts, replies and likes on Plurk as the account in `.env`.

## Steps

1. Check `.env` exists (`test -f .env`). If it doesn't, stop and tell the user to create it from `.env.example`.

2. Rebuild and (re)start in the background. This replaces a running container with one built from the current code:

   ```bash
   docker compose up -d --build --remove-orphans
   ```

   If the build or start fails, show the error lines and stop.

3. Show the container status:

   ```bash
   docker compose ps
   ```

4. Show the first logs, waiting up to 15 seconds for startup output:

   ```bash
   timeout 15 docker compose logs -f --tail 30 hot-water-bot
   ```

   `timeout` ending the command (exit code 124) is expected, not a failure.

5. Report briefly:
   - whether the container is running, or exited/restarting (if so, show the error from the logs),
   - any `"level": "ERROR"` log lines,
   - how to follow logs (`docker compose logs -f hot-water-bot`) and stop the bot (`docker compose down`).
