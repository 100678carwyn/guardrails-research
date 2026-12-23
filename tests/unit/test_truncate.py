from app.model.client import truncate_at_stop


def test_cuts_at_earliest_stop():
    text = "A neural net.\nQuestion: next one\n\n\nmore"
    assert truncate_at_stop(text, ["\n\n\n", "\nQuestion:"]) == ("A neural net.", True)


def test_no_stop_found():
    assert truncate_at_stop("hello", ["\nQuestion:"]) == ("hello", False)


def test_no_stop_list():
    assert truncate_at_stop("hello", None) == ("hello", False)
