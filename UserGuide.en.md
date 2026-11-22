# Memex · User Guide (English, v0.9.57)

[简体中文](UserGuide.zh-CN.md) | **English** | [Español](UserGuide.es.md) · [Português](UserGuide.pt.md) · [हिन्दी](UserGuide.hi.md)

A **local-first** search tool for Windows: it searches **file names** and **document text** together. No account needed. Indexing, parsing and OCR all run on your machine; the only network calls are update checks, sanitized error reports, and translation you explicitly trigger.

## Install

Run `Memex-Setup-vX.Y.Z.exe` (about 93 MB). Installed size is about 255 MB.

- Choose the install folder (default `%LOCALAPPDATA%\Memex\App`).
- Choose the **app language** (简体中文 / English / Español / Português / हिन्दी).
- No administrator rights required. A desktop shortcut is created.

There is no code signature, so Windows SmartScreen may show “Windows protected your PC”. Click **More info → Run anyway**. This is expected, not malware.

## First start

It starts indexing Desktop / Documents / Downloads first, then continues in the background. **File-name search is available within seconds**; document text fills in as it is read. Closing the window only hides it to the tray; quit from the tray menu.

To choose your own folders: **Settings → Index scope → Add folder**, then **Update current scope**.

## Searching

Type a file name, a folder name, or a word from inside a document. Results appear as you type (about 0.18 s after you stop).

| You type | You get |
|---|---|
| `微信` | files/folders with that name, plus documents containing it |
| `ext:pdf 合同` | only PDFs |
| `size:>10m` | files over 10 MB (`1k-2m` also works) |
| `dm:7d` | modified in the last 7 days (`2w`, `1m`) |
| `-草稿` | exclude anything whose path contains this |
| `projects/` | only this folder (trailing slash) |
| `content:发票` | document text only, ignore names |

Multiple words are combined with AND and treated as literal phrases. Pinyin initials work for Chinese names: `wx` finds 微信.

## Keyboard

| Key | Action |
|---|---|
| double `Ctrl` | summon the mini search window from anywhere |
| `↑` `↓` | select |
| `Enter` | open |
| `Ctrl+Enter` | reveal in folder |
| `Ctrl+1` … `Ctrl+9` | open result #N |
| `Ctrl+S` | cycle sort (relevance / newest / oldest / largest / name) |
| `Ctrl+F` | focus the search box |
| `Esc` | clear search / close panel |

## Tray and settings

- **Tray**: Detailed search · Mini search · Settings · About · Help · Feedback · Quit.
- **Settings**: startup, double-Ctrl hotkey, theme, language, index scope, maintenance (update, rebuild names, self-check), advanced tools.
- Closing the window only hides it; the program keeps running in the tray.

## Advanced tools

These live under **Settings → Advanced** or **More settings**; daily search works without them.

- **Index libraries (multiple databases)**: several independent indexes, each with its own database and scope. Switch between them, or search across all libraries. To search one folder you do **not** need a new library — type `D:\folder\ keyword`.
- **Saved searches**: save a frequent query (scope syntax like `D:\folder\` works) under a name; run it with one click. Local only.
- **Why can’t I find it?**: lists files whose text could not be parsed (encrypted, damaged, huge scans) with the reason, and offers **Retry all**.
- **PDF page jump**: when a PDF text hit is shown, **Go to page** opens the PDF at that page. Scans without a text layer cannot be located this way.
- **Settings backup**: export/import theme, language, index scope, libraries and saved searches. It does **not** include the index database or license; the previous files are backed up before import.
- **Compatibility mode (software rendering)**: turn on if the window shows black blocks, a white screen or rendering glitches; restart to apply.
- **Network locations (NAS / shares)**: add `\\NAS\share\folder` under Index scope. They are not watched in real time — run **Update** after changes; availability depends on your license.

## Whole-document OCR

Normal indexing OCRs the **first 6 pages** of a scanned PDF (20 s per document). If later pages must be searchable, use **Settings → Advanced → Recognize whole scanned document**. It processes page by page and writes into the same index; a few hundred pages can take minutes. OCR runs locally with bundled models.

## Where the data lives

Everything sits next to the program. If that folder is read-only, the program falls back to `%LOCALAPPDATA%\SecondBrain\data`.

- `brain.db` — the index (names + text)
- `scope.json` — indexed folders
- `settings.json` — theme, language, hotkeys
- `apps.json` — pinned/hidden entries

To move it: quit the program, copy the whole folder, run the exe there. To uninstall: use the uninstaller, or delete the folder.

## Privacy

- Parsing, OCR and indexing stay local. No file names or document text are uploaded.
- Network calls: **Check for updates**; **sanitized error reports** (recorded locally, sent only if the developer configured a receiving endpoint; no file names or text; you can preview, export or disable local collection); and translation you explicitly trigger.
- The HTTP service binds `127.0.0.1` only and checks `Host` / `Origin`. `/api/*` requires same-origin requests.
- Deleting `brain.db` removes the index completely.

## Known limits

- Scanned PDFs: first 6 pages by default; use whole-document OCR for the rest. Handwriting and blurry scans may be missed.
- Legacy `.doc/.xls/.ppt/.wps` need Microsoft Office or WPS; without them those files are searchable by name only.
- Folders have no “content”, only names and modification time.
- Network locations are not monitored in real time.
- The program is Windows-only.

## Command line

```bash
Memex.exe                     # open the main window
Memex.exe 报销标准             # open with a query
Memex.exe --settings          # open settings
Memex.exe --mini              # start with the mini search window
Memex.exe --silent            # run in background, wait for double Ctrl
Memex.exe --lang en 报销       # force English UI (zh likewise)
Memex.exe update              # scan + incremental index + cleanup
Memex.exe index scope.json    # build text index only (resumable)
Memex.exe search 关键词 [count] [ext] [path]
Memex.exe prune               # remove entries for deleted files
Memex.exe serve [port]        # browser UI only, default 8765
Memex.exe selftest            # synthetic quality self-check
```

Browser URL parameters: `?q=keyword`, `?panel=settings`, `?lang=zh|en`.

---

For source build, packaging and design trade-offs, see the repository `README.md`.
