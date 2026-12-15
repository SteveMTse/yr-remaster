"""The chat templates of our local models, rendered by hand so that a reply can be resumed mid-way.

LM Studio's /v1/completions sends a prompt to the model as it is, with no chat template. Rendering the
template ourselves lets a reply that stopped mid-reasoning continue from the token where it stopped, and lets
us close the reasoning ourselves to ask for the answer (docs/design/llm-continuation.md). A rendering is
trusted only after the server has counted the same prompt tokens for it as for its own rendering of the same
chat.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class PromptFormat:
    """One chat template, for a system and a user message, up to where the model's reply begins."""

    name: str
    architectures: frozenset[str]
    # What the model writes to open its reasoning, where the prompt doesn't already end with it.
    reasoning_open: str
    reasoning_close: str
    # Ends the model's turn. The MLX engine shows it in a raw reply's text; llama.cpp drops it.
    end_of_turn: str
    # Text that would read as a control token: a prompt holding it can't be rendered by hand safely.
    control_token: re.Pattern[str]
    # The control tokens that start or end a turn. The server parses them even inside a message, so a task
    # quoting one reaches the model cut there, and a model writing one back ends its reply on it.
    turn_token: re.Pattern[str]
    # How each reasoning option LM Studio offers renders into the template.
    effort_words: Mapping[str, str]
    render_chat: Callable[[str, str, str], str]

    def supports(self, effort: str) -> bool:
        """True when replies at this reasoning option can be rendered (and so resumed)."""
        return effort in self.effort_words

    def chat(self, system: str, user: str, effort: str) -> str:
        """The prompt the server builds for this chat, ending where the model's reply begins."""
        return self.render_chat(system, user, self.effort_words[effort])

    def in_reasoning(self, system: str, user: str, effort: str, reasoning: str) -> str:
        """A prompt that resumes the reply inside its reasoning, after `reasoning`."""
        return self.chat(system, user, effort) + self.reasoning_open + reasoning

    def in_answer(self, system: str, user: str, effort: str, reasoning: str, answer: str) -> str:
        """A prompt that resumes the reply in its answer, after `reasoning` closed and `answer` so far."""
        return self.in_reasoning(system, user, effort, reasoning) + self.reasoning_close + answer

    def defused(self, text: str) -> str:
        """`text` with each of the model's control tokens in it spelt as a stand-in: <|im_end|> as <IM-END>.

        The server parses control tokens even inside a message, so text the model wrote that quotes one would
        come back to it cut there, or as the end of its turn. No stand-in reads as a token.
        """
        return self.control_token.sub(_stand_in, text)


def _stand_in(match: re.Match[str]) -> str:
    """The stand-in for one control token: its name in capitals, and which end of a pair it is."""
    token = match.group(0)
    name = token.strip("<>/|=").upper().replace("_", "-")
    if token.startswith("</"):
        name = f"END-{name}"
    elif token.startswith("<|") and not token.endswith("|>"):
        name = f"{name}-START"
    elif token.endswith("|>") and not token.startswith("<|"):
        name = f"{name}-END"
    return f"<{name}=" if token.endswith("=") else f"<{name}>"


def _qwen4_chat(system: str, user: str, effort_word: str) -> str:
    return (
        f"<|im_start|>system\nReasoning effort is set to {effort_word}.<|im_end|>\n"
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        "<|im_start|>assistant\n<think>"
    )


def _gemma4_chat(system: str, user: str, effort_word: str) -> str:
    # The template trims each message.
    system, user = system.strip(), user.strip()
    return f"<bos><|turn>system\n{effort_word}{system}<turn|>\n<|turn>user\n{user}<turn|>\n<|turn>model\n"


# Qwen4's template puts the effort in a system line of its own, and its generation prompt opens the reasoning.
# LM Studio's "on" leaves the template's default, which is "high".
QWEN4 = PromptFormat(
    name="qwen4",
    architectures=frozenset({"qwen4exp", "qwen4_moe"}),
    reasoning_open="",
    reasoning_close="</think>",
    end_of_turn="<|im_end|>",
    control_token=re.compile(r"<\|[a-z_]+\|>|</?think>|</?tool_call>|</?function[=>]|</?parameter[=>]"),
    turn_token=re.compile(r"<\|(?:im_start|im_end|endoftext)\|>"),
    effort_words={"xhigh": "xhigh", "high": "high", "low": "low", "on": "high"},
    render_chat=_qwen4_chat,
)

# Gemma 4 turns thinking on with a token at the start of the system turn, and thinks in a "thought" channel.
GEMMA4 = PromptFormat(
    name="gemma4",
    architectures=frozenset({"gemma4"}),
    reasoning_open="<|channel>thought\n",
    reasoning_close="<channel|>",
    end_of_turn="<turn|>",
    control_token=re.compile(r"<\|[a-z_]+\|?>|<[a-z_]+\|>|<(?:bos|eos|pad)>|<(?:start|end)_of_turn>"),
    turn_token=re.compile(r"<\|turn>|<turn\|>|<(?:bos|eos)>|<(?:start|end)_of_turn>"),
    effort_words={"on": "<|think|>\n"},
    render_chat=_gemma4_chat,
)

FORMATS = (QWEN4, GEMMA4)


def format_for(architecture: str) -> PromptFormat | None:
    """The format of a model's architecture as LM Studio names it, or None when we have none for it."""
    return next((f for f in FORMATS if architecture in f.architectures), None)


class ReplySplitter:
    """Splits raw reply text, arriving in pieces, into reasoning and answer at the reasoning's close marker.

    A marker may arrive split across pieces, so up to its length less one character is held back until it is
    clear whether the marker follows. A visible end-of-turn marker ends the reply, in its answer or its
    reasoning, and is dropped with anything after it.
    """

    def __init__(self, fmt: PromptFormat, *, in_answer: bool) -> None:
        self._fmt = fmt
        self._held = ""
        self._ended = False
        self.in_answer = in_answer

    def feed(self, text: str) -> tuple[str, str]:
        """(reasoning, answer) that `text` adds, as far as can be told yet."""
        if self._ended:
            return "", ""
        text = self._held + text
        self._held = ""
        if self.in_answer:
            return "", self._answer_part(text, final=False)
        close, end = self._fmt.reasoning_close, self._fmt.end_of_turn
        index, stop = text.find(close), text.find(end)
        if stop >= 0 and (index < 0 or stop < index):
            # The reply ended inside its reasoning, without an answer.
            self._ended = True
            return text[:stop], ""
        if index >= 0:
            self.in_answer = True
            return text[:index], self._answer_part(text[index + len(close) :], final=False)
        keep = max(_partial_suffix(text, close), _partial_suffix(text, end))
        self._held = text[len(text) - keep :] if keep else ""
        return text[: len(text) - keep], ""

    def flush(self) -> tuple[str, str]:
        """What is still held back, once the reply has ended."""
        text, self._held = self._held, ""
        if self.in_answer:
            return "", self._answer_part(text, final=True)
        return text, ""

    def _answer_part(self, text: str, *, final: bool) -> str:
        end = self._fmt.end_of_turn
        index = text.find(end)
        if index >= 0:
            self._ended = True
            return text[:index]
        if not final:
            keep = _partial_suffix(text, end)
            if keep:
                self._held = text[len(text) - keep :]
                return text[: len(text) - keep]
        return text


def _partial_suffix(text: str, marker: str) -> int:
    """How many trailing characters of `text` could be the start of `marker`."""
    for size in range(min(len(marker) - 1, len(text)), 0, -1):
        if marker.startswith(text[-size:]):
            return size
    return 0
