"""Tests for tools/llm/delegate.py: the task, its context and its files, end to end against a fake LM Studio.

How a reply is continued, compacted and recovered is tested in test_continuation.py, and the HTTP client in
test_lmstudio.py; here the fake answers in one request unless a test says otherwise.
"""

from __future__ import annotations

import json
import pathlib
import sys
from collections.abc import Iterator

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import compaction
import delegate
import host
import lmstudio
from fake_lmstudio import FakeLMStudio, Model, free_port

CODE = "print('19:49')\n"


@pytest.fixture(autouse=True)
def this_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep every test away from the real lms command and sysctl."""
    monkeypatch.setattr(host, "models_on_this_mac", set)
    monkeypatch.setattr(host, "memory_pressure", lambda: 1)


@pytest.fixture(autouse=True)
def delegation_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """Every test writes its answers, logs and checkpoints under tmp_path, never into the repository."""
    monkeypatch.setattr(delegate, "DELEGATION_DIR", tmp_path / ".delegation")


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> Iterator[FakeLMStudio]:
    fake = FakeLMStudio()
    fake.start()
    # A trailing /v1, as people copy it from LM Studio's screen, must still work.
    monkeypatch.setenv("LMSTUDIO_BASE_URL", fake.url + "/v1")
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.delenv("LMSTUDIO_API_TOKEN", raising=False)
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    try:
        yield fake
    finally:
        fake.stop()
    # As the runner's own fixture does: nothing a real server would mishandle, even where a test doesn't look.
    assert fake.violations == [], fake.violations


def user_message(fake: FakeLMStudio) -> str:
    content: str = fake.streamed("chat")[0].payload["messages"][1]["content"]
    return content


# ---------------------------------------------------------------------- one task


def test_delegate_extracts_code_and_logs(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The answer's code lands in the out file, with the context sent and the run logged."""
    ctx = tmp_path / "rules.yaml"
    ctx.write_text("^Soldier:\n\tHealth:\n", encoding="utf-8")
    result = delegate.delegate("Write the test soldier", context_paths=[str(ctx)], task_id="t1")

    assert (tmp_path / ".delegation" / "out" / "t1.txt").read_text(encoding="utf-8") == CODE
    assert result["validated"] is True
    assert result["model"] == "coder"
    assert result["code_blocks"] == 1
    assert result["warnings"] == []
    assert "===== FILE: rules.yaml =====" in user_message(server)
    log_lines = (tmp_path / ".delegation" / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(log_lines[0])["task_id"] == "t1"


def test_the_summary_accounts_for_the_run(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """The summary says how the run went: requests, tokens, the window's peak use, and where its files are."""
    limits = delegate.Limits(first_token_timeout=5, max_segment=100)
    result = delegate.delegate("Write the test soldier", task_id="t1", limits=limits)

    assert result["validated"] is True
    assert result["failure"] is None
    assert result["rounds"] == len(server.streamed())
    assert result["continuations"] >= 6
    (prompt_count,) = (
        r
        for r in server.requests
        if r.kind == "count"
        and r.payload["max_tokens"] == 1
        and r.payload["messages"][0]["content"] != compaction.SYSTEM
    )
    assert result["prompt_tokens"] == prompt_count.prompt_tokens
    assert result["completion_tokens"] == result["reasoning_tokens"] + result["answer_tokens"]
    assert 0 < result["peak_context"] < 1
    assert result["raw"] == ".delegation/raw/t1.md"
    assert result["events"] == ".delegation/events/t1.jsonl"
    assert (tmp_path / result["events"]).is_file()


def test_a_compaction_names_the_context_files(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A compaction request leaves the context files out, so it names them, or the notes take them for
    missing."""
    server.model = Model(steps=30)
    ctx = tmp_path / "rules.yaml"
    ctx.write_text("^Soldier:\n\tHealth:\n", encoding="utf-8")

    result = delegate.delegate(
        "Write the test soldier",
        context_paths=[str(ctx)],
        task_id="t1",
        limits=delegate.Limits(first_token_timeout=5, context_limit=2048),
    )

    assert result["validated"] is True
    (first, *_) = server.streamed("compaction")
    assert compaction.FILES_NOTE.format(files="rules.yaml") in str(first.payload["messages"][1]["content"])


def test_the_raw_record_keeps_prompt_reasoning_and_answer(
    server: FakeLMStudio, tmp_path: pathlib.Path
) -> None:
    """Review needs the whole exchange, including the reasoning behind the answer."""
    result = delegate.delegate("Write the test soldier", task_id="t1")
    raw = (tmp_path / result["raw"]).read_text(encoding="utf-8")
    assert "## Prompt\n\n# TASK\nWrite the test soldier" in raw
    assert f"## Reasoning\n\n{server.model.step(1)}" in raw
    assert "## Response\n\nThe train arrives at 19:49." in raw
    assert "## Diagnostic" not in raw


def test_a_todo_left_by_the_model_is_a_warning(server: FakeLMStudio) -> None:
    """A TODO(delegate) marker means the model lacked context for part of the task."""
    server.model = Model(answer="```lua\n-- TODO(delegate): missing API\n```\n")
    result = delegate.delegate("x", task_id="t2")
    assert any("TODO(delegate)" in warning for warning in result["warnings"])


def test_raw_keeps_the_whole_answer(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """--raw saves the answer as it came, for tasks whose answer isn't code."""
    result = delegate.delegate("x", task_id="t2", extract=False)
    assert (tmp_path / result["out"]).read_text(encoding="utf-8") == server.model.answer.strip() + "\n"
    assert result["code_blocks"] == -1


@pytest.mark.usefixtures("server")
def test_the_answer_is_saved_whole_and_no_partial_file_is_left() -> None:
    """An answer file is written in one step, so a power cut never leaves half of one."""
    result = delegate.delegate("x", task_id="t2")
    assert (delegate.REPO_ROOT / result["out"]).read_text() == CODE
    assert (delegate.REPO_ROOT / result["raw"]).is_file()
    assert list(delegate.DELEGATION_DIR.rglob("*.partial")) == []


@pytest.mark.usefixtures("server")
def test_a_relative_out_path_is_taken_from_the_repository(tmp_path: pathlib.Path) -> None:
    """A relative --out must resolve against the repository, not the caller's working directory."""
    result = delegate.delegate("Write the test soldier", task_id="t3", out_path="drafts/soldier.py")
    assert (tmp_path / "drafts" / "soldier.py").read_text(encoding="utf-8") == CODE
    assert result["out"] == "drafts/soldier.py"


def test_the_highest_reasoning_effort_is_the_default(server: FakeLMStudio) -> None:
    """Every delegation reasons as hard as the model can, unless told otherwise."""
    result = delegate.delegate("x", task_id="t5")
    assert server.streamed("chat")[0].payload["reasoning_effort"] == "xhigh"
    assert result["reasoning_effort"] == "xhigh"


def test_a_requested_effort_is_sent_in_the_apis_words(server: FakeLMStudio) -> None:
    """LM Studio's API refuses "off": reasoning is turned off with "none"."""
    result = delegate.delegate("x", task_id="t6", reasoning_effort="off")
    assert server.streamed("chat")[0].payload["reasoning_effort"] == "none"
    assert result["reasoning_effort"] == "off"


# ---------------------------------------------------------------------- no answer


def test_no_valid_answer_writes_no_answer_file(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """A run that ends without a valid answer says why, and leaves no answer to be mistaken for one."""
    server.model = Model(answer="")
    result = delegate.delegate("x", task_id="t7")

    assert result["validated"] is False
    assert result["failure"] == "exhausted"
    assert result["out"] is None
    assert not (tmp_path / ".delegation" / "out" / "t7.txt").exists()
    raw = (tmp_path / result["raw"]).read_text(encoding="utf-8")
    assert f"## Diagnostic\n\n{result['diagnostic']}" in raw


def test_main_exits_3_without_a_valid_answer(
    server: FakeLMStudio, capsys: pytest.CaptureFixture[str]
) -> None:
    """Scripts tell a failed task from a refused one by the exit code."""
    server.model = Model(answer="")
    assert delegate.main(["--task", "x", "--task-id", "t8"]) == delegate.EXIT_NO_ANSWER
    captured = capsys.readouterr()
    assert json.loads(captured.out)["validated"] is False
    assert "[delegate] ERROR: " in captured.err


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        ("refused", delegate.EXIT_NOT_SERVED),
        ("unreachable", delegate.EXIT_NOT_SERVED),
        ("unstable", delegate.EXIT_NOT_SERVED),
        ("outgrown", delegate.EXIT_NOT_SERVED),
        ("unchecked", delegate.EXIT_BAD_ARGUMENTS),
        ("exhausted", delegate.EXIT_NO_ANSWER),
    ],
)
def test_main_exits_by_how_the_run_failed(
    failure: str, code: int, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A script tells a run worth starting again, one the server didn't serve, from one that failed on its
    own terms."""

    def stopped_run(*_args: object, **_kwargs: object) -> dict[str, object]:
        return {"validated": False, "failure": failure, "diagnostic": "the run stopped"}

    monkeypatch.setattr(delegate, "delegate", stopped_run)
    assert delegate.main(["--task", "x"]) == code
    assert "[delegate] ERROR: the run stopped" in capsys.readouterr().err


def test_expect_regex_is_part_of_a_valid_answer(server: FakeLMStudio, tmp_path: pathlib.Path) -> None:
    """--expect-regex makes an answer without the pattern invalid, so it is asked for again."""
    server.answers = ["ANSWER: 19:49\n"]
    code = delegate.main(
        ["--task", "x", "--task-id", "t9", "--raw", "--expect-regex", r"^ANSWER: \d\d:\d\d$"]
    )
    assert code == 0
    assert (tmp_path / ".delegation" / "out" / "t9.txt").read_text(encoding="utf-8") == "ANSWER: 19:49\n"


@pytest.mark.usefixtures("server")
def test_an_invalid_expect_regex_is_refused() -> None:
    """A broken pattern is the caller's mistake: say so before anything is sent."""
    with pytest.raises(delegate.DelegationError, match="--expect-regex"):
        delegate.delegate("x", expect_regex=["("])


# ---------------------------------------------------------------------- refusals


def test_a_model_that_is_not_loaded_is_refused(
    server: FakeLMStudio, capsys: pytest.CaptureFixture[str]
) -> None:
    """A request would load the model with default settings, so the task is refused instead."""
    server.model.loaded = False
    assert delegate.main(["--task", "x", "--model", "coder"]) == delegate.EXIT_NOT_SERVED
    assert "is not loaded" in capsys.readouterr().err
    assert server.requests == []


@pytest.mark.usefixtures("server")
def test_an_unknown_model_is_refused() -> None:
    """A mistyped model id is named in the diagnostic."""
    result = delegate.delegate("x", model="coder-z")
    assert result["failure"] == "refused"
    assert "has no model 'coder-z'" in result["diagnostic"]


def test_a_prompt_that_does_not_fit_is_refused(server: FakeLMStudio) -> None:
    """A task too big for the model's window is refused, not sent to be cut."""
    result = delegate.delegate("x" * 40000)
    assert result["failure"] == "refused"
    assert server.streamed() == []


def test_an_unreachable_server_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no retries left, a server that is down ends the task with a clear message."""
    monkeypatch.setenv("LMSTUDIO_BASE_URL", f"http://127.0.0.1:{free_port()}")
    code = delegate.main(["--task", "x", "--model", "coder", "--retries", "0"])
    assert code == delegate.EXIT_NOT_SERVED
    assert "Cannot reach LM Studio" in capsys.readouterr().err


def test_a_server_that_is_down_when_no_model_is_named_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without --model, the tool asks the server for one, so a server that is down fails the task before it
    starts: a task not served, which the same command may run later, not a bad argument."""
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.setenv("LMSTUDIO_BASE_URL", f"http://127.0.0.1:{free_port()}")
    assert delegate.main(["--task", "x", "--retries", "0"]) == delegate.EXIT_NOT_SERVED
    assert "[delegate] ERROR: Cannot reach LM Studio" in capsys.readouterr().err


def test_an_empty_task_is_refused_before_anything_is_sent() -> None:
    """A blank task would only buy a guess."""
    with pytest.raises(delegate.DelegationError, match="Task text is empty"):
        delegate.delegate(" \n\t ")


def test_resolve_model_refuses_when_nothing_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sending a task to no model at all must fail before it is sent."""
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.setattr(lmstudio.Server, "list_models", lambda _self: [])
    with pytest.raises(delegate.DelegationError, match="LM Studio lists none"):
        delegate._resolve_model(None, lmstudio.Server("http://127.0.0.1:1"))


# ---------------------------------------------------------------------- context


@pytest.mark.parametrize("name", ["ra2.mix", ".env", "LANGMD.CSF", "id_ed25519"])
@pytest.mark.usefixtures("server")
def test_refuses_game_data_and_secrets(tmp_path: pathlib.Path, name: str) -> None:
    """Original game data and secrets never leave the Mac, not even to a local model."""
    blocked = tmp_path / name
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.DelegationError, match="never context"):
        delegate.delegate("x", context_paths=[str(blocked)])


@pytest.mark.parametrize(
    "name", ["rulesmd.ini", "ARTMD.INI", "amazon01.map", "tn01t.mpr", "yr_map.yrm", "theme.wav"]
)
def test_refuses_the_game_rules_and_maps(tmp_path: pathlib.Path, name: str) -> None:
    """The game's rules and maps are its data as much as its archives are, whatever their case."""
    blocked = tmp_path / name
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.UsageError, match="never context"):
        delegate.build_context([str(blocked)], max_chars=100)


@pytest.mark.parametrize("name", ["generated/extract/rules.yaml", "mods/yr/rules/imported/units.yaml"])
def test_refuses_what_the_importers_made(tmp_path: pathlib.Path, name: str) -> None:
    """What the importers make from the game holds its numbers and text, whatever the file's format."""
    made = tmp_path / name
    made.parent.mkdir(parents=True)
    made.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.UsageError, match="never context"):
        delegate.build_context([str(made)], max_chars=100)


def test_refuses_files_in_the_game_folder(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every file of the installed game is its data, a text file as much as an archive."""
    monkeypatch.setenv("YR_ORIGINAL_DIR", str(tmp_path / "RA2"))
    readme = tmp_path / "RA2" / "readme.txt"
    readme.parent.mkdir()
    readme.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.UsageError, match="never context"):
        delegate.build_context([str(readme)], max_chars=100)


def test_refuses_files_in_the_content_folder(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """OpenRA's content folder holds the archives copied from the game, and whatever else is put there."""
    monkeypatch.setenv("HOME", str(tmp_path))
    readme = tmp_path / "Library" / "Application Support" / "OpenRA" / "Content" / "yr" / "readme.txt"
    readme.parent.mkdir(parents=True)
    readme.write_text("x", encoding="utf-8")
    with pytest.raises(delegate.UsageError, match="never context"):
        delegate.build_context([str(readme)], max_chars=100)


def test_refuses_a_link_to_game_data(tmp_path: pathlib.Path) -> None:
    """A link with an innocent name sends the file it leads to."""
    archive = tmp_path / "ra2.mix"
    archive.write_text("x", encoding="utf-8")
    link = tmp_path / "notes.txt"
    link.symlink_to(archive)
    with pytest.raises(delegate.UsageError, match="never context"):
        delegate.build_context([str(link)], max_chars=100)


def test_sends_an_ordinary_file_beside_the_game_folder(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The folder rule refuses what is inside the game's folder, not its neighbours."""
    monkeypatch.setenv("YR_ORIGINAL_DIR", str(tmp_path / "RA2"))
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    notes = tmp_path / "notes.txt"
    notes.write_text("hello", encoding="utf-8")
    assert delegate.build_context([str(notes)], max_chars=100)[1] == [
        {"path": "notes.txt", "chars": 5, "truncated": False}
    ]


def test_refuses_a_context_file_it_cant_read(tmp_path: pathlib.Path) -> None:
    """A file the user may not read is named in a usage error, not in a traceback."""
    locked = tmp_path / "locked.txt"
    locked.write_text("x", encoding="utf-8")
    locked.chmod(0)
    try:
        with pytest.raises(delegate.UsageError, match=r"Can't read .*/locked\.txt: Permission denied"):
            delegate.build_context([str(locked)], max_chars=100)
    finally:
        locked.chmod(0o600)


@pytest.mark.usefixtures("server")
def test_refuses_binary_context(tmp_path: pathlib.Path) -> None:
    """Binary files make no sense to a model and may be game data under another name."""
    binary = tmp_path / "blob.dat"
    binary.write_bytes(b"\x00\x01\x02")
    with pytest.raises(delegate.DelegationError, match="binary"):
        delegate.delegate("x", context_paths=[str(binary)])


def test_context_budget_truncates(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Context beyond the budget is cut, and the cut is marked for the model and the manifest."""
    monkeypatch.setattr(delegate, "REPO_ROOT", tmp_path)
    big = tmp_path / "big.txt"
    big.write_text("a" * 50, encoding="utf-8")
    text, manifest = delegate.build_context([str(big)], max_chars=10)
    assert "(TRUNCATED)" in text
    assert manifest == [{"path": "big.txt", "chars": 10, "truncated": True}]


def test_warnings_say_when_context_was_cut_to_fit() -> None:
    """A draft written from cut context may miss what the cut part said."""
    assert delegate._warnings("x = 1", 1, [{"truncated": False}, {"truncated": True}]) == [
        "Some context was truncated to fit the budget."
    ]
    assert delegate._warnings("x = 1", 1, [{"truncated": False}]) == []
    assert delegate._warnings("x = 1", 0, []) == ["No fenced code block found; saved the whole answer."]


def test_build_context_refuses_a_missing_file_and_a_directory(tmp_path: pathlib.Path) -> None:
    """A task sent without the context it names would be drafted blind."""
    with pytest.raises(delegate.DelegationError, match="Context file not found"):
        delegate.build_context([str(tmp_path / "missing.py")], 1000)

    with pytest.raises(delegate.DelegationError, match="is a directory"):
        delegate.build_context([str(tmp_path)], 1000)


def test_build_context_reads_a_relative_path_from_the_repository() -> None:
    """A task names its context from the repository's root, wherever it was started."""
    text, manifest = delegate.build_context(["tools/llm/delegate.py"], 20)
    assert manifest == [{"path": "tools/llm/delegate.py", "chars": 20, "truncated": True}]
    assert "===== FILE: tools/llm/delegate.py (TRUNCATED) =====" in text


def test_display_path_is_relative_inside_the_repository_only(tmp_path: pathlib.Path) -> None:
    """Paths inside the repository stay short; others stay whole, not mangled."""
    assert (
        delegate._display_path(delegate.REPO_ROOT / "tools" / "llm" / "delegate.py")
        == "tools/llm/delegate.py"
    )
    assert delegate._display_path(tmp_path / "notes.md") == (tmp_path / "notes.md").as_posix()


# ---------------------------------------------------------------------- answers


def test_strip_thinking_and_extract_multiple_blocks() -> None:
    """Every fenced block is kept, in order, without the reasoning in front."""
    raw = "<think>plan</think>```a\nX\n```\ntext\n```b\nY\n```"
    code, n = delegate.extract_code(delegate.strip_thinking(raw))
    assert (code, n) == ("X\nY\n", 2)


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        # Three backticks inside a line, as in a test's expected text, are code, not a fence (0496, round 2).
        (
            '```python\ncut = "## Code\\n```\\nx"\nassert cut\n```\n',
            'cut = "## Code\\n```\\nx"\nassert cut\n',
        ),
        # A longer fence holds a shorter one; only its own length or more closes it.
        ("````markdown\n```python\nx = 1\n```\n````\n", "```python\nx = 1\n```\n"),
        ("~~~\nx = 1\n```\ny = 2\n~~~\n", "x = 1\n```\ny = 2\n"),
        # Line endings inside the code are kept as they came.
        ("```\r\nx = 1\r\ny = 2\r\n```\r\n", "x = 1\r\ny = 2\n"),
    ],
)
def test_extract_code_finds_blocks_as_validation_does(answer: str, code: str) -> None:
    """The blocks extracted are the ones the validator counted, whatever backticks the code holds."""
    assert delegate.extract_code(answer) == (code, 1)


def test_strip_thinking_keeps_tags_the_answer_quotes() -> None:
    """Only a leading reasoning block is removed, never tags the answer itself contains."""
    answer = 'pattern = r"<think>.*?</think>"'
    assert delegate.strip_thinking(f"<think>\nplan\n</think>\n\n{answer}") == answer
    assert delegate.strip_thinking(answer) == answer


# ---------------------------------------------------------------------- command line


@pytest.mark.usefixtures("server")
def test_list_models() -> None:
    """The ids the server can serve."""
    assert delegate.list_models() == ["coder"]


@pytest.mark.usefixtures("server")
def test_list_models_shows_window_engine_slots_and_reasoning(capsys: pytest.CaptureFixture[str]) -> None:
    """Choosing a model for a task needs its window, its engine, its slots and its reasoning options."""
    assert delegate.main(["--list-models"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "coder  loaded  8192 of 262144 tokens  mlx-llm  4 slots"
        "  reasoning off/low/high/xhigh/on (default high)"
    ]


def test_list_models_without_a_maximum_or_options(
    server: FakeLMStudio, capsys: pytest.CaptureFixture[str]
) -> None:
    """A model that reports no maximum window or reasoning options is listed without them."""
    server.model = Model(max_context=None, options=(), parallel=1, engine="llama.cpp")
    delegate.main(["--list-models"])
    assert capsys.readouterr().out.splitlines() == ["coder  loaded  8192 tokens  llama.cpp  1 slot"]


def test_list_models_of_a_model_not_loaded(server: FakeLMStudio, capsys: pytest.CaptureFixture[str]) -> None:
    """A model that isn't loaded has no window, engine or slots to show."""
    server.model.loaded = False
    delegate.main(["--list-models"])
    assert capsys.readouterr().out.splitlines() == ["coder  not-loaded"]


def test_list_models_without_the_rest_api_lists_ids(
    server: FakeLMStudio, capsys: pytest.CaptureFixture[str]
) -> None:
    """A server with only the OpenAI API still lists its models' ids."""
    server.has_v0 = False
    delegate.main(["--list-models"])
    assert capsys.readouterr().out.splitlines() == ["coder"]


def test_cli_passes_the_reasoning_effort_on(server: FakeLMStudio, capsys: pytest.CaptureFixture[str]) -> None:
    """--reasoning-effort reaches the request."""
    assert delegate.main(["--task", "x", "--task-id", "t7", "--reasoning-effort", "low"]) == 0
    assert server.streamed("chat")[0].payload["reasoning_effort"] == "low"
    assert json.loads(capsys.readouterr().out)["reasoning_effort"] == "low"


def test_cli_refuses_an_unknown_reasoning_effort() -> None:
    """A misspelt effort is a usage error, not a silent fallback."""
    with pytest.raises(SystemExit) as exc:
        delegate.main(["--task", "x", "--reasoning-effort", "extreme"])
    assert exc.value.code == delegate.EXIT_BAD_ARGUMENTS


@pytest.mark.parametrize("flag", ["--retries", "--max-rounds", "--answer-attempts", "--expect-code-blocks"])
def test_negative_counts_are_a_usage_error(flag: str) -> None:
    """A negative count is a mistake, not a request for no limit."""
    with pytest.raises(SystemExit) as exc:
        delegate.main(["--task", "x", flag, "-1"])
    assert exc.value.code == delegate.EXIT_BAD_ARGUMENTS


def test_the_flags_reach_the_runner() -> None:
    """Each limit on the command line is the one the run keeps to."""
    args = delegate._parser().parse_args(
        [
            "--task",
            "x",
            "--max-tokens",
            "300",
            "--context-limit",
            "4096",
            "--answer-reserve",
            "700",
            "--max-rounds",
            "9",
            "--max-compactions",
            "2",
            "--max-recoveries",
            "3",
            "--answer-attempts",
            "4",
            "--timeout",
            "60",
            "--idle-timeout",
            "30",
            "--retries",
            "5",
            "--max-wait",
            "120",
            "--allow-reload",
            "--chat-only",
        ]
    )
    assert delegate._limits(args) == delegate.Limits(
        max_rounds=9,
        max_compactions=2,
        max_recoveries=3,
        answer_attempts=4,
        retries=5,
        max_wait=120,
        first_token_timeout=60,
        idle_timeout=30,
        answer_reserve=700,
        context_limit=4096,
        max_segment=300,
        allow_reload=True,
        raw=False,
    )


@pytest.mark.usefixtures("server")
def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    """0 for a listing and for a validated answer."""
    assert delegate.main(["--list-models"]) == 0
    assert "coder" in capsys.readouterr().out
    assert delegate.main(["--task", "x", "--task-id", "t3"]) == 0


def test_help_says_how_a_run_goes_and_what_its_exit_code_means(capsys: pytest.CaptureFixture[str]) -> None:
    """A script that calls the tool must learn from --help which failures the same command takes up."""
    with pytest.raises(SystemExit) as stopped:
        delegate.main(["--help"])
    assert stopped.value.code == 0
    out = capsys.readouterr().out
    assert "(default: 40)" in out
    assert "  # The same command again resumes the task where it stopped" in out
    # The examples' commands are shown as typed, over several lines.
    assert "  python3 tools/llm/delegate.py \\\n      --task-file .delegation/tasks/" in out
    assert "Exit codes: 0 a validated answer; 1 bad arguments" in out
    assert "run stopped by --max-rounds or --answer-attempts goes on when rerun with that limit raised" in out


def test_main_without_a_task_prints_usage_and_fails(capsys: pytest.CaptureFixture[str]) -> None:
    """A run with nothing to do must fail loudly, not print an empty result."""
    assert delegate.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("usage:")
    assert "[delegate] give --task, --task-file or --list-models" in captured.err


def test_main_reports_a_missing_context_file_as_an_error(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A task must not go out without the context it names."""
    missing = tmp_path / "missing.py"
    code = delegate.main(["--task", "x", "--model", "m", "--context", str(missing)])
    assert code == delegate.EXIT_BAD_ARGUMENTS
    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"[delegate] ERROR: Context file not found: {missing}" in captured.err


@pytest.mark.parametrize("argv", [["--task", "   "], ["--task", "x", "--expect-regex", "("]])
def test_main_exits_1_for_arguments_that_make_no_task(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Arguments that make no task exit 1, not 2, so that a caller can tell a bad request from a server that
    failed."""
    assert delegate.main(argv) == delegate.EXIT_BAD_ARGUMENTS
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[delegate] ERROR: " in captured.err


@pytest.mark.parametrize("name", ["folder", "blob.dat", "ra2.mix"])
def test_main_exits_1_for_context_it_cant_send(
    name: str, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A context path that is a directory, binary or refused exits 1, not 2: the server was never asked."""
    path = tmp_path / name
    if name == "folder":
        path.mkdir()
    elif name == "blob.dat":
        path.write_bytes(b"\x00\x01")
    else:
        path.write_text("x", encoding="utf-8")
    assert (
        delegate.main(["--task", "x", "--model", "m", "--context", str(path)]) == delegate.EXIT_BAD_ARGUMENTS
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[delegate] ERROR: " in captured.err


@pytest.mark.parametrize("content", [None, b"\xff\xfe"])
def test_main_exits_1_for_a_task_file_it_cant_read(
    content: bytes | None, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task file that is missing or isn't UTF-8 exits 1 with the reason, not with a traceback."""
    task = tmp_path / "task.md"
    if content is not None:
        task.write_bytes(content)
    assert delegate.main(["--task-file", str(task)]) == delegate.EXIT_BAD_ARGUMENTS
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[delegate] ERROR: Can't read the task file" in captured.err


@pytest.mark.parametrize("name", ["rulesmd.ini", "generated/extract/notes.md"])
def test_main_exits_1_for_a_task_file_of_game_data(
    name: str, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task file becomes the prompt, so the game's data is refused as a task as it is as context."""
    task = tmp_path / name
    task.parent.mkdir(parents=True, exist_ok=True)
    task.write_text("x", encoding="utf-8")
    assert delegate.main(["--task-file", str(task)]) == delegate.EXIT_BAD_ARGUMENTS
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[delegate] ERROR: Refusing to send the task file" in captured.err


def test_cli_names_a_task_after_its_file(
    server: FakeLMStudio, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task file's name is its id unless --task-id says otherwise, so its drafts are easy to find."""
    task = tmp_path / "0999-soldier.md"
    task.write_text("Write the test soldier", encoding="utf-8")
    assert delegate.main(["--task-file", str(task)]) == 0
    assert json.loads(capsys.readouterr().out)["task_id"] == "0999-soldier"
    assert (tmp_path / ".delegation" / "out" / "0999-soldier.txt").is_file()
    assert "Write the test soldier" in user_message(server)
