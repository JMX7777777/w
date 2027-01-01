# W – your personal assistant for Windows

*W was called "Watson" until version 1.7. You give your assistant its own name during setup (suggested: Wendy) – the whole app then uses that name, including the wake word "Hey Wendy".*

*[Deutsche Version: README.de.md](README.de.md)*

W is a personal AI assistant that lives on your Windows computer – in the spirit of J.A.R.V.I.S. or K.I.T.T.
He listens, speaks, remembers things for you, can read your screen and – only with your permission – click and type for you.
You can also talk to him from your phone through a private, encrypted tunnel.

> **Status:** early version, built and tested on one Windows 11 ARM laptop. It works there every day, but it has not
> been tested on many other computers yet. Feedback is welcome.

## Screenshots

<p align="center"><img src="docs/chat-en.png" alt="W – conversation" width="820"></p>

| Live voice-to-text: your words appear while you speak | Conversation mode: just talk, like a phone call |
|---|---|
| <img src="docs/live-en.png" alt="Live voice-to-text"> | <img src="docs/gespraech-en.png" alt="Conversation mode"> |

<p align="center"><sub>Light and dark design · screenshots show demo data</sub><br><img src="docs/dark-en.png" alt="Dark design" width="560"></p>

## What W can do

- **Talk**: type or speak. Conversation mode works like a voice call – W listens all the time, answers with his voice and listens again. With the microphone button your words appear live in the input field while you speak. On the laptop W can use the built-in Windows speech recognition (fast and accurate); Whisper steps in if it fails.
- **Many languages**: W listens, answers and speaks in 36 languages. Menus are available in English and German.
- **Your own character**: name, form of address and basis – *Christian (the Bible as the standard)*, *without religion (the laws of your country as the standard)* or described in your own words.
- **Respects the law**: every W respects the laws of the country you live in. He says honestly that he does not know every law and refers you to official bodies or experts for sensitive matters.
- **Your ChatGPT plan (optional, new)**: if you have ChatGPT Plus or Pro, W can think with it – press "Continue with ChatGPT", allow it in the browser, done. This uses OpenAI's official "Sign in with ChatGPT" for open-source apps; no API key, W does not see your ChatGPT conversations. If your allowance runs out, W switches to the free brains by himself. *Tested against a simulated server; not yet tested with a real ChatGPT account – feedback welcome.*
- **Free AI brains**: W uses free models via [OpenRouter](https://openrouter.ai) by default. A "conductor" chooses the right brain for each question. Paid models only if you switch them on.
- **Memory**: conversations, a notepad of facts, a knowledge book and learned abilities – all stored locally. A small local model searches memory by *meaning* ("Am I married?" finds "The user has a wife"), and memory works in tiers: a small core always goes along, the large archive only in matching excerpts – so answers stay fast.
- **Team for research tasks**: for plans, comparisons, purchases, costs or legal questions W uses a team on a shared work board – a chief plans, a researcher (with real web sources, no Wikipedia) and a calculator work at the same time, a writer answers and a checker reviews the answer. If the sources are not enough, the researcher keeps searching and reads pages and YouTube videos itself – read-only, nothing is changed. Warnings (e.g. "costs are only estimates") are always shown. Takes about 2–4 minutes; can be switched off.
- **Fast local decisions**: small yes/no decisions (team or not, anything new to remember?) are made locally in milliseconds instead of asking an AI brain – this saves free requests.
- **Eyes and hands**: read the screen as text, open programs, click and type – with four trust levels and fixed limits (never passwords, banking or payments; sending, deleting and buying are always confirmed).
- **Tools**: plug in tools via the Model Context Protocol (MCP), optional automations with n8n. **New: even huge toolboxes** – from 40 tools on, the brain gets a catalogue (search, then use) instead of every description and still reaches all of them. Example: [REA](https://github.com/morluto/rea) (reverse engineering, 288 tools) takes about 1,300 instead of 500,000 characters per question. Searching starts nothing; before each use W asks as always and names the real tool. Find REA under Menu → Skills with the search word "morluto" – only for your own or authorised software.
- **Phone**: chat, voice and permission questions on your phone via Tailscale, protected by password and fingerprint (passkeys; when something like a new skill needs your fingerprint, the phone asks for it right there) – optionally with two-step sign-in (authenticator app or email code, plus backup codes). The input works like well-known chat apps: a dictation button (text appears in the field, you send it yourself), the conversation-mode button when the field is empty, the send arrow while typing. In conversation mode the phone recognises speech itself (on Android via Google, almost instant); otherwise Whisper on the laptop steps in. Under Menu → Settings → Appearance you choose *Like phone*, *Light* or *Dark* (remembered on that phone only). **Signs of life:** the top bar always shows whether W is working, working in the background, waiting for you or unreachable. While a background task runs, a card shows the team's real steps, a progress bar, a time estimate and a stop button. The chat shows real steps ("Searching the web …") instead of filler words, and if W only announces a task without starting it, the action check says so openly.
- **Dictation on your own laptop (new)**: speak on your phone, the text appears while you talk and you can edit it before sending. It is recognised on your laptop (Parakeet by NVIDIA, one 660 MB download under Settings → speech recognition), so your voice does not go to the internet. Words you correct the same way twice are remembered.
- **Video Studio**: trim and join clips, automatic subtitles (you can correct them first), music, logo and text, and the right format for 14 social channels – a human always presses "Post". Also on the phone. Includes an overview of AI video platforms (free and paid) for people who don't know what exists.
- **Learns like a human**: W forms his own views from what he has experienced and checked, and changes them openly when new evidence appears. Sources are checked critically – a majority is no proof, and Wikipedia is not used as a source. Always measured against the standard you chose.
- **Grows over time**: nightly reflection and self-study, self-test, checking new free models and careful self-repair (only with your OK).
- **Searches the web himself**: when W needs current or exact facts, he searches the internet in the middle of a conversation, really reads the best pages (no Wikipedia) and names his sources – clearly separating pages he read from mere search hits.
- **Action check**: W may only say "I have opened / sent / saved …" if it is really in his log. If not, he has to actually do it or correct himself – otherwise a visible warning appears under the answer. He also only offers what his tools can really do.
- **Heartbeat**: every 20 minutes W checks on his own – appointments, backup (makes it himself when due), disk space, AI brains reachable, automations (restarts n8n), stuck tasks, errors. Costs nothing (no AI brain). Important things he reports by himself; at night he stays quiet and tells you in the morning.
- **Opinion book**: W forms his own opinions with reasons, a measure of how sure he is and, where fitting, Bible passages – and may change his mind; every change stays visible with its reason.
- **Mistake book**: W writes down his mistakes (action check, 👎, your corrections) and turns the pattern behind them into a lesson at night. For similar questions he remembers earlier mistakes.
- **Contradiction check (new)**: at night W looks for entries in his knowledge book, notepad and opinion book that contradict each other, are duplicates or are outdated. He changes nothing – he only marks them. Knowledge and notepad findings appear in his diary with "Resolved" / "No contradiction", so *you* decide; his own opinions he rethinks himself. In answers he says honestly when an entry is disputed.
- **Saves tokens (new)**: W only sends the tool descriptions that fit the question (e.g. the n8n toolkit only when it is about automations) and can load more tool groups himself when needed. Old tool results and long old messages are shortened. Measured: a typical request went from about 34,000 to about 11,700 tokens – faster answers and fewer free-model limits.
- **Understands YouTube videos**: send W a YouTube link and he reads the spoken text (subtitles) with title and channel – free, no account. **New: long videos in full** – they arrive in parts and W reads all of them before answering (a three-hour podcast is about 5 parts). He says honestly that he only knows what is said, not the pictures.
- **Thinks along and has his own goals (new)**: mention an appointment or plan and W remembers it and asks once, on the day or afterwards, how it went. At night he works on his own learning goals that span several days, and tells you what he learned the first time you ask about the night.
- **Speaks while he writes (new)**: with your Claude Code as the brain, W speaks sentence by sentence instead of waiting for the whole answer. Every sentence passes the deed check first.
- **Skill brain (new)**: W keeps its skills (step-by-step guides) as notes in your Obsidian vault (`06_Skills`) – you can read, change or write them there. Your assistant decides herself what to learn, merges similar skills at night into one with the best of both and learns at most one new skill per night from the internet, written in her own words. Every skill is checked automatically: nothing that sends data, downloads, runs commands, touches passwords or tries to get around the safety rules. Nothing is deleted – old skills go to `06_Skills/_Archiv`.
- **Your Claude Code (optional, new)**: if Claude Code is installed on your PC and signed in with your own Claude subscription, W can think with it (Brains → "Your Claude Code"). W starts `claude -p` without any of Claude Code's own tools, so Claude Code cannot touch your PC – tools only run through W, and the privacy guard works as usual. An API key in the environment is removed, so nothing is ever billed to the paid API by accident. If your allowance runs out, another brain takes over. Everyone needs their own Claude Code and subscription; Anthropic's terms of use apply.
- **Self-improvement (new)**: every night W repairs and improves himself – at most 2 repairs and 1 improvement (from your workshop wishes or his own bug hunt). Your own Claude Code builds in a *copy* of the program, for repairs first with a test that proves the bug. It is only installed if all tests and checkers are green, two advisers (Claude, your ChatGPT plan or strong free models) say yes with your standard in mind, and the trial start works – otherwise the old version comes back automatically. You are only asked when it touches your protection (PIN, fingerprint, privacy guard, vault) or goes outside (money, publishing, deleting). In the morning W tells you what he improved; Menu → Improvements has an "Undo" button. W never uploads anything himself. Without Claude Code the old way stays (proposal, code council, senior reviewer, your OK).
- **Works while you don't need him (new)**: in quiet times W checks himself, including fixed everyday tasks, and looks for bugs in his own code. On suitable laptops a local brain (Qwen 4) can help – only on mains power and while nobody is using the laptop. So far tested on one Windows 11 ARM laptop only.
- **Health check (new)**: every night all tests and checkers (Pyflakes, JavaScript) run – free, no AI. Anything red goes to the error collector, as do stuck tasks and empty answers.
- **Faster when a free brain hangs (new)**: answers arrive piece by piece; if a free model shows no sign of life within 25 seconds, W switches to the next one at once and tells you. Reminders from the heartbeat come at most once a day and at most 3 times.
- **Nightly self-test (new)**: every night W quietly checks his 10 most important abilities – free brain, web search, YouTube, memory, database, phone page, phone tunnel, automations (n8n), voice (generated silently, never played) and backup. If something fails, the heartbeat tells you in the morning. Costs nothing and makes no sound.
- **Smarter maintenance (new)**: errors that happened before a file was last changed are no longer treated as new – so no repair proposals for problems that are already fixed.
- **Inventor time and programming school (new)**: at night W learns to program better, researches what people struggle with and comes up with ideas; program ideas are tried in a locked-down sandbox (Docker in WSL: no internet, no files from your computer). A weekly programming exam picks the free brains that program best. *Needs Docker in WSL – without it the test programs cannot run.*
- **Customer conversation (new)**: put your phone on the table and W takes notes on your laptop (Whisper; the audio never leaves the laptop). Afterwards you get goals, problems, wishes, figures, open questions and a ready-to-build brief. Every point needs a quote that W itself finds in the conversation – otherwise it is dropped. The recording survives dead zones and a page reload. Only your own Claude Code does the evaluation, never a free brain, and names, numbers and addresses are replaced first. *Only record when everyone has said yes.*
- **Code workshop (new)**: have programs built and changed from your phone – with Claude Code or for free with Hermes, switching any time. Work happens in a copy; it is applied only when you want it and three reviewers have looked at it, and "Undo" still works afterwards. Hermes runs in a sealed box without internet (needs Docker in WSL).
- **n8n without the cloud (new)**: n8n can run on your laptop only, without an account and without contacting the vendor. Describe in the code workshop what should happen automatically; W checks the workflow for typical mistakes (missing trigger, dead connections, wrong expressions, keys in the text) before importing it.
- **Local brain watch (new)**: every 14 days W looks for a really good local AI model for your laptop, verifies every piece of evidence himself and only reports when everything fits. Nothing is installed. Needs Claude Code and so far only runs on laptops with Snapdragon X Plus.
- **AI ranking (new)**: W regularly tests the free AIs itself – coding, reasoning, availability – and uses the result to decide whom to ask first.
- **Makes PowerPoint (new)**: turns a sermon, a topic or a lesson into an editable presentation – in one of three built-in designs or in the style of a PowerPoint you already have. The wording of Bible passages is inserted by the program, not by the AI.
- **Bible with facts instead of commentaries (new)**: the "Hintergrund" (background) button shows when, where and who, the meaning of names and historical evidence with its source. "Warum war das so?" (why was it like that?) looks up customs and circumstances online and only shows what can be found again in the source (needs Claude Code). Plus a full-screen reading mode.
- **Finances (new)**: read in the transaction file (CSV) or statements (PDF) of your DKB account and see spending, contracts, budgets, savings goals, upcoming debits and hints. Amazon and PayPal purchases get their real names from the files you download there. Everything is worked out on your computer without any AI, stored encrypted, and W only reads – he can never transfer money. Also reads PDF statements from Renault Bank direkt; sort bookings one by one, by purpose or by name, and delete all or part of the data.
- **Connect (new)**: connect Google Calendar, Gmail, Notion, Canva and others on one page, and have W enter appointments for you after asking.
- **Sign in your way (new)**: choose fingerprint or password for your phone in the settings. The password always remains as a way in.
- **Reads documents**: PDF, Word, Excel and PowerPoint.
- **Works when you don't need him (new)**: tasks run while W is idle. When you ask something, you come first.

## Installation

1. **Download** `W-Setup.exe` from the latest release:
   **[Releases → latest version](../../releases/latest)**
2. Start `W-Setup.exe`. Windows SmartScreen may say *"Windows protected your PC"* because the installer is
   not code-signed – click **More info → Run anyway**.
3. No administrator rights are needed. The setup assistant asks where you live, which language W should speak,
   your name and the basis W should have, shows a privacy note and then installs everything
   (usually a few minutes, with a time estimate). An internet connection is needed.
4. On first start W helps you to create a free OpenRouter key (about 2 minutes).

Requirements: Windows 10 or 11 (64-bit), about 3 GB free disk space, microphone and speakers for voice.

**Optional: Hermes and n8n.** In W open **Workflows → “Set up Hermes and n8n”** and press the button. W then sets up a small Linux inside Windows (WSL with Ubuntu 24.04 and Docker) and downloads both. This needs about 15 GB of space; Windows may ask for permission once and a restart may be needed – afterwards W continues by itself.

**Coming from an older version?** Just install `W-Setup.exe` over it – conversations, memory and keys are kept. The assistant asks for name and basis again.

*Build it yourself:* run `installer\bauen.ps1` in PowerShell – it creates `installer\Ausgabe\W-Setup.exe`.

## Privacy

- **Stays on your computer:** conversations, memory, settings, recordings, voices. Keys are stored encrypted in the Windows Credential Manager.
- **Goes to the internet:** the questions you ask W are sent to OpenRouter and the AI models it routes to, so that W can think. Do not share passwords or very private data in conversations.
- **Downloaded once:** the speech models (Whisper, Kokoro) and the small meaning model (multilingual-e5-small) are downloaded once from Hugging Face on first use, then run on your computer.
- **Customer conversations and Hermes:** only the text with placeholders goes to your Claude. Hermes sends parts of the project to free AI models whose providers may partly use them for training – use Claude for private things.
- **Finances:** amounts and transactions never go to an AI, not into the chat history and not into the log. The files you read in are not kept.
- Texts on web pages or the screen are never treated as commands – only you give W tasks.
- **Privacy guard (new):** before anything goes to the internet, W replaces personal details – names, e-mail, phone, IBAN, card numbers, addresses, birth dates, ID numbers, licence plates, IP addresses – with placeholders such as `[PERSON_1]`. The real values are put back into the answer on your computer. This runs fully offline (fixed rules plus a small name model, ~180 MB, downloaded once from Hugging Face). Under every answer a 🛡️ line shows what was protected; for documents W shows a preview first. In tests: names 96 %, other details 100 %. **The guard is thorough but not perfect and no legal guarantee** – still check very sensitive documents yourself. Switch it on or off under Settings → Privacy guard (the guard's on-screen texts are German for now).

## Honest limits

- The free AI models are sometimes slow or overloaded; W then automatically tries another one.
- Whisper (the speech-recognition fallback) takes a few seconds on a normal laptop CPU and is less accurate than the built-in recognition of Windows or the phone.
- W can make mistakes. Check important things yourself.

## License

W is free software under the **GNU General Public License v3.0** – see [LICENSE](LICENSE).
Third-party components and their licenses: see [THIRD_PARTY.md](THIRD_PARTY.md).
