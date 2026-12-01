from podcast_tts.text import clean, compile_lexicon


def test_clean_strips_markdown_but_keeps_words():
    assert clean("See **this** [link](http://x.org) and `code`,\n  ok") == "See this link and code, ok"


def test_lexicon_whole_words_longest_first_case_sensitive():
    say = compile_lexicon({"cm": "centimetres", "JuPedSim": "you ped sim", "Ju": "XX", "e.g.": "for example"})
    assert say("60 cm wide, e.g. in JuPedSim") == "60 centimetres wide, for example in you ped sim"
    assert say("cmd and CM stay") == "cmd and CM stay"
