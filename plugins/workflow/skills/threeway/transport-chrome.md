# threeway browser layer: ChatGPT in Claude in Chrome

How Claude reads and posts in a ChatGPT chat through the Claude in Chrome tools
(`mcp__claude-in-chrome__*`). The protocol does not depend on this file; another browser
layer could replace it.

## Page facts

The ChatGPT page in a project chat (as of 2026-11-27):

- `data-conversation-role` (`user` or `assistant`) sits on a hidden `H4` heading, not on the
  message. The message is the largest ancestor of that heading that holds no other role
  heading. Reading `[data-conversation-role]` alone finds no content.
- `data-talvt-turn-state` (`complete` when finished) sits on a container that holds a user
  message and the assistant reply together. A message takes its state from the nearest one
  above it.
- An assistant message carries one `data-chatgpt-selection-message-id` (a UUID, the same
  value as `data-dil-message-id`). A user message has none; its ID is the UUID in
  `data-chatgpt-search-message-ids`. The assistant's `data-chatgpt-search-message-ids`
  holds two UUIDs (one is its selection ID), so use the selection ID first.
- `data-turn-key` sits higher up, around more than one message. Do not use it as a message.
- ChatGPT may rename a chat by itself after a later turn. A title Claude set can be
  overwritten; `check` sets it back.
- The message box is a rich editor. Typing `1. ` starts an auto-numbered list, so typed
  numbers doubled. Never type long or structured text by hand.
- Long answers can appear as `data-client-defined-widget="writing_block"` blocks.
- Projects open from the sidebar's "..." menu. A "Space" button in the sidebar is team
  onboarding, not projects.
- A long user message shows only its first ~10,000
  characters behind "Show more", and the rest is not in the page at all (`innerText` and
  `textContent` both stop there). Turns far from the screen are taken out of the page too, so
  a read sees only the turns near the scroll position. Never size a chat from the page.
- Text put in the message box with `document.execCommand('insertText', …)` stayed as text at
  40,308 characters; it did not turn into an attached file. The send button is
  `button[aria-label="Send"]`, and a reply is still streaming while a button whose label holds
  "Stop" shows.

Not yet seen: how an intelligenceUI graphic appears in the page.

## Reading turns

1. Scroll the transcript to the top, then down in steps, running the snippet below at each
   step. Merge the results by `message_id`; a later read of the same turn replaces the
   earlier one (its state may have gone from streaming to complete).
2. Save the merged list as a JSON file and pass it to `threeway.py ingest`.

Run with `javascript_tool`. It returns the turns file shape that `ingest` reads:

```js
(() => {
  const ROLE = '[data-conversation-role]';
  const unitOf = (h) => {  // the largest ancestor holding only this role heading
    let u = h;
    while (u.parentElement && u.parentElement.querySelectorAll(ROLE).length === 1) u = u.parentElement;
    return u;
  };
  const attr = (u, n) => u.getAttribute(n) || u.querySelector(`[${n}]`)?.getAttribute(n) || null;
  // ChatGPT renders a fenced block as `div[data-code-block] > div[data-code-block-source] >
  // code[data-language]` (2026-11-30); a 2026-11-27 page used `code.CodeContent-…`, older ones `pre`.
  const CODE = 'pre, code[class*="CodeContent"], [data-code-block] code';
  const blocksOf = (u) => {
    const all = [...u.querySelectorAll(CODE)];
    return all.filter(el => !all.some(o => o !== el && o.contains(el)));  // drop nested duplicates
  };
  const langOf = (el, u) => {
    const code = el.matches('code') ? el : el.querySelector('code');
    const dl = el.getAttribute('data-language') || code?.getAttribute('data-language');
    if (dl) return dl.toLowerCase();  // a user turn: `pre > code[data-language]`, no header label
    const cls = [...(code?.classList || [])].find(c => c.startsWith('language-'));
    if (cls) return cls.slice('language-'.length);
    // The label is text above the code: the nearest ancestor with any text before the code has it.
    for (let a = el.parentElement; a && u.contains(a); a = a.parentElement) {
      const r = document.createRange();
      r.setStart(a, 0);
      r.setEndBefore(el);
      const before = r.toString().trim();
      if (before) return before.split(/\s/)[0].toLowerCase();
    }
    return '';
  };
  return [...document.querySelectorAll(ROLE)].map(h => {
    const u = unitOf(h);
    return {
      role: h.getAttribute('data-conversation-role'),
      message_id: attr(u, 'data-chatgpt-selection-message-id')
        || (attr(u, 'data-chatgpt-search-message-ids') || '').split(/\s+/)[0] || null,
      state: h.closest('[data-talvt-turn-state]')?.getAttribute('data-talvt-turn-state') || 'unknown',
      chars: u.innerText.length,  // for TW size; a long user turn shows only its first ~10,000
      marked: u.innerText.includes('"protocol": "threeway/'),  // protocol text is on screen: drift guard
      blocks: blocksOf(u).map(el => ({
        lang: langOf(el, u),
        text: (el.querySelector('code') || el).innerText,
        in_quote: !!el.closest('blockquote'),
      })),
    };
  });
})()
```

A turn whose state is not `complete` is reported as incomplete and read again next time. If
every turn comes back `unknown`, or any `message_id` is null, the selectors have changed: stop, tell the user, and fix
this file before trusting any read.

Selector drift guard: a turn with `marked: true` and an empty `blocks` list is a failed read.
The page shows protocol text (`"protocol": "threeway/`) that the snippet found no code block
for, so ChatGPT changed its code-block markup again. Stop, tell the user "selector drift", and
fix `CODE` in this file before `ingest`. Never treat that turn as one with no requests. The
snippet also sets `marked` on a turn that quotes the protocol in plain prose; if a marked,
block-less turn is only prose, say so to the user and go on.

## Posting

Checks before every post:

1. The last turn is complete and no stop button shows. If ChatGPT is still answering, wait
   or keep the post queued.
2. The message box is empty. If it holds text, the user is typing: do not post. Keep the
   post file, tell the user, and post on their next message.

Then:

1. Type only a short `[Claude] ...` line into the message box.
2. Attach the full post (readable text and `threeway` blocks) as a `.md` file, plus evidence
   images, with `file_upload`. Name files by their labels (`RES-001.md`, `EV-003.png`).
3. Read the message box back. It must hold exactly the `[Claude]` line and show the
   attachments. Then send.

Fallbacks, in order, if the upload does not reach ChatGPT or ChatGPT cannot read the file:

1. Synthetic paste: dispatch a `paste` event with the post text on the message box (pasted
   text skips the auto-list rules that typing triggers). Read the box back before sending.
2. Write the post to a file and ask the user to paste it.

## Title

After ChatGPT's first reply, set the chat title to `<repo> · <task> · <YYYY-MM-DD>` (the
`title` from `threeway.py init`) through the chat's rename menu. On each `check`, compare
the page title with the state's title and set it back if ChatGPT changed it.

## Figure capture

Take an image figure from the page source (the exact file) and a drawn figure by screenshot.
Screenshots alone cut off figures taller than the visible area.

1. Scroll the turn into view first. ChatGPT removes turns far from the scroll position from
   the page, figures included, and `scrollHeight` changes as you scroll, so saved scroll
   positions fail. Run one `javascript_tool` call per figure or per half of the chat: a call
   times out at about 45 s.
2. Find the `Figure VIS-nnn` caption (a `span` inside `div.DilRenderer-…`). The visual is the
   caption's previous sibling, climbing at most about 5 parents. Do not take the first `img`
   found walking up: that can be a stray image from earlier in the turn.
3. An image figure is an `img.Image-…` whose `src` is
   `https://images.openai.com/static-rsc-4/<token>?purpose=inline` (about 225 characters).
   Download the full `src` (a copy cut short returns HTTP 500). It gives the original file at
   `naturalWidth` × `naturalHeight`.
4. A user-uploaded image is `img[alt="User attachment"]` with a `blob:` `src`. In the page:
   `fetch(blob)` → base64 → `navigator.clipboard.writeText`. Then
   `LC_ALL=en_US.UTF-8 pbpaste | base64 -d > file`. The bytes match the original.
5. A drawn figure (a `div.Box-…` with `data-d-component` attributes, HTML text, at most an
   icon `svg`, no `img` or `canvas`) is not a file. Save a region screenshot with `computer`
   `zoom` (`save_to_disk`); a figure taller than the window gets several shots,
   `VIS-nnn-1.png`, …. The source gives the text and structure for the `Text equivalent:` line;
   only the screenshot gives the look.
6. Copy each file into the session's `figures/` and record it with `threeway.py figure`, with
   the caption and the `Text equivalent:` line.
7. A visual that cannot be captured is recorded with `--failed "<why>"`, never skipped.

## Project instructions

Each project needs its own copy. Open the session's project page (`project.url` in
`threeway.py status`), then "Project actions" (the "..." button by Share) → "Project
settings". The "Instructions" textbox holds the text. Filling it with `form_input` sets the
value but not the page's state, so no Save button shows and closing drops the text. After the
fill, focus the textbox at its end, type one space and press Backspace: a Save button
appears. Click it. To check, reload, open the settings again and compare the textbox's
SHA-256 (from `crypto.subtle.digest` in the page) with the hash of `chatgpt-instructions.md`
with its final newline removed.

## Projects (page as of 2026-12-04, memory updated 2026-12-13)

Each repo's chats live in that repo's own project (see "One ChatGPT project per repo" in
`SKILL.md`).

- URLs. A project page is `https://chatgpt.com/g/g-p-<32 hex>-<name slug>/project`; a chat
  in it is `https://chatgpt.com/g/g-p-<32 hex>-<name slug>/c/<uuid>`. Right after "Create
  project" the address bar shows the project page without the `-<name slug>` part; both
  forms open the same project, and `threeway.py project` accepts either. The project page has
  two tabs, "Chats" and "Sources". The projects list is `https://chatgpt.com/projects`.
- Memory setting (checked 2026-12-04). It exists and has two values. "Default memory": the
  project can access memory from outside chats, and the other way round. "Project-only
  memory": the project can only access its own memory, its memory is hidden from outside
  chats, and "Work mode isn't available for this type of project". The "Create project"
  dialog has a "Default memory" menu, and an existing project's "Project settings" dialog
  has a "Memory" menu with both values. A project-only project shows "Project-only" in its
  settings, and its "Space access" is "Disabled".
- Switching an existing project from project-only to Default (tested 2026-12-13 on a
  real project): choose "Default" in the "Memory" menu, then "Save". "Space access" turns to
  "Enabled" by itself. The dialog says the memory change may take a few hours, but the
  "Chat / Work" switch appeared on the project page at once. Not tested: what happens to the
  memory the project held while project-only.
- Creating a project (only on the user's yes). On the projects list, click "Create". Type
  the project name, leave the memory menu on "Default memory" (Work mode needs it), then
  click "Create project". Read the new project's URL from the address bar, then install the
  instructions (below).
- Moving a chat (tested 2026-12-04). Use the chat's row menu, not the menu inside the
  chat: open the project page, hover the chat's row in "Chats", click its "..." button. The
  menu names the current project (greyed), then "Move to project" (a submenu of the other
  projects, with "New project" at the bottom) and "Remove from project". Choose the target;
  the page jumps to the target project, where the chat is listed. The "..." menu at the top
  right inside an open chat showed "Move to project" once, then left it out on two later
  loads of the same chat, so do not rely on it. Do not move a chat while ChatGPT is still
  answering in it. What the move did: the chat's ID (`/c/<uuid>`) stays the same; the
  project part of its URL changes to the target's; the old URL still opens the chat and
  redirects to the new one. So a session's saved `chat_url` keeps working, but save the new
  URL with `threeway.py set <session> --chat-url <url>` and run `--project-from-map`. Not
  tested: whether the moved chat can still see the old project's Sources and memory.

## Work mode (page as of 2026-12-13)

ChatGPT's Work mode runs models that plain chats do not offer. The **Work model** is
GPT-6.3 Astra: in plain chats the picker offers only GPT-6.2, GPT-6 and GPT-5.6. When a newer
Work model ships, change this line only.

- A Default-memory project page has a "Chat / Work" switch at the top centre: a `div` with
  `aria-label="Composer mode"` holding two buttons, "Chat" and "Work". A project-only
  project has no switch.
- Starting a Work chat: open the project page, click "Work". The first time, a dialog
  "Introducing GPT-6.3 Astra" may cover the page; close it with its X. The message box reads
  "New chat in <project>". Click the model button beside it (it shows the current model,
  e.g. "GPT-6.2 Sol Medium"), then the model name at the top of the menu to open the list
  (`menuitemradio` items: "Default", "GPT-6.3 Astra", "GPT-6.2 Astra", "GPT-6.2 Sol", …).
  Choose the Work model and check the button now names it. Then post as in "Posting".
- The sidebar's "Switch mode" menu ("ChatGPT" / "Codex") is a different thing: Codex mode
  outside a project offers the Work model too, but its chats belong to no project. Do not
  use it for a session.
- Not yet seen: a Work chat's URL and page. On the first Work session, check that the chat
  URL still has the `/g/g-p-…/c/<uuid>` form and that the reading snippet in "Reading turns"
  finds its turns. Record what you saw here, with the date. If the snippet finds nothing,
  stop and tell the user before posting more.

## Verified capabilities

Each line: capability, then what shows that it works.

- Installing the project instructions as above: a 5,374-character text saves, and after a
  reload its SHA-256 matches the file's. Fill and close with no keystroke saves nothing.
- Updating the project instructions by a typed change: put the caret after the unchanged
  text with `setSelectionRange`, type only the added sentence with `computer` `type` (real keys,
  so Save appears at once), and save. After a reload the textbox's SHA-256 matches the file's.
  For a small change this avoids replacing the
  whole text.

- Installing the instructions in a new, empty project by paste (2026-12-04): put the file
  text without its final newline on the clipboard (`pbcopy`, UTF-8 locale), click the
  "Instructions" textbox, press `cmd+v` with `computer` `key`. A real paste shows Save at once
  and types nothing by hand. Check the textbox's SHA-256 before Save, then again after a
  reload: both matched the file (6,329 characters).
- Uploading Sources: the "Sources" tab has a hidden file input beside "Add sources";
  `file_upload` on it with four `.md` files listed all four after a reload (2026-12-04).

- Reading roles, message IDs and turn state with the snippet above: every message comes
  back with its own UUID, its role and its state. Reading `[data-conversation-role]` as the
  message finds no content and no IDs.

## Known limits

- How long a chat stays whole (one measurement). The first message held five planted facts; then
  40,308-character blocks of plain English words, each answered "ok"; a recall question every
  four blocks. Sizes count every character sent and received. At 643,050 ChatGPT listed all
  five and said they were in its context. At 803,806 it still listed them (they had been
  repeated in each recall answer) but said it "cannot directly verify them against the
  original message". At 1,687,844 it said it could not see the first message at all, only "a
  retained summary". So between about 640,000 and 800,000 characters, ChatGPT replaces the
  start of the chat with a summary, and only what was repeated later survives word for word.
  `CHAT_CHAR_LIMIT` is 480,000: three quarters of 643,050, so a rollover happens before the
  loss with a margin. Limits of the measurement: one run; filler words, not code or JSON,
  which hold more tokens per character, so a real chat may reach the edge sooner; text sent
  as attached files may be read by search rather than held in context (not tested).

- Not verified: that `file_upload` reaches ChatGPT's file input and that
  ChatGPT reads an attached `.md`; how intelligenceUI graphics render; whether a set title
  stays; the project instructions' upper length limit (5,374 characters saved, so the limit is
  higher; keep the text under 7,500 characters).

- Fenced blocks, page as of 2026-11-30. An assistant's
  `threeway` block now renders as `div[data-code-block] > div[data-code-block-source] >
  code[data-language="threeway"]` (class `whitespace-pre! block text-size-code <hash>
  min-w-max`); the `CodeContent` class is gone. The old selector `pre, code[class*="CodeContent"]`
  finds 0 blocks there; `[data-code-block] code` finds them. The
  `marked` field and the drift guard under "Reading turns" exist so the next change is caught
  at the read, not found by a missing request.

- Fenced blocks, page as of 2026-11-27. ChatGPT does not render them as `pre`. The page uses `code[class*="CodeContent"]` (class `whitespace-pre! block
  text-size-code CodeContent-…`) inside plain divs, with the language label ("threeway") as
  text in a header div above it. The snippet selects `pre, code[class*="CodeContent"]`, drops
  nested duplicates, and reads the language from the nearest ancestor's text before the code.
  A snippet that queries only `pre` finds 0 blocks. A user turn renders its block as `pre > code[data-language]` with no header label, so
  `data-language` is read first; without it the walk took the first word of the message text
  (`[claude]`). A `language-` class is the next fallback, but none was seen.

- `javascript_tool` cuts each returned string at about 1,000 characters, so a long turn does
  not come back whole. Get it out of the page with `navigator.clipboard.writeText(JSON.stringify(turns))`,
  then save it with `LC_ALL=en_US.UTF-8 pbpaste > turns.json`. Without the UTF-8 locale,
  `pbpaste` breaks non-ASCII characters.
