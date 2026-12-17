# Reviewer notes for the OpenAI portal

Diego pastes the text below into the portal's reviewer notes field. OpenAI rejects reviewer instructions inside the ZIP, so these notes are not part of the package. The reviewer account (login and password) is also entered in the dashboard, never here.

---

RealtyPad is a workspace for real estate investors. Every tool works only inside the signed-in user's own RealtyPad workspace, with that account's access. The one shared area is the contact directory: a user can choose to publish one of their own contacts to it with contact_share in promote mode, and nothing is published unless the user asks for it.

Listing data sources. RealtyPad does not hold its own listing feed. The listing search and listing detail tools (utility_listing_search and utility_listing_get) read public listing portals through Apify, a web data service, and keep the results in a shared cache. The deal_import tool then copies listings the user picks into that user's workspace. The property, comparable and material cost lookups read public sources in the same way.

Tools that delete, publish, share or send:
- Delete: deal_delete, deal_item_delete, contact_delete, contact_merge.
- Publish or share: contact_share (promote mode), buybox_share.
- Send: buybox_message_create. (comment_create writes an internal note in the user's own workspace and sends nothing.)
No tool pays anyone or moves money. The package has no checkout, subscription or purchase flow.

Sign-in is OAuth with dynamic client registration on app.realtypad.ai. Reviewer account details are entered in the dashboard.
