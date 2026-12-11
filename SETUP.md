# 2027 Goals Workshop: setup and workshop-day steps

Phones only talk to Google (three Google Forms). Your computer shows the screens by reading a Google Sheet. Nothing runs on a server, so there is no network to match and no site to wake up.

Template sheet (do not run the setup on this one, make a copy first):
https://docs.google.com/spreadsheets/d/1soXmDIUbn7wAA1Su5QHwdMaZgueiaN8E8oFD7eDFVV8/edit

## Set up (about 10 minutes, do it once for the dry run and once for the real workshop)

1. Open the template sheet. Choose File > Make a copy. Name it, for example, "Goals Workshop DRY RUN". Use a fresh copy for the real workshop so no test answers are left.
2. In your copy choose Extensions > Apps Script. Delete the starter code, paste in everything from `Code.gs`, and click Save.
3. Go back to the sheet and reload the page. A **Workshop** menu appears at the top.
4. Choose **Workshop > 1. Set up idea and plan forms**. The first time, Google asks you to allow it. Click Continue, pick your account, click "Advanced", then "Go to (project name) (unsafe)", then Allow. This is your own script, so that warning is normal. Run the menu item again if it stopped at the permission screen.
5. Choose **Workshop > Let the display page read this sheet** and click Yes. This lets anyone with the sheet link view it (not edit it). The page needs it.
6. Open the display page (the GitHub Pages address). Paste the sheet link and click Connect. The page remembers it in that browser.

## Workshop day

| When | What you do |
|---|---|
| Breakout 1, Step 5 (scribes submit) | Display: **Home**. The idea-form QR is on screen. Scribes scan it and submit. Chips turn green as each department comes in. |
| After submissions, before the break | Look at the ideas (display: pick a department or "All ideas"). To fix wording, type over the cell in the **Ideas** tab of the sheet. |
| Before Share and score | Sheet: **Workshop > 2. Build scoring form from Ideas**. It takes a few seconds and locks the idea list. If it fails, see "If something goes wrong". |
| Share (each group presents) | Display: pick each department to show its ideas. |
| Everyone scores | Display: **Scoring screen**. Click **Start** for the timer. The QR opens the scoring form. The big number shows how many people have scored. |
| Scoring is done | Sheet: **Workshop > 3. Close scoring and freeze results**. Display: **Results**, then **Reveal next** five times. **Full ranking** shows all ideas. |
| Breakout 2 | Display: **e plan** or **i plan**. The plan-form QR is on the page. Scribes submit one answer per idea, plus one for requests and check-ins. The table fills in as they submit. |

Press **H** to hide the dark control bar on the projector.

## Good to know

- People type their first name and last initial on the scoring form. If someone submits twice, only the last one counts.
- A score is People average times Growth average (highest possible 25). If two ideas tie, the higher People average wins.
- The dashboard rows come from the **Results** tab. Do not type in it.
- All answers stay in the sheet. Export it any time with File > Download.
- If the page shows a red dot or "Cannot reach the sheet", check the computer's internet and that step 5 was done. The page keeps showing the last data it had.

## If something goes wrong

- **Scoring form did not build:** In the sheet's Ideas tab, copy the ideas. In Google Forms make a new form with two "Multiple choice grid" questions named exactly `People` and `Growth`, rows = ideas written as `1. idea text (Department)`, columns = 1, 3, 5, and a short-answer question first for the name. Link it to the sheet and rename the answers tab to **Score Responses**. Everything else works unchanged.
- **Forms limit:** Google Forms handles hundreds of responses at once. You do not need to do anything.
- **Start over:** make a new copy of the template.
