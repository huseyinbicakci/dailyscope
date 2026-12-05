# Daily Scope

Daily Scope newsroom and human-approved Instagram content studio.

## Approval-first Instagram publishing

- RSS collection and editorial ranking run in the newsroom.
- Cloudflare Workers AI drafts a five-slide English carousel and caption from the selected source.
- Slides are rendered as 1080×1350 branded JPEGs and stored in the public Supabase `ds-social-media` bucket.
- Every new draft is saved as `PENDING_APPROVAL`.
- In the Streamlit Content Studio, the editor reviews the source, caption and five images.
- **“Onayla ve Instagram'da yayınla”** publishes the carousel through Meta Graph API. A successful post is saved as `PUBLISHED` with its Instagram permalink.
- Failed attempts are marked `PUBLICATION_FAILED`. The app does not automatically retry a publish call, to avoid duplicate posts.

## One-time setup

1. Run `supabase/content_queue_schema.sql` in Supabase SQL Editor if the queue has not been created yet.
2. Run `supabase/instagram_publish_migration.sql` in Supabase SQL Editor to add publishing statuses and permalink fields.
3. In Streamlit Community Cloud, deploy this repository with:
   - Repository: `huseyinbicakci/dailyscope`
   - Branch: `main`
   - Main file: `app.py`
4. In the deployed Streamlit app, open **Settings → Secrets** and add the following values. Never commit tokens to GitHub or paste them into chat:
   ```toml
   SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
   SUPABASE_KEY = "YOUR_SUPABASE_SERVICE_ROLE_KEY"
   CLOUDFLARE_API_TOKEN = "YOUR_CLOUDFLARE_TOKEN"
   CLOUDFLARE_ACCOUNT_ID = "YOUR_CLOUDFLARE_ACCOUNT_ID"
   INSTAGRAM_ACCESS_TOKEN = "YOUR_META_USER_ACCESS_TOKEN"
   INSTAGRAM_USER_ID = "17841411996389216"
   META_GRAPH_API_VERSION = "v25.0"
   ```
   The Meta token must belong to the Instagram professional account and include `instagram_basic` and `instagram_content_publish` permissions. Keep it server-side in Streamlit Secrets.
5. Open the deployed app → sidebar **İçerik Stüdyosu** → **Onay bekleyenler**. Review the source, all five slides and caption. Clicking **Onayla ve Instagram'da yayınla** sends the carousel to `@dailyscope.world`.

## Scheduled draft generation

The GitHub Actions workflow creates at most one new draft per run at 08:00, 13:00 and 18:00 Istanbul time. It never publishes; publication requires a person to click the approval button in the Streamlit app.

GitHub Actions secrets required for scheduled draft generation:
- `SUPABASE_URL`
- `SUPABASE_KEY`
- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`

## Safety

AI output is a draft, not a verified fact source. Check the linked original source and the carousel before approving. The Instagram publish action is performed only after an explicit human click.
