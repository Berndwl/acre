# Affordance model, phase 2: first contact with a real application (4 November 2026)

Application: Redmine 6.0, official Docker image, on 127.0.0.1 only, with seeded demo data. The explorer
starts signed in with the image's default test account (set-up, not part of the test) and all requests
to other hosts are blocked. Reset restores a database snapshot. The SQLite database is the hidden state:
the explorer never reads it, the evaluator does. Model: `role_model_random_v11`, unchanged, never trained
on Redmine. "Administration", "Help" and "Sign out" are not followed.

There is no generated ground truth, so there is no recall figure on Redmine.

Run it: `python benchmarks/affordance/run_real_app.py` (from `/` only, 40 screens at most). Inspect it: preview
config `affordance-view`, page `/redmine/index.html` (rebuilt by each run, under `.cache/`).

## Redmine results

| Run | Screens | Trial runs | Capabilities | Writes replayed |
|---|---|---|---|---|
| Links only, from `/`, before the fixes (`redmine_baseline_links_only.json`) | 1 | 0 | 0 | 0 |
| 14 start pages given by hand, before the fixes | 23 | 65 | 2, both wrong | 0 |
| **From `/` only, final code, 33 min (`redmine_from_start_page.json`)** | 40 (the limit) | 181 | 5 | 1, verified |

The five capabilities: `issues.list`, `issues.get`, `issues.create`, and two meaningless reads, `redmine.list`
(on `/users/{id}`) and `redmine.get` (on `/projects/boreas`). So 3 of 5 are right, against 100% on synthetic apps.

`issues.create` takes `subject`, learned as required from Redmine's own message. The other 10 fields stay out of
the contract because their effect was not established. The replay reported success and the database agrees
(an issue was added, target 13). One replay is a sample of one.

Not recovered: updating issues, projects, versions, wiki, time entries, users. Wiki and versions did write to the
database but gave no capability: they have no list and detail with numeric ids. 3 clicks during the read-only crawl
changed the `watchers` table and were undone by the reset, so the sandbox is a hard requirement.

One earlier run on nearly the same code lost `issues.create` to a timing race (see below). Stability over repeated
runs was not measured.

## Snipe-IT: the second real application, not looked at beforehand (5 November 2026)

Snipe-IT v8.8.3, official Docker image, on 127.0.0.1 only, mail to a log, seeded with its own demo data. MariaDB is
the hidden state. The model code was frozen for both runs; only the test harness changed. "Settings" and "Admin" were
excluded before the first run.

| Run | Time | Page loads | Screens | Trial runs | Capabilities | Submissions that changed the database | Writes replayed |
|---|---|---|---|---|---|---|---|
| **From `/` only, no hints (`snipeit_unseen_first_run.json`)** | 106 min | 2,901 | 40 (the limit) | 160 | 2 reads, wrong | 3 of 231, no capability | 0 |
| 12 start pages given by hand, create screens included (`snipeit_hinted_start_pages.json`) | 64 min | 1,643 | 20 (the limit) | 171 | 2 reads, wrong | 0 of 258 | 0 |

The capabilities are `esnipe_it.list` and `.get` (first run), `dashboard.list` and `.get` (second run): named after
the logo or the dashboard, with the fields of an asset. None is usable as it stands. One crawl click changed
`custom_field_custom_fieldset` and was undone. No write was replayed, so this test says nothing about false successes.

Causes, from the screenshots:

1. **The page changes while the form is filled, and the coordinates no longer match.** Inline messages push fields
   down about 20 px. A dropdown left open swallows the next click, the next text goes to the page, and its spaces
   scroll about 94 px, so Save was clicked at y=194 while it stood at y=100. Messages under a field were not read as
   refusals, so no other value was tried and the button was discarded as a no-op. Synthetic apps and Redmine did not
   expose this.
2. **Actions without text.** Sidebar, toolbar and row actions are icons (`+`, pencil). OCR does not read them, and one
   toolbar became a single box. Without hints no create or edit screen was reached.
3. **Menus that open on click.** "Create New" was read, but a click opens a menu and does not navigate.
4. **Pictures taken while loading.** Tables were read during "Loading...", as "No matching records found".
5. **Budget spent on the wrong things.** Footer links, calendar buttons and numbers in tables were treated as form
   actions, and about four detail pages per type used up the screen limit.

Taken together: the phase 2 result does not carry over to this application. Whether it does after fixing these is
unknown, and fixing them on Snipe-IT would use up this application as an unseen test.

### After fixing causes 1 and 4 (work stopped here)

Causes 1 and 4 were fixed, so Snipe-IT no longer counts as unseen. Causes 2, 3 and 5 were not fixed. Work on this track
then stopped by decision, before all measurements had finished.

| Check | Code | Result |
|---|---|---|
| Snipe-IT, 12 start pages (`snipeit_fixed_hinted_start_pages.json`) | layout fix | 162 min with other runs alongside, 2,199 page loads, 20 screens, 198 trial runs, **0 capabilities**, 0 replays |
| Snipe-IT, from `/` | | stopped, no result |
| Redmine (`redmine_after_layout_fix.json`) | layout fix | same 5 capabilities, `issues.create` replay 1 of 1 verified |
| 20 synthetic apps (`../affordance_phase1/e2e_test20_pixel_v15.json`) | layout fix | **regression**: recall 79.7% to 78.2%, verified writes 142 to 137 of 202, 0 false successes; one create lost on each of 5 apps |
| The 5 apps of that regression | layout + focus fix | back to the v14 result, 0 false successes |

The regression came from pressing Tab after the last field: focus landed on the button, and the button was not found
when the screen was read again. Focus now returns to the field. **That focus fix is not measured on the other 15
synthetic apps, on Redmine or on Snipe-IT.** Its unit tests pass (13 of 13), but none covers the focus fix directly.

Run it: `python benchmarks/affordance/run_real_app.py --app snipeit`. Inspect the first run at
`/snipeit_unseen/index.html`, the hinted run at `/snipeit/index.html` (preview config `affordance-view`).

## What changed (all generic; nothing knows Redmine)

- What a click does decides what a text is, also for links read as plain text (`_probe`).
- An alert counts only when an action caused it. Every button is pressed once with the form filled in, to find out
  which button the form belongs to and to discard non-buttons.
- A refused field is tried in another shape (text, compact, omit, url, email, number, date).
- The screen is reloaded in its starting state before each click, since panels and session filters move things.

## Regressions and bugs these fixes caused

The first version of the fixes dropped synthetic recall from 79.7% to 63.9%. Causes found and fixed, the last two
partly on Redmine and in older behaviour:

1. "Did the button do anything?" required 0.2% of the screen to change. One status word is less, so status
   actions were discarded. It now ignores the fields themselves and accepts about one short word.
2. A success message on an unchanged URL was read as a refusal. A refusal now only adds text; nothing is replaced.
3. Site-chrome filtering counted plain text at the same place, so "Name" on a form was removed. Only fields count now.
4. A list needed two rows. One row now counts when the path says it is a list (`/suppliers` to `/suppliers/1`).
5. What a probe click did was remembered across screen types, so "Back" pointed to the wrong screen.
6. "Name" in the same place on many screens is read as navigation, even beside a field. Text right beside a field
   (or right above and aligned) is now its label.
7. Choosing an option can rebuild a form and lose typed text (a timing race). Choices are now made first; then the
   explorer waits for network quiet, reads the screen again and types.

## Synthetic apps, same 20 apps (`results/affordance_phase1/e2e_test20_pixel_v*.json`)

| | v11, before Redmine | v12, first fixes | **v14, final** |
|---|---|---|---|
| Recall (n=330) | 79.7% | 63.9% | **79.7%** (CI 75-84) |
| Precision | 100% (n=263) | 100% (n=211) | **100%** (n=263) |
| False successes | 0 of 134 | 0 of 94 | **0 of 143** |
| Verified executable, all writes (n=202) | 57.9% | 46.0% | **70.3%** (CI 64-76) |
| Effects exactly right | 63.4% | 67.4% | **77.2%** (n=145) |
| Side effect right | 96.6% | 100% | 100% |
| Reversibility | 91.0% | 97.9% | 95.9% |
| modern / dense / legacy | 100 / 78 / 73% | 96 / 59 / 56% | 100 / 77 / 75% |
| Median explore time per app | 89 s | 242 s | 177 s |
| Median page loads per app | 267 | 423 | 470 |

Recall is equal in total but not the same set: 8 creates were gained, 7 updates and 1 create were lost.
The lost updates were not looked at. Exploration costs about twice as much as before. Times were measured partly
with other runs alongside.

## Limits on these numbers

- **The test apps are no longer clean.** The causes above were diagnosed on those same seeds (as in phase 1c),
  against the rule stated in `run_phase0.py`. These figures are optimistic; fresh seeds are needed.
- **The Redmine fixes were tuned on Redmine.** The unseen application, Snipe-IT, gave no working write (above).
- **Not strictly pixels only:** the explorer reads the address, sees POST requests while probing and waits for
  network quiet. None of that exists on Citrix or a desktop application.
- `synth-10009` still finds nothing; it was not looked at. Redmine reached the 40-screen limit, so some was not visited.

Review dossier for adding to the project and going to market: `beoordeling.html` in this folder.
