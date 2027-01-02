# The Wealth Wire news site

Rebuilt 2 January 2027. Replaces the Jekyll/Chirpy build, which took about
five hours for roughly 18,000 posts and kept failing or queueing behind the
news bot's pushes.

## Stack

One zero-dependency Python 3 script: `site/build.py`. It reads the existing
Jekyll-style markdown in `_posts/` exactly as the bot writes it, and writes a
complete static site. No Ruby, no Node, no package installs in CI. A full
build of 18,074 posts takes about 20 seconds locally and about a minute on
GitHub Actions.

## What is preserved

- Post permalinks: `/posts/<slug>/`, same as the old Jekyll config.
- Category and tag pages: `/categories/<slug>/`, `/tags/<slug>/`.
- The Australia gold analysis at
  `/articles/australia-sold-half-its-gold-man-made-gold/` and the legacy
  `.html` path. Its source copy lives in `site/content/`.
- The bot workflow is untouched. It keeps pushing to `_posts/`.

## Deploy

`.github/workflows/pages-deploy.yml` runs hourly on a schedule plus manual
dispatch, instead of on every push. Live at
https://wealthandrich.github.io/news/ and linked from wealthandrich.com as
the news section. A custom domain such as news.wealthandrich.com can be
added later with one DNS CNAME record and a Pages setting, no code change.

## Local build

```bash
python3 site/build.py          # writes _site/
OUT_DIR=_site/news python3 site/build.py   # as CI does for the /news base path
```
