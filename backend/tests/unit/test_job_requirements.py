from app.jobs.requirements import requirement_signals
def test_requirement_mentions_without_guessing():
    result=requirement_signals("At least 3+ years of experience and a Bachelor's degree (BSc). דרוש תואר ראשון ו-2 שנות ניסיון.")
    assert "At least 3+ years of experience" in result.experience_mentions
    assert "2 שנות ניסיון" in result.experience_mentions
    assert "Bachelor's degree" in result.education_mentions
    assert "תואר ראשון" in result.education_mentions
    assert requirement_signals("Our company opened 5 years ago.").experience_mentions==[]
