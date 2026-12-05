# Daily Scope

Daily Scope newsroom and human-approved Instagram content studio.

## Approval-first publishing

- RSS collection and editorial ranking run in the newsroom.
- The Content Studio uses Cloudflare Workers AI to draft a five-slide English carousel and caption from the selected source.
- Slides are rendered as 1080×1350 branded JPEGs and stored in the Supabase `ds-social-media` bucket.
- Every new draft is saved as `PENDING_APPROVAL`.
- Only a person can move a draft to `APPROVED` or `REJECTED`.
- There is no scheduled or automatic Instagram publishing in this version. Approved content can be downloaded as a ZIP containing five slides and the caption, then posted manually by the account owner.

## One-time setup

1. In Supabase SQL Editor, run `supabase/content_queue_schema.sql`.
2. In the Streamlit app's Secrets, add:
   - `SUPABASE_URL`
   - `SUPABASE_KEY` (use the server-side service-role key; never expose it in a public client)
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
3. Deploy the repository's `app.py` as the Streamlit app entry point. Install dependencies from `requirements.txt`.
4. Open **İçerik Stüdyosu**, choose a source story, and generate a draft. Review every slide and caption before approving.

## Safety

- No Instagram access token is required.
- No Meta Graph API, Meta Business Suite, or Metricool connection is used by the content studio.
- The legacy direct-publish workflow was removed to prevent accidental publication.
- AI output is a draft, not a verified fact source. The source article must be checked before approval.
