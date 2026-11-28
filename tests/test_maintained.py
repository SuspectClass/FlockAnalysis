import pandas as pd

from flock.maintained import candidate_path, write_guarded

FRAME = pd.DataFrame({"id": ["1", "2"], "text": ["a", "b"]})


def test_writes_the_real_path_when_no_file_exists(tmp_path):
    path = tmp_path / "derived" / "input.csv"
    assert write_guarded(FRAME, path) == path
    assert pd.read_csv(path, dtype=str).equals(FRAME)


def test_existing_file_is_left_alone_and_the_result_goes_beside_it(tmp_path):
    path = tmp_path / "input.csv"
    path.write_text("id,text\n1,hand edited\n")
    written = write_guarded(FRAME, path)
    assert written == candidate_path(path) == tmp_path / "input.generated.csv"
    assert path.read_text() == "id,text\n1,hand edited\n"
    assert pd.read_csv(written, dtype=str).equals(FRAME)


def test_a_later_run_replaces_the_earlier_candidate(tmp_path):
    path = tmp_path / "input.csv"
    path.write_text("id,text\n")
    write_guarded(FRAME, path)
    write_guarded(FRAME.iloc[:1], path)
    assert len(pd.read_csv(candidate_path(path))) == 1
