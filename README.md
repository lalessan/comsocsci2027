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

1. Copy `classes/class03.qmd` to `classes/classNN.qmd` and edit it.
2. Add it to the navbar and sidebar in `_quarto.yml`, and to `schedule.qmd`.

## Preview locally

```bash
quarto preview
```

## Data

`data/films_2024_views_2025.csv`: English Wikipedia articles in *Category:2024 films* and their page views by people in 2025.
Rebuild it with the **Fetch class 3 data** workflow (Actions tab → Run workflow), or `python scripts/fetch_films_data.py`.

Solutions to the activities are not kept in this repository.
