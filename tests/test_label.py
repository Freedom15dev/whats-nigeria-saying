"""Phase 5 labelling rules (config/codebook.yaml). No API calls."""

import pytest

from pipeline.label import label_mood, label_theme, label_voice


@pytest.mark.parametrize("text, theme", [
    ("Fixed savings on Kuda is 14% per annum", "saving"),
    ("The dollar to naira is rising again", "dollars"),
    ("2m into the NGX per month", "investing"),
    ("Japa savings plan for Canada", "japa"),
    ("Moving to Japan next year", "off_topic"),            # japa is a whole word
    ("Only Jesus saves oh", "off_topic"),                  # the joke, not savings
    ("Interested in the trustee video", "off_topic"),      # trustee is not trust
    ("I can't see the money I paid in my app oo", "trust_and_safety"),
])
def test_theme(text, theme):
    assert label_theme(text)[0] == theme


def test_enquiry_takes_the_parent_theme_and_praise_does_not():
    assert label_theme("I am interested", "land_or_gold")[0] == "land_or_gold"
    assert label_theme("God bless this guy", "land_or_gold")[0] == "off_topic"


def test_mood_negation_and_praise():
    assert label_mood("this app is not safe", "saving") == "worried"
    assert label_mood("this app is safe", "saving") == "hopeful"
    assert label_mood("God bless you, great video", "off_topic") == "neutral"
    assert label_mood("This guy is defending a corrupt system 😂 shame", "politics") == "angry"


def test_voice():
    assert label_voice("Kindly DM [phone] for land", "comment") == "promoter"
    assert label_voice("Naira Falls To ₦1,455", "video") == "news"
    assert label_voice("my savings", "comment", root_voice="creator", by_root_author=True) == "creator"
