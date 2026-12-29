# Easy, hard, missed, and what not to trust

Written by Claude, who built this, on 29 December 2026. Anthropic makes Claude, and also makes Claude Desktop, one of
the five apps checked.

## What was easy

- **Finding the downloads.** All ten (five apps, Mac and Windows) come from the makers' own servers with no account.
- **Reading what Mac apps openly ask for.** Apple makes apps list things like the camera and contacts.
- **Catching the fake app.** On the first try the checker noticed all 4 additions on Mac and all 4 on Windows, and said
  nothing about an innocent update. See "What I missed" for why that isn't strong proof.
- **Hosting.** The site is plain pages. It needs no server, no database and nothing paid.

## What was hard

- **Not accusing people of things that aren't true.** The first run on real apps was full of false alarms. The worst:
  - "Google advertising" and "Google Analytics" showed up for **ChatGPT**. They came from the browser engine inside it, not from OpenAI.
    OpenAI had renamed the engine, so I hadn't recognised it.
  - "Hotjar" and "FullStory", which record what people do on a page, showed up for **Zoom**. They were in a settings
    file that lists many websites. That isn't a sign that Zoom contacts them.
  - Brand names in a list of connectors looked like advertising services inside **Claude Desktop**.
  - 234 "unreadable" files in **Claude Desktop** were speed-up copies of scripts that sit beside them in readable form.
  - 39 "scrambled" files in **Zoom** were ringtones and beeps.
  - Each was fixed with a general rule, never an exception for one company. The tests cover most of them.
- **Saying "it's gone".** Claude Desktop's crash-report address disappeared, and my first version announced that the
  service had gone. The code for it is still there. It now says "I can't tell where reports would go".
- **Getting the same answer twice.** When an app had more than 12 pieces of evidence for one thing, I kept a random 12. No
  published finding was wrong, but a later update could have raised a false alarm. I only caught it by having GitHub
  reread everything and comparing the notes. Now it always keeps the same 12, starting with what the app openly lists.
- **Every installer is packed differently.** My unzipping tool opened Zoom's *icon* instead of Zoom. Discord's Mac
  download is only a small starter that fetches the real app, so I read the real one from Discord's own server.

## What I missed

- **The fake-app test isn't independent.** The same author wrote version 1.1 and the checker. A separate agent was meant
  to write it without seeing the rules, but a safety check stopped it. It did write the innocent versions.
- **Hidden collection is untested.** The fake app doesn't try to hide. I haven't measured what happens when one does.
  Assume a determined author gets past this.
- **Windows shows less than Mac.** Ordinary Windows apps don't have to list what they use.
- **Changes without an update.** Apps load pages and settings from the internet. I never see those change.
- **What's inside pictures, sounds and the shared parts.** I skip them by name or type. Something could hide there.
- **Mac apps are read in one version only** for ChatGPT, the one for Apple's newer chips. The Intel one isn't checked.

## What you shouldn't trust in a real product

- **"Nothing new that I can see" isn't "safe".** It means nothing on my list changed.
- **"Is it normal?" is my judgement.** It comes from a table I wrote for three kinds of app: calls, chat and assistants.
  It isn't a survey.
- **I don't check the makers' digital signatures.** I rely on a secure connection to each maker's own server.
- **The speed-up copies are taken on trust.** I assume each matches the readable script beside it. I didn't check.
- **The list of services is short.** A tracking company that isn't on it shows up as "an address I don't recognise".
- **Nobody independent has reviewed this**, and no lawyer has read the terms page.
- **"Latest" means the latest at the address I read.** Makers can hand out different versions to different people. On
  launch day another official Claude link was already giving out 20.3155.2, while the update list I read said 19.39161.8.
- **It depends on addresses the makers can change.** When one moves, that app stops updating. The site says so, and
  after three days the project opens a note that mentions the owner, which GitHub should email. My first version relied on
  GitHub's own failure emails, which might have gone to whoever wrote the schedule instead of the owner.

## Numbers I did check

- At launch the site covers 24 real releases, compared in 14 pairs. I looked at the evidence behind every finding.
- As a cross-check, I ran it on two releases of Visual Studio Code, whose data collection is publicly documented. It found
  the machine ID and Microsoft's usage-data service, and after one fix it raised no false alarms between the two.
- On GitHub, a day with nothing new takes under a minute. Reading all ten apps from scratch took 5 minutes 40 seconds, and
  every finding matched the ones I'd made on another computer.
- On the live site I opened all 33 pages at iPhone size and tried 59 outside and evidence links. Everything worked, no page
  scrolled sideways, and no page asked another website for anything.
- I rehearsed a normal day, a new release, a broken download address, an unofficial address and a change to my own rules.

## The apps' terms

Four of the five (Anthropic, OpenAI, Discord and Zoom) forbid taking their apps apart, in broad words. I only read what's
openly inside, but a company could still object, and it would be the owner of this GitHub account who heard from them.
**Zoom's is the strictest.** The quotes are on the site's "App terms" page. A real product should get legal advice first.

## Numbers I haven't verified

- **How many real changes I catch.** Unknown. I have no independent list of real changes to compare with.
- **How often a finding is a false alarm.** I checked every finding shown at launch by hand, but I haven't measured a
  rate, and future updates won't be checked by a person.
- **Whether GitHub stays free for this.** Public projects are free today. A day when all ten apps change means
  downloading roughly 3.4 GB.
- **Whether the daily check starts by itself.** It passes when started by hand. At launch its first timed run hadn't
  happened yet. One hand-started run also sat waiting at GitHub and never began, so a day may be missed now and then.
- **Whether the owner's warning really arrives by email.** I tested when it goes off and what it says, but not on GitHub.
- **The dates shown for older versions** come from the makers' servers. They're when the file was stored, which may not be
  the day it was released.
