# Methodology

## 1. Collection

| Source | How | Filter | History |
|---|---|---|---|
| Hacker News | Algolia search API, stories in one-day windows (split further when a window holds over 1,000 stories) | at least 3 points | 180 days on the first run, then incremental |
| Reddit | `/new` listings of 38 subreddits (config/sources.yaml), app-only OAuth when credentials are set | not stickied, not NSFW | each listing reaches ~1,000 posts back, so history builds up week by week |

Each run re-fetches the last 3 days so points and comment counts settle. Posts
are stored in monthly Parquet files under `data/posts/<source>/`, de-duplicated
on (source, id), keeping the newest fetch. Usernames are never stored.

## 2. Themes

A keyword lexicon (`config/themes.yaml`, 25 themes, ~400 terms) matched on
word boundaries. Title matches count double, because a title states what a
post is about while a body wanders. The primary theme is the highest score;
ties go to the theme listed first, so specific themes (AI Coding) are listed
before broad ones (AI Apps). Posts that match nothing are "Other" and are
excluded from theme shares' numerators but kept in the denominator.

Ambiguous terms were removed on purpose: "course" (as in *of course*),
"patient" (as in *be patient*), "lab" (inside *GitLab*), "game", "friends".

## 3. Problem posts

A transparent phrase score, not a black box:

- **Strong signals (2 points):** an explicit request for a tool ("is there a
  tool", "looking for an app"), "I wish there was", "how do you handle/track",
  "what do you use for", "tired of", "would pay for", "alternatives to",
  "spend hours", and similar.
- **Weak signals (1 point):** frustration words ("frustrating", "tedious",
  "manually", "broken"), and a question mark in an Ask HN or Reddit title.

Score 2 or more makes a problem post. Show HN and Launch HN posts need a
strong signal in the title, because a launch post's body telling the
founder's origin story ("I got tired of...") is not a request.

Plain "alternative to X" only counts when it is asked for ("any
alternative to", "looking for an alternative", or inside an Ask HN), so a
news headline such as "Alternative to Medicare for All" is not a request.

## 4. Optional LLM check

With `ANTHROPIC_API_KEY` set, the most-discussed problem posts (up to 300 a
run) are re-read by an LLM, which assigns one theme, confirms or rejects the
problem flag, and writes a one-sentence problem summary. Labels are cached in
`data/llm_labels.jsonl`, so each post is labelled once. Where an LLM label
exists it is used; the dashboard reports how often it agreed with the keyword
classifier, which is the classifier's running accuracy check.

## 5. Theme momentum

For each theme: share of posts in the last 90 days against share in the 90
days before.

- **Shares, not counts,** so a busy week on Hacker News does not look like
  every theme rising.
- **Same sources in both windows.** A source only counts if its history covers
  both windows. Otherwise a new source would shift the mix and fake a trend.
- **Change** = share now / share before − 1.
- **95% interval** on the ratio of shares by the Katz log method.
- **Significance:** two-proportion z-test, p < 0.05, and at least 20 posts in
  each window. Everything else is shown in grey as "not significant or too few
  posts".
- A theme with no posts before and 20+ now is reported as **new**.
- When no source has 180 days of history yet, the available history is split
  in half and the report says so.

Note on multiple comparisons: 25 themes are tested each week, so about one
"significant" change in 20 can be chance at p < 0.05. Read a single borderline
result with that in mind; a theme that stays significant week after week is
the real signal.

## 6. Emerging terms

Words and two-word phrases in titles, stopwords removed, counted once per
post. Last 30 days against the 150 days before, scored with the weighted
log-odds ratio with an informative Dirichlet prior (Monroe, Colaresi & Quinn,
2008, "Fightin' Words"). Unlike a raw ratio, it does not rank a word seen 3
times above one seen 300 times. Shown: z ≥ 1.96 and at least 8 posts. Terms
that are pieces of the same phrase (same words, counts within 20%) are
collapsed into one row.

## 7. Problem signals

Problem posts from the last 7 days, ranked by
`log(1 + points) + 1.5 × log(1 + comments)`: comments weigh more because a
problem people discuss is stronger evidence than one they upvote. At most 4
per theme, 20 in total.

## Limitations

- Hacker News and Reddit over-represent developers and English speakers.
  "Rising on HN" is not "rising in the economy".
- Keyword themes miss posts that use none of the terms and occasionally
  mislabel one that uses a term in another sense. The LLM agreement rate
  measures this; it is not zero.
- Reddit history starts shallow and deepens weekly, which is why momentum only
  uses sources with full history.
- Engagement depends on time of day and luck on the front page, so the signal
  list is a shortlist to read, not a ranking of market size.
