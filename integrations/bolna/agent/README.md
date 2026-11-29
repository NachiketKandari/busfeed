# Agent spec

`agent.json` and `prompt.md` are the committed source of truth for the Bolna
pilot agent. The scripts render them with values from the git-ignored `.env`.

## Rules

- Keep deployment values as `${API_PUBLIC_URL}`, `${AGENT_TOOL_TOKEN}` and
  `${BOLNA_WEBHOOK_TOKEN}`. Never write a real host, token, agent id or phone
  number into this folder.
- Edit `prompt.md` for voice behaviour. Edit `agent.json` for tools, voice,
  transcriber, model or webhook settings.
- Change these files first, commit, then run `python scripts/sync_bolna_agent.py
  apply` for supported fields.
- If the change is not supported by `update_agent`, create a new agent with
  `python scripts/create_pilot_agent.py`, or edit the live agent in Bolna and
  run `python scripts/sync_bolna_agent.py export` to bring the change back here.
- Run `python scripts/sync_bolna_agent.py check` before a live call. It compares
  the live agent with the repo and exits non-zero on drift.

## What is tracked

The spec tracks the fields that define behaviour: name, welcome, tasks, tool
schemas and URLs, LLM model and sampling, synthesizer, transcriber, webhook and
call controls. Bolna adds provider defaults to the live object; those are not
copied back, so the file stays reviewable.

`export` refuses to overwrite these files when the live agent's name differs from
`agent_name` in `agent.json`. Pass `--force` only when capturing a different agent
on purpose.
