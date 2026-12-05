# Daily Scope

Daily Scope newsroom and human-approved Instagram content studio.

## Approval-first publishing

- RSS collection and editorial ranking run in the newsroom.
- The Content Studio uses Cloudflare Workers AI to draft a five-slide English carousel and caption from the selected source.
- Slides are rendered as 1080×1350 branded JPEGs and stored in the Supabase `ds-social-media` bucket.
- Every new draft is saved as `PENDING_APPROVAL`.
- Only a person can move a draft to `APPROVED` or `REJECTED`.
- The approval-draft workflow runs at 08:00, 13:00 and 18:00 Istanbul time. It creates at most one new draft per run and never publishes.
- There is no supported Instagram publishing path that avoids both Meta's authorized publishing API and a third-party publishing provider. Browser-login automation is intentionally not used because it is fragile and may put the account at risk. Approved content is downloaded as a ZIP containing five slides and the caption, then posted manually by the account owner.

## One-time setup

1. In Supabase SQL Editor, run `supabase/content_queue_schema.sql`.
2. In the Streamlit app's Secrets, add `SUPABASE_URL`, `SUPABASE_KEY`, `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. Use the server-side Supabase service-role key only in trusted server environments; never expose it in a public client.
3. In GitHub repository Settings → Secrets and variables → Actions, add the same four secrets. The scheduled workflow uses them to collect RSS news, create one AI carousel draft per run, upload the slides to Supabase and add the draft to the approval queue.
4. Deploy `app.py` as the Streamlit app entry point and install `requirements.txt`.
5. Open **İçerik Stüdyosu** to review the pending draft, approve or reject it, and download the approved carousel ZIP for posting.

## Safety

- No Instagram access token is required.
- No Meta Graph API, Meta Business Suite, or Metricool connection is used by the content studio.
- The legacy direct-publish workflow was removed to prevent accidental publication.
- AI output is a draft, not a verified fact source. The source article must be checked before approval.
