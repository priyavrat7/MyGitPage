# Site sources

The HTML pages in the repository root and in `fr/` are **generated**. Edit the sources here, then rebuild.

- `parts/` English page bodies, `parts_fr/` French page bodies (each starts with a small metadata block)
- `tpl/` shared header, footer and structured data
- `build.py` assembles everything: `python3 _src/build.py`

Always edit the part file, never the generated page, or the next rebuild overwrites your change.
Change the English and French parts together so the two languages stay in step.

## Live open-source numbers

`scripts/update_stats.py` refreshes `data/opensource.json` from GitHub's public API.
The workflow `.github/workflows/update-stats.yml` runs it daily and can be started by hand
from the Actions tab. Elements marked `data-stat`, `data-pr` or `data-updated` read that file,
and `build.py` also writes the current `data-stat` values into the built pages.

- **New repositories** appear in the Open Source page's project list once a pull request is merged there.
- **Security advisories:** only published ones crediting you as reporter or finder. A new one gets a basic
  card automatically; write a fuller description by hand when you like. Drafts and triage reports are never read.
- **Settings** (`data/stats_config.json`): extra repositories to watch for advisories, repositories to hide.

## Private repository counts

The public API cannot see private repositories, so `scripts/update_private_counts.py` counts them with your
own `gh` login and updates `data/private_offsets.json`. Only totals are published.
`sh scripts/install_private_counts_schedule.sh` runs it weekly on macOS.

The footer's "Last updated" month and the sitemap dates are set by `build.py` when a page's content changes.
