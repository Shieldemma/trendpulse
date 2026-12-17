# TrendPulse: which problems are people asking someone to solve?

TrendPulse reads Hacker News and 38 subreddits every week. It finds the posts where founders, developers and small-business owners describe a pain point or ask for a tool, sorts everything into 25 themes, and tests which themes are gaining ground. The output is a weekly brief and a live dashboard, rebuilt automatically by GitHub Actions.

**[Open the live dashboard →](https://shieldemma.github.io/trendpulse/)**  ·  [Latest weekly brief](reports/latest.md)  ·  [Methodology](docs/methodology.md)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-Parquet-150458?logo=pandas&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-weekly-2088FF?logo=githubactions&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-16%20passing-0A9EDC?logo=pytest&logoColor=white)

> **Real data.** Every number on the dashboard comes from public posts collected by the weekly job. The repo commits the data it used, so any result can be traced back to the posts behind it.

![TrendPulse dashboard: theme momentum with 95% intervals](docs/dashboard.png)

## What the first run found (data to 16 Dec 2026)

From 91,888 Hacker News stories since June 2026, comparing the last 90 days with the 90 before:

| Finding | Evidence |
|---|---|
| **Security is the fastest-rising theme** | Share of posts **+71%** (95% interval +55% to +88%), 975 posts vs 665 |
| **Post-quantum cryptography broke out this month** | "post-quantum" and "cryptography" are among the most over-represented terms in the last 30 days (z = 11.7 and 13.8), led by the NSA's advice to move immediately |
| **Healthcare is rising from a small base** | +52%, but the interval is wide (+15% to +102%) on 111 posts, so it needs a few more weeks |
| **Climate & Energy, HR & Recruiting and Consumer & Social are losing share** | −29%, −21% and −20%, all significant |
| **Most "AI" themes are flat** | AI Agents, AI Coding and LLM Infra changes are inside their intervals: lots of posts, no clear shift in share |

The [latest brief](reports/latest.md) has the full tables and this week's problem posts, and updates every Thursday.

---

## Why I built this

Weekly "startup idea" newsletters (Just Lock In, for example) turn community chatter into lists of things worth building, but they rarely show their working. I wanted the same answer with the method in the open: how a post is judged to be a problem, how a theme is assigned, and whether a "+60%" is a real shift or noise from a few dozen posts.

## The questions it answers each week

| # | Question | How |
|---|---|---|
| 1 | Which themes are gaining or losing share of the conversation? | Share of posts in the last 90 days against the 90 before, with a 95% interval and a two-proportion z-test |
| 2 | What are people asking someone to build right now? | Problem posts from the last 7 days, ranked by discussion |
| 3 | Which words and phrases are new this month? | Weighted log-odds ratio with an informative Dirichlet prior, last 30 days against the 150 before |
| 4 | How far can the keyword classifier be trusted? | An LLM re-reads the top problem posts; the agreement rate is published with every brief |

## How it works

```
Hacker News (Algolia API) ─┐
Reddit (OAuth listings)  ──┴─► collect ─► data/posts/<source>/<YYYY-MM>.parquet
                                              │  de-duplicated, usernames never stored
                                              ▼
                       keyword themes (config/themes.yaml)
                       problem score (transparent phrase weights)
                       optional LLM check (cached, capped per run)
                                              │
                                              ▼
              momentum · weekly shares · emerging terms · problem signals
                                              │
                    ┌─────────────────────────┴───────────────────────┐
                    ▼                                                 ▼
          reports/latest.md (weekly brief)            site/ → GitHub Pages dashboard
```

A few design choices that matter for the results:

- **Shares, not counts.** A busy week on Hacker News should not look like every theme rising.
- **Same sources in both windows.** Reddit listings only reach about 1,000 posts back, so a subreddit joins the momentum comparison once weekly runs have built up 180 days of its history. Otherwise a new source would shift the mix and fake a trend.
- **Significance before story.** A change is only called rising or falling at p < 0.05 with at least 20 posts in each window. Everything else is shown in grey.
- **A rule-based baseline with an audit.** The keyword classifier is free and gives the same answer every time; the LLM pass measures how often it is wrong instead of hiding it.

Full details and limitations: [docs/methodology.md](docs/methodology.md).

## Repository layout

```
src/trendpulse/
  sources/       Hacker News and Reddit collectors (retries, rate limits, pagination)
  store.py       monthly Parquet partitions with de-duplication
  themes.py      keyword theme classifier
  problems.py    problem-post scoring
  llm.py         optional LLM labelling with a cache
  trends.py      momentum, weekly shares, emerging terms, problem signals
  report.py      weekly Markdown brief
  dashboard.html dependency-free SVG dashboard (light and dark mode)
config/          themes.yaml (lexicon), sources.yaml (subreddits, history)
data/            collected posts and LLM labels (committed by the weekly job)
reports/         one brief per week + latest.md
tests/           pytest suite, including a synthetic world with planted trends
```

## Run it yourself

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                      # 16 tests, no network needed
trendpulse collect             # first run backfills 180 days of Hacker News
trendpulse label               # optional: needs ANTHROPIC_API_KEY
trendpulse build               # writes reports/latest.md and site/index.html
```

Optional environment variables (also set as repository secrets for the weekly job):

| Variable | What it enables |
|---|---|
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | Reddit collection through app-only OAuth (create a free "script" app at reddit.com/prefs/apps). Without them Reddit is attempted anonymously and skipped if it refuses. |
| `ANTHROPIC_API_KEY` | The LLM check on up to 300 problem posts a week. |
| `TRENDPULSE_MODEL` | Model for the LLM check (default `claude-haiku-5-5`). |

## Testing

The trend maths is tested against a synthetic world where the truth is known: Crypto's share is planted to double, Healthcare's to halve and Security's to stay flat. The tests check that momentum finds all three, with the right direction and an interval that contains the estimate, and that a planted phrase is picked up as an emerging term. The z-test is checked against a textbook value.

## Skills shown

Python data pipelines · API collection with pagination, retries and rate limits · Parquet storage design · text classification (rule-based, with an LLM audit) · hypothesis testing and confidence intervals · comparative text statistics · data visualisation · GitHub Actions automation and GitHub Pages deployment · testing analytical code.

## Author

**Otuekong Emmanuel Udo** · Data analyst · [github.com/Shieldemma](https://github.com/Shieldemma)

Other work: [GrowthPulse](https://github.com/Shieldemma/growthpulse), growth analytics with dbt, attribution, experiments and a marketing mix model.

## Licence

MIT. Post text belongs to its authors; this repo stores public posts for research and links back to every original.
