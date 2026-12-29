import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "analysis"))
from compare_outputs import compare_json, compare_text, main


def test_last_digit_flips_pass_and_are_reported():
    ok, r = compare_text("| openai | 0.22 | 0.401 | 0.539 |", "| openai | 0.22 | 0.401 | 0.538 |")
    assert ok and r == [("0.539", "0.538")]
    assert compare_text("original  291 0.4064 0.8165", "original 291 0.4063 0.8165") == (True, [("0.4064", "0.4063")])
    assert compare_text("alpha 0.5371", "alpha 0.537")[0]  # R drops the trailing zero


def test_real_changes_fail():
    assert not compare_text("0.539", "0.537")[0]
    assert not compare_text("0.4064", "0.4056")[0]
    assert not compare_text("answers 291", "answers 290")[0]
    assert not compare_text("0.035 [-0.010, 0.181]", "0.035 [0.010, 0.181]")[0]
    assert not compare_text("gemini 0.5", "claude 0.5")[0]
    assert not compare_text("0.5 0.6", "0.5")[0]


def test_json_paths():
    assert compare_json({"a": 0.1297, "meta": {"made": "x"}}, {"a": 0.1298, "meta": {"made": "y"}}) == []
    assert compare_json({"a": 0.129}, {"a": 0.130}) == [".a"]
    assert compare_json({"a": 1}, {"a": 1, "b": 2}) == [".b"]


def test_exit_codes(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(); new.mkdir()
    (old / "a.txt").write_text("x 0.539\n"); (new / "a.txt").write_text("x 0.538\n")
    (old / "b.json").write_text(json.dumps({"v": 0.5})); (new / "b.json").write_text(json.dumps({"v": 0.5}))
    assert main(str(old), str(new), ["a.txt", "b.json"]) == 0
    (new / "a.txt").write_text("x 0.6\n")
    assert main(str(old), str(new), ["a.txt", "b.json"]) == 1
    (new / "b.json").unlink()
    assert main(str(old), str(new), ["b.json"]) == 1
