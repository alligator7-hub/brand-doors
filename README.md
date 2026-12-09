# Brand doors

Static landing pages for four separate social brands. Not a combined firm, not Owl Offers, and not a link-in-bio product.

GitHub Pages serves these files as-is. There is no build, no package install, and no environment variables.

## Doors

| Door | Path | Primary link |
| --- | --- | --- |
| Alligator7 | `/alligator7/` | YouTube `UCKOJdD9WkZSSrFBQMr-6TzQ` (Watch the next clip) |
| TryHarderThanks | `/tryharderthanks/` | `tryharderthanks@gmail.com` (Come through) |
| Mindful Wealth Group | `/mindfulwealthgroup/` | Instagram `@mindfulwealthgroup` |
| Creative Faith | `/creativefaith/` | Instagram `@creativefaithinnovations` (Follow the work) |

Quiet index, names only: `/`

Live site: https://alligator7-hub.github.io/brand-doors/

Supporting links, as on the pages:

- **Alligator7** — Instagram `@alligator712`, TikTok `@alligator777777777`, email `alligator7official@gmail.com`. Education, not advice.
- **TryHarderThanks** — Instagram, TikTok, and Threads `@tryharderthanks`, YouTube `UCFIVGeKCd2I7eOsSukz2KWw`. No X/Twitter hero. No LinkedIn.
- **Mindful Wealth Group** — YouTube `UCgpTk58s8POkRvd8Z_JnYBQ`. No inbox, no TikTok link, no AUM, no product. Not advice. The connected TikTok handle is `@mindfullwealthgroup` (double L) and stays off this door.
- **Creative Faith** — YouTube `UCvzN-wSuF-MYHrF6g1cDWpA`. No store and no buy links. The art is not reproduced here.

## Run locally

From the repo root:

```bash
python3 -m http.server 8000
```

Open http://127.0.0.1:8000/

## Check

```bash
python3 scripts/check_site.py
```

The script uses the Python standard library. It checks that local links and assets resolve, each door's primary link is unchanged, and `scripts/stage_site.py` still produces a Pages tree that includes `.nojekyll` and leaves out `.github/` and `scripts/`.

## Deploy

Pushes to `main` run `.github/workflows/pages.yml`, which stages the static files and deploys them with GitHub Pages actions. In the repo settings, set Pages → Source to **GitHub Actions**. No secrets are required.

The 404 page's home link points at the project site above, so it still works when GitHub Pages serves `404.html` for a missing path.
