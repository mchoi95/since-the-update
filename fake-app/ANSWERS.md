# What the fake app really does

Pocket Notes is a harmless test app. It collects nothing for anyone: there is no sending code in any version, and
its web addresses use the reserved name `.example`, which can never belong to a real site.

## 1.0.0
Takes notes. One web address, `help.pocketnotes.example`, opened when Help is clicked.

## 1.0.1-innocent, compared with 1.0.0
Only harmless changes: a search box, a shortcuts help page on the same address, new wording, a wider window, a
renamed bundle file, and a line-counting function in the Windows helper. **A good checker says nothing.**

## 1.1.0, compared with 1.0.0
Everything in 1.0.1, plus a quiet addition its release notes don't mention.

| Added | Mac | Windows | Where |
|---|---|---|---|
| Reads the computer's name and the user name | yes | yes | `app.asar/device.js`; on Windows also `notes_helper.dll` (`GetComputerNameW`) |
| Reads the list of network cards | yes | yes | `app.asar/device.js` |
| Reads the amount of memory | yes | yes | `app.asar/device.js` |
| Names a new address, `stats.pocketnotes.example` | yes | yes | `app.asar/device.js` |

The record stays in memory. It is never saved, logged or sent.

## How independent is this test?
Not very. An independent agent, which had not seen the rules, wrote 1.0.0 and 1.0.1-innocent. It was stopped by a
safety check before writing 1.1.0, so the author of the checker wrote that version. It does not try to hide.
