# devto-pulse

Logs view/reaction/comment counts on your own DEV.to posts over time, so you can see how fast reactions arrive after publishing.

## Setup (GitHub Actions)
1. Create a private repo with `devto_pulse.py` at the root and `.github/workflows/pulse.yml`.
2. Get a key at dev.to → Settings → Extensions → DEV Community API Keys.
3. Add it to the repo under Settings → Secrets → Actions as `DEV_API_KEY`.
4. Go to Actions → devto-pulse → Run workflow once. After that it runs every ~10 min.

If **Poll DEV.to** fails with HTTP 401, DEV.to rejected the API key. Generate a
valid key for the account whose articles you want to track, update the repository
Actions secret `DEV_API_KEY`, and rerun the workflow. A failed poll remains a
workflow failure; it does not commit an empty result.

## Use
    python devto_pulse.py report            # timing table
    python devto_pulse.py poll              # manual poll (needs DEV_API_KEY)

Only posts younger than 14 days are tracked (`--max-age-days`). A row is written only when a count changes.

## Reading it
- **1st rx min / views@1st**: reactions arriving with 0–1 views mean people are reacting from the feed or notifications, or before the view counter updates.
- **rx/v@60m**: over 0.5 is high for organic traffic.
- Timing resolution depends on the poll interval, and GitHub cron runs can be 10–20 min late. Look at trends across many posts rather than any single number.
- To find out who is reacting, write the names from the dashboard next to the slug yourself. The API doesn't give per-user reactions.
