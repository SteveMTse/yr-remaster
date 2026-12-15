"""Tests for tools/llm/formats.py: the hand-rendered chat templates and the raw reply splitter.

A reply is resumed from a raw prompt only if our rendering is the server's to the character, so the renderings
are pinned here exactly as LM Studio 0.4.30 renders them (checked live: same prompt token counts).
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import formats
from formats import GEMMA4, QWEN4, ReplySplitter

SYSTEM = "You write code."
USER = "# TASK\nAdd 5 h 12 min to 14:37.\n"


@pytest.mark.parametrize(
    ("architecture", "expected"),
    [("qwen4exp", QWEN4), ("qwen4_moe", QWEN4), ("gemma4", GEMMA4), ("llama", None), ("", None)],
)
def test_format_for(architecture: str, expected: formats.PromptFormat | None) -> None:
    """Raw prompts are only built for architectures whose template we render ourselves."""
    assert formats.format_for(architecture) is expected


@pytest.mark.parametrize(
    ("effort", "word"), [("xhigh", "xhigh"), ("high", "high"), ("low", "low"), ("on", "high")]
)
def test_qwen4_renders_the_servers_prompt(effort: str, word: str) -> None:
    """Qwen4 gives the effort a system turn of its own and opens the reasoning in the generation prompt."""
    assert QWEN4.chat(SYSTEM, USER, effort) == (
        f"<|im_start|>system\nReasoning effort is set to {word}.<|im_end|>\n"
        f"<|im_start|>system\n{SYSTEM}<|im_end|>\n"
        f"<|im_start|>user\n{USER}<|im_end|>\n"
        "<|im_start|>assistant\n<think>"
    )


def test_qwen4_keeps_messages_as_they_are() -> None:
    """Qwen4's template doesn't trim: leading and trailing blanks are part of the prompt."""
    assert f"<|im_start|>user\n  {USER}\n\n<|im_end|>" in QWEN4.chat(SYSTEM, f"  {USER}\n\n", "high")


def test_gemma4_trims_messages_and_turns_thinking_on() -> None:
    """Gemma's template trims each message (a probe counted two tokens fewer without it)."""
    assert GEMMA4.chat(f" {SYSTEM}\n", f"\n{USER}\n\n", "on") == (
        f"<bos><|turn>system\n<|think|>\n{SYSTEM}<turn|>\n<|turn>user\n{USER.strip()}<turn|>\n<|turn>model\n"
    )


@pytest.mark.parametrize(
    ("fmt", "supported", "unsupported"),
    [(QWEN4, ("xhigh", "high", "low", "on"), ("off", "none", "medium")), (GEMMA4, ("on",), ("off", "high"))],
)
def test_supports(
    fmt: formats.PromptFormat, supported: tuple[str, ...], unsupported: tuple[str, ...]
) -> None:
    """Only efforts with a known rendering can be resumed raw."""
    assert all(fmt.supports(effort) for effort in supported)
    assert not any(fmt.supports(effort) for effort in unsupported)


@pytest.mark.parametrize("fmt", [QWEN4, GEMMA4])
def test_resume_prompts_extend_the_chat(fmt: formats.PromptFormat) -> None:
    """A resumed prompt is the chat prompt and the reply so far, nothing in between."""
    chat = fmt.chat(SYSTEM, USER, "on")
    assert fmt.in_reasoning(SYSTEM, USER, "on", "Step 1") == chat + fmt.reasoning_open + "Step 1"
    assert fmt.in_answer(SYSTEM, USER, "on", "Step 1", "The") == (
        chat + fmt.reasoning_open + "Step 1" + fmt.reasoning_close + "The"
    )


def test_markers() -> None:
    """The markers the splitter and the resumed prompts use."""
    assert (QWEN4.reasoning_open, QWEN4.reasoning_close, QWEN4.end_of_turn) == ("", "</think>", "<|im_end|>")
    assert (GEMMA4.reasoning_open, GEMMA4.reasoning_close, GEMMA4.end_of_turn) == (
        "<|channel>thought\n",
        "<channel|>",
        "<turn|>",
    )


@pytest.mark.parametrize(
    ("fmt", "stand_ins"),
    [
        (
            QWEN4,
            {
                "<|im_start|>": "<IM-START>",
                "<|im_end|>": "<IM-END>",
                "<think>": "<THINK>",
                "</think>": "<END-THINK>",
                "<tool_call>": "<TOOL-CALL>",
                "</function>": "<END-FUNCTION>",
                "<function=": "<FUNCTION=",
            },
        ),
        (
            GEMMA4,
            {
                "<|turn>": "<TURN-START>",
                "<turn|>": "<TURN-END>",
                "<|think|>": "<THINK>",
                "<|channel>": "<CHANNEL-START>",
                "<channel|>": "<CHANNEL-END>",
                "<bos>": "<BOS>",
                "<start_of_turn>": "<START-OF-TURN>",
            },
        ),
    ],
)
def test_control_tokens_are_spelt_as_stand_ins(fmt: formats.PromptFormat, stand_ins: dict[str, str]) -> None:
    """Text the model wrote goes back to it with each control token as a stand-in the server can't parse.

    Each end of a pair keeps a stand-in of its own, so the text still says which end it quoted.
    """
    for token, stand_in in stand_ins.items():
        assert fmt.defused(f"x = '{token}'") == f"x = '{stand_in}'", token
        assert not fmt.control_token.search(stand_in), stand_in


@pytest.mark.parametrize(
    ("fmt", "turn", "inside"),
    [
        (QWEN4, ["<|im_start|>", "<|im_end|>", "<|endoftext|>"], ["<think>", "</think>", "<tool_call>"]),
        (
            GEMMA4,
            ["<|turn>", "<turn|>", "<bos>", "<eos>", "<start_of_turn>", "<end_of_turn>"],
            ["<|think|>", "<|channel>", "<channel|>", "<pad>"],
        ),
    ],
)
def test_only_the_tokens_around_a_turn_bound_it(
    fmt: formats.PromptFormat, turn: list[str], inside: list[str]
) -> None:
    """A task quoting a turn's boundary can't be run; other control tokens are only spelt as stand-ins."""
    for token in turn:
        assert fmt.turn_token.search(f"x = '{token}'"), token
        assert fmt.control_token.fullmatch(token), token
    for token in inside:
        assert not fmt.turn_token.search(f"x = '{token}'"), token
    assert fmt.turn_token.search(fmt.end_of_turn)


@pytest.mark.parametrize("fmt", [QWEN4, GEMMA4])
def test_ordinary_text_is_sent_back_as_it_is(fmt: formats.PromptFormat) -> None:
    """Comparisons, pipes, tags that aren't the model's, and the stand-ins themselves are ordinary text."""
    for text in ("a < b", "x <| y", "<div>", "|> z", "plain", "", "<IM-END> and <END-THINK>"):
        assert fmt.defused(text) == text, text


# ---------------------------------------------------------------------- ReplySplitter


def split(fmt: formats.PromptFormat, pieces: list[str], *, in_answer: bool = False) -> tuple[str, str]:
    """The reasoning and answer that a reply arriving in `pieces` comes to."""
    splitter = ReplySplitter(fmt, in_answer=in_answer)
    reasoning, answer = "", ""
    for piece in pieces:
        r, a = splitter.feed(piece)
        reasoning, answer = reasoning + r, answer + a
    r, a = splitter.flush()
    return reasoning + r, answer + a


def test_the_close_marker_splits_reasoning_from_answer() -> None:
    """Text before the marker is reasoning, text after it answer."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    assert splitter.feed("abc</think>def") == ("abc", "def")
    assert splitter.in_answer


def test_a_marker_split_across_pieces_is_held_back() -> None:
    """Streamed text arrives in arbitrary pieces; a marker cut in two must still be found."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    assert splitter.feed("abc</th") == ("abc", "")
    assert splitter.feed("ink>def") == ("", "def")


def test_held_text_that_is_no_marker_comes_back() -> None:
    """Held-back text that turns out not to be a marker is reasoning after all, none of it lost."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    assert splitter.feed("a</t") == ("a", "")
    assert splitter.feed("x") == ("</tx", "")


def test_flush_returns_held_reasoning() -> None:
    """A reply that ends on what looked like the start of a marker keeps that text."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    splitter.feed("a</thi")
    assert splitter.flush() == ("</thi", "")


def test_the_end_of_turn_ends_the_answer() -> None:
    """Anything after the end of the turn isn't part of the answer."""
    splitter = ReplySplitter(QWEN4, in_answer=True)
    assert splitter.feed("ans<|im_end|>junk") == ("", "ans")
    assert splitter.feed("more") == ("", "")
    assert splitter.flush() == ("", "")


def test_an_end_of_turn_split_across_pieces() -> None:
    """The end of the turn is found when it arrives in two pieces too."""
    splitter = ReplySplitter(QWEN4, in_answer=True)
    assert splitter.feed("ans<|im_") == ("", "ans")
    assert splitter.feed("end|>") == ("", "")


def test_flush_returns_held_answer() -> None:
    """An answer that ends on what looked like the start of the end of turn keeps that text."""
    splitter = ReplySplitter(QWEN4, in_answer=True)
    assert splitter.feed("ans<|im") == ("", "ans")
    assert splitter.flush() == ("", "<|im")


def test_a_splitter_started_in_the_answer() -> None:
    """A resumed answer is answer from its first character."""
    splitter = ReplySplitter(QWEN4, in_answer=True)
    assert splitter.feed("x") == ("", "x")


def test_an_end_of_turn_in_the_reasoning_ends_the_reply() -> None:
    """A model that ends its turn while reasoning has no answer, and the marker isn't reasoning."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    assert splitter.feed("Step 1<|im_end|>junk") == ("Step 1", "")
    assert not splitter.in_answer
    assert splitter.feed("more") == ("", "")


def test_an_end_of_turn_split_in_the_reasoning() -> None:
    """The end of the turn is held back in the reasoning too, until it is clear what it is."""
    splitter = ReplySplitter(QWEN4, in_answer=False)
    assert splitter.feed("Step 1<|im") == ("Step 1", "")
    assert splitter.feed("_end|>") == ("", "")
    assert splitter.feed("x") == ("", "")


def test_gemma_markers() -> None:
    """Gemma's channel and turn markers split its replies the same way."""
    assert split(GEMMA4, ["r<channel|>a<turn|>z"]) == ("r", "a")
    assert split(GEMMA4, ["r<chan", "nel|>a<tu", "rn|>z"]) == ("r", "a")


REPLIES = [
    "plain reasoning without any marker",
    "think</think>answer",
    "think</think>answer<|im_end|>",
    "think</think>answer<|im_end|>trailing",
    "a</t not a marker </th either</think>b <|im not the end",
    "<</think><<|im_end|>",
    "stopped early<|im_end|>junk</think>never",
    "",
]


@pytest.mark.parametrize("reply", REPLIES)
def test_piece_size_doesnt_matter(reply: str) -> None:
    """However the stream cuts a reply into pieces, it splits the same."""
    whole = split(QWEN4, [reply])
    assert split(QWEN4, list(reply)) == whole
    for size in (2, 3, 5):
        assert split(QWEN4, [reply[i : i + size] for i in range(0, len(reply), size)]) == whole


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("plain reasoning without any marker", ("plain reasoning without any marker", "")),
        ("think</think>answer<|im_end|>trailing", ("think", "answer")),
        (
            "a</t not a marker </th either</think>b <|im not the end",
            ("a</t not a marker </th either", "b <|im not the end"),
        ),
        ("<</think><<|im_end|>", ("<", "<")),
        ("stopped early<|im_end|>junk</think>never", ("stopped early", "")),
    ],
)
def test_replies_split_where_their_markers_are(reply: str, expected: tuple[str, str]) -> None:
    """Near-misses of a marker stay text; the first real marker decides."""
    assert split(QWEN4, [reply]) == expected
