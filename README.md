# Computational Social Science 2027 · course website

Quarto website, published to GitHub Pages by `.github/workflows/publish.yml` on every push to `main`.

## Structure

- `index.qmd`, `schedule.qmd`: home page and schedule
- `classes/classNN.qmd`: one page per class
- `activities/`: in-class activities
  - `.qmd` with `{ojs}` cells: interactive exercises that run in the browser
  - `.ipynb`: coding exercises, rendered as pages with an *Open in Colab* badge (not executed when the site is built)
- `data/`: datasets used by the activities
- `scripts/`: scripts that build the datasets

## Adding a class

1. Copy `templates/_class-template.qmd` to `classes/classNN.qmd` and edit it.
   A class page is a summary box followed by blocks: `.lecture`, `.activity`, `.notes` ("To read") and `.readings`.
2. Add it to the Classes menu in `_quarto.yml`, to `schedule.qmd`, and to the list on `index.qmd`.

## Preview locally

```bash
quarto preview
```

## Data

Class 3 uses three files, rebuilt by the **Fetch class 3 data** workflow (Actions tab → Run workflow):

- `data/films_2024.csv`: articles in *Category:2024 films*, release date, and page views from 30 days before release to 364 days after (`scripts/fetch_films_2024.py`).
- `data/oscars_2025_nominees.csv` and `data/oscars_2025_daily.csv`: nominees of the 97th Academy Awards and their daily page views, September 2024 to May 2025 (`scripts/fetch_oscars_2025.py`).

`data/films_2024_views_2025.csv` (views in calendar 2025, `scripts/fetch_films_data.py`) is the data behind the films figures in the heavy-tails slides.

Solutions to the activities are not kept in this repository.
