# site-temporalsciencesfoundation-org

The Temporal Sciences Foundation website (www.temporalsciencesfoundation.org) as plain files.

## Layout

| Path | What it is |
|---|---|
| `docs/` | The served site: the web root |
| `docs/index.html` | The one page of the site |
| `docs/404.html` | The not-found page |
| `docs/assets/css/site.css` | The one stylesheet. All colours are in the token block at the top |
| `docs/assets/fonts/` | Open Sans, upright and italic (SIL Open Font License; the licence text sits beside them) |
| `docs/assets/img/` | The photograph of the top band in two widths, the share picture, the large icon |
| `docs/favicon.ico`, `docs/favicon.png`, `docs/apple-touch-icon.png` | The site icons, at the web root, where browsers and phones look for them whatever the page says |
| `docs/.nojekyll` | Tells GitHub Pages to serve the files as they are, with no site generator run |
| `docs/CNAME` | The served name |
| `gate/check-site.py` | The check to run before every commit |
| `ci/` | The improvement queue |
| `HISTORY.md` | What changed, newest at the bottom |

## Rules

1. No build step, no framework, no library, no script. The HTML and CSS are edited directly; a push is the whole release.
2. No request to another host. Fonts, styles and pictures are all in `docs/`. A link a visitor clicks is fine; a thing the page loads by itself is not.
3. Nothing is stored on the visitor's device: no cookie, no local storage. So there is no consent banner.
4. Nothing in `docs/` is specific to one host. Any static host can serve the folder.

## The check

    python gate/check-site.py --strict

It must print PASS before a commit. It refuses an outside request, device storage, a broken link or anchor, a line ending that is not LF, and any placeholder (an element of class `ph`) or draft mark (`data-draft` on `<html>`).

## Working on it

- Open `docs/index.html` in a browser; no server is needed. `docs/404.html` is the one page that needs a web address to show its styling.
- A new page: copy `index.html`, keep the head block, and add the page to `docs/sitemap.xml`.
- Text files are LF (`.gitattributes`).

## Credits

- The photograph of the top band is by ilgmyzin, from Unsplash: https://unsplash.com/photos/a-black-and-white-photo-of-a-vase-E6Ahvcjddk0
- Open Sans is by the Open Sans Project Authors, under the SIL Open Font License 1.1.
