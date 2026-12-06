from research_news.scoring import compile_interests, score, term_regex
from research_news.text import clean_abstract, fold, key_sentence, plain, title_html


def test_title_keeps_sub_and_sup_and_escapes():
    raw = "CO\n   <sub>2</sub>\n uptake &amp; <jats:italic>in situ</jats:italic> <b>data</b> <script>x</script>"
    assert title_html(raw) == "CO<sub>2</sub> uptake &amp; <i>in situ</i> data x"
    assert plain(raw) == "CO2 uptake & in situ data x"


def test_clean_abstract_keeps_main_section_only():
    raw = ("<jats:title>Abstract</jats:title><jats:p>We find a slowdown.</jats:p>"
           "<jats:title>Plain Language Summary</jats:title><jats:p>Simple words.</jats:p>")
    assert clean_abstract(raw) == "We find a slowdown."


def test_clean_abstract_without_sections():
    assert clean_abstract("<jats:p>Abstract: CO <jats:sub>2</jats:sub> uptake.</jats:p>") == "CO2 uptake."


def test_key_sentence_prefers_finding():
    text = "Background sentence here. Another sentence. We find that the AMOC weakens by 20%. Last one."
    assert key_sentence(text) == "We find that the AMOC weakens by 20%."


def test_term_rules():
    assert term_regex("AMOC").search("the AMOC and AMOCs")
    assert not term_regex("AMOC").search("the amoc")            # acronyms are case-sensitive
    assert term_regex("monsoon*").search("Monsoonal rainfall")  # wildcard, case-insensitive
    assert term_regex("air-sea").search("air sea coupling")
    assert term_regex("air-sea").search(fold("air–sea coupling"))
    assert term_regex("El Nino*").search(fold("El Niño events"))
    assert not term_regex("SAM").search("SAMPLE")                # whole words only


def test_score_title_counts_double():
    cfg = {"interests": [{"topic": "AMOC", "weight": 5, "terms": ["AMOC"]},
                         {"topic": "Ocean", "weight": 1, "terms": ["ocean*"]}]}
    interests = compile_interests(cfg)
    p = {"title_text": "AMOC decline", "abstract": "The ocean warms."}
    assert score(p, interests) == 10 + 1
    assert p["tags"] == ["AMOC"]  # weight-1 topics are not shown as tags
    q = {"title_text": "Something", "abstract": "AMOC decline"}
    assert score(q, interests) == 5
