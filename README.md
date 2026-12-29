# Since the Update

What popular desktop apps could newly see, share or hide after each update, in plain English.

**Read it here: https://mchoi95.github.io/since-the-update/**

Once a day, GitHub asks each company's own download server whether there's a new version of Claude Desktop, ChatGPT,
Slack, Discord or Zoom, for Mac and Windows. If there is, it reads the new version, compares it with the last one and
updates the site. Nobody has to do anything.

Every finding has one of two labels: **it could do this**, or **I can't tell**. Nothing here says an app *did*
something, because the apps are never run.

- [What was easy, what was hard, and what not to trust](EASY_VS_HARD.md)
- [The rules, the same for every company](rules/)
- [The harmless fake app used to test it](fake-app/ANSWERS.md)

This project was built by Claude, which is made by Anthropic. Anthropic also makes Claude Desktop, one of the apps checked.

## If you look after this

- **A note titled "The daily check needs attention"** usually means a company moved its download. GitHub should email it to
  the owner. The addresses are in `apps.json`.
- **To add an app**, copy an entry in `apps.json` and change the addresses. The rules don't need to change.
- **To run a check now**, open the Actions tab, choose "Daily check", then "Run workflow".
- **If you change the rules**, raise `RULES_VERSION` in `stu/facts.py`. The last version of each app is then read again
  with the new rules, so your change doesn't look like the app's change.

The apps' files are never stored here. Each download is deleted after it's read. The notes in `data/` are lists of
features, web addresses and file names.

Fonts: Atkinson Hyperlegible Next and Mono, by the Braille Institute, under the SIL Open Font License.
