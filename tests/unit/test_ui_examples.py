from ui.config import EXAMPLES


def test_homepage_examples_cover_research_workflows():
    assert len(EXAMPLES) == 5
    assert any("上游" in question and "下游" in question for question in EXAMPLES)
    assert any("神经递质" in question and "AL_L" in question for question in EXAMPLES)
    assert any("AL" in question and "MB" in question for question in EXAMPLES)
    assert any("3D" in question for question in EXAMPLES)
    assert any("Brian2" in question for question in EXAMPLES)


def test_homepage_examples_avoid_database_implementation_language():
    implementation_terms = ("connection 表", "多少条记录", "MySQL", "SQL")

    assert all(
        term not in question
        for question in EXAMPLES
        for term in implementation_terms
    )
