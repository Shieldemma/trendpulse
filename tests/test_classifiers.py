from trendpulse import problems
from trendpulse.themes import OTHER, ThemeClassifier

clf = ThemeClassifier.from_config()


def test_specific_theme_beats_broad_one():
    # "claude code" (AI Coding) and "claude" (AI Apps) tie; the earlier, more specific theme wins
    assert clf.primary("Claude Code keeps burning tokens") == "AI Coding"


def test_word_boundaries():
    assert clf.primary("Our GitLab runner is slow") != "Bio & Science"  # "lab" must not match inside gitlab
    assert clf.primary("Of course it works") == OTHER


def test_title_counts_double():
    sc = clf.scores("Shopify inventory sync", "we also use stripe")
    assert sc["E-commerce"] == 4 and sc["Fintech"] == 1


def test_unmatched_is_other():
    assert clf.primary("A history of typewriters") == OTHER


def test_problem_detection():
    assert problems.is_problem("Is there a tool to chase overdue invoices?", community="ask_hn")
    assert problems.is_problem("Tired of reconciling Stripe payouts by hand", community="smallbusiness")
    assert not problems.is_problem("Bitcoin hits a new high", community="hackernews")


def test_show_hn_needs_strong_signal():
    # a launch post that mentions frustration is not a request
    assert not problems.is_problem("Show HN: my frustrating weekend project, help welcome", community="show_hn")
    assert problems.is_problem("Show HN: I was tired of writing invoices so I built this", community="show_hn")


def test_news_headlines_and_launches_are_not_requests():
    assert not problems.is_problem("Alternative to Medicare for All", community="hackernews")
    assert not problems.is_problem("Launch HN: AgentJam (YC W25) - help your agent talk to agents",
                                   "I built this because I got tired of writing glue code", community="hackernews")
    assert problems.is_problem("Ask HN: Alternatives to HashiCorp HCP Terraform?", community="ask_hn")
    assert problems.is_problem("Any open source alternative to Hacker News?", community="ask_hn")
