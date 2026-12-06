#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2019-2026 Fonic <https://github.com/fonic>
# SPDX-FileCopyrightText: 2026 Roy Wright
#
# SPDX-License-Identifier: MIT

# -------------------------------------------------------------------------
#                                                                         -
#  Python Module Argument Parser                                          -
#                                                                         -
#  Created by Fonic <https://github.com/fonic>                            -
#  Date: 06/20/19 - 04/03/24                                              -
#  https://gist.github.com/fonic/fe6cade2e1b9eaf3401cc732f48aeebd
#                                                                        -
# -------------------------------------------------------------------------

from __future__ import annotations

import argparse
import itertools
import os
import shutil
import sys
import textwrap
from typing import TYPE_CHECKING, Any, Never

if TYPE_CHECKING:
    from _typeshed import SupportsWrite

SUPPRESS = argparse.SUPPRESS


_BOOLEAN_ACTIONS = ("store_true", "store_false")


def _has_text(value: Any) -> bool:
    """Return True if value is neither empty nor whitespace only."""
    return value != "" and not str.isspace(value)


def _quote(value: Any) -> str:
    """Quote strings, convert other values with str()."""
    return f"'{value}'" if isinstance(value, str) else str(value)


def _is_positional(args: tuple[Any, ...]) -> bool:
    """Positional: no name at all, or a single name not starting with '-'."""
    if len(args) == 0:
        return True
    if len(args) != 1:
        return False
    return isinstance(args[0], str) and not args[0].startswith("-")


def _is_boolean_action(argument: dict[str, Any]) -> bool:
    """Return True if the argument uses a store_true/store_false action."""
    return "action" in argument and argument["action"] in _BOOLEAN_ACTIONS


def _value_name(argument: dict[str, Any]) -> str | None:
    """Return the displayed value name of an option (metavar or DEST), if any."""
    if "metavar" in argument:
        return f"{argument['metavar']}"
    if "dest" in argument:
        return str(argument["dest"].upper())
    return None


def _option_usage(option: dict[str, Any]) -> str:
    """Format an option for the usage line."""
    flags = str.join("|", option["flags"])
    if _is_boolean_action(option):
        return f"[{flags}]"
    value_name = _value_name(option)
    if value_name is None:
        return f"[{flags}]"
    return f"[{flags} {value_name}]"


def _option_left(option: dict[str, Any]) -> str:
    """Format the left side (flags with value name) of an option for help."""
    if _is_boolean_action(option):
        return str.join(", ", option["flags"])
    value_name = _value_name(option)
    if value_name is None:
        return str.join(", ", option["flags"])
    return str.join(", ", [f"{item} {value_name}" for item in option["flags"]])


def _positional_usage(positional: dict[str, Any]) -> str:
    """Format a positional for the usage line."""
    if "metavar" in positional:
        return f"{positional['metavar']}"
    return f"{positional['name']}"


def _join_columns(left: list[str], right: list[str], outtmp: str) -> list[str]:
    """Combine left and right column lines using the output template."""
    return [outtmp % pair for pair in itertools.zip_longest(left, right, fillvalue="")]


def _wrap_lines(text: str, wrapper: textwrap.TextWrapper) -> list[str]:
    """Wrap each line of text separately, preserving empty lines."""
    lines: list[str] = []
    for line in text.split("\n"):
        lines.extend(wrapper.wrap(line) if line else [""])
    return lines


def _fill_lines(text: str, wrapper: textwrap.TextWrapper) -> list[str]:
    """Fill each line of text separately, preserving empty lines."""
    return [wrapper.fill(line) if line else "" for line in text.split("\n")]


# ArgumentParser class providing custom help/usage output
class CustomArgumentParser(argparse.ArgumentParser):
    # Expose argparse.SUPPRESS as a class attribute for convenience
    SUPPRESS = argparse.SUPPRESS

    # Position of 'width' argument: https://www.python.org/dev/peps/pep-3102/
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # At least self.positionals + self.options need to be initialized before calling
        # __init__() of parent class, as argparse.ArgumentParser.__init__() defaults to
        # 'add_help=True', which results in call of add_argument("-h", "--help", ...)
        self.program: dict[str, Any] = dict(kwargs)
        self.positionals: list[dict[str, Any]] = []
        self.options: list[dict[str, Any]] = []
        self.width: int = shutil.get_terminal_size().columns or 80
        super().__init__(*args, **kwargs)

    def _record_argument(self, args: tuple[Any, ...], kwargs: dict[str, Any], *, strict_dest: bool) -> None:
        """Track an added argument in self.positionals or self.options.

        Positional: argument with only one name not starting with '-' provided as
        positional argument to method -or- no name and only a 'dest=' argument.
        Option: argument with one or more flags starting with '-'.
        """
        argument: dict[str, Any] = dict(kwargs)
        if not _is_positional(args):
            argument["flags"] = list(args)
            self.options.append(argument)
            return
        if len(args) > 0:
            argument["name"] = args[0]
        else:
            argument["name"] = argument["dest"] if strict_dest else argument.get("dest", "")
        self.positionals.append(argument)

    def add_argument_group(self, *args: Any, **kwargs: Any) -> argparse._ArgumentGroup:
        """Override to return a group that tracks arguments in our lists."""
        group = super().add_argument_group(*args, **kwargs)
        # Wrap the group's add_argument method to track arguments
        original_add_argument = group.add_argument

        def wrapped_add_argument(*arg_args: Any, **arg_kwargs: Any) -> argparse.Action:
            action = original_add_argument(*arg_args, **arg_kwargs)
            self._record_argument(arg_args, arg_kwargs, strict_dest=False)
            return action

        group.add_argument = wrapped_add_argument  # type: ignore[method-assign]
        return group

    def add_argument(self, *args: Any, **kwargs: Any) -> argparse.Action:
        action = super().add_argument(*args, **kwargs)
        self._record_argument(args, kwargs, strict_dest=True)
        return action

    def _column_widths(self, lmaxlen: int, spacing: int) -> tuple[int, int]:
        """Determine widths for left and right columns.

        Limit width of left part to a maximum of self.width / 2 - spacing. Use
        max() to prevent negative values.
        """
        lwidth = lmaxlen
        rwidth = max(0, self.width - lwidth - spacing)
        if lwidth > int(self.width / 2) - spacing:
            lwidth = max(0, int(self.width / 2) - spacing)
            rwidth = int(self.width / 2)
        return lwidth, rwidth

    def _program_text(self, key: str) -> str | None:
        """Return program[key] if present and not blank, else None."""
        if key in self.program and _has_text(self.program[key]):
            return str(self.program[key])
        return None

    def _format_user_usage(self) -> str:
        """Format the user-defined usage message."""
        prefix = "Usage: "
        wrapper = textwrap.TextWrapper(width=self.width)
        wrapper.initial_indent = prefix
        wrapper.subsequent_indent = len(prefix) * " "
        if not _has_text(self.program["usage"]):
            return wrapper.fill("No usage information available")
        return wrapper.fill(self.program["usage"])

    def _prog_name(self) -> str:
        """Determine the program name to display in the usage message."""
        prog = self._program_text("prog")
        if prog is not None:
            return prog
        if _has_text(sys.argv[0]):
            return os.path.basename(sys.argv[0])
        return "script.py"

    def format_usage(self) -> str:
        # Use user-defined usage message
        if "usage" in self.program:
            return self._format_user_usage()

        # Generate usage message from known arguments: determine what to display
        # left and right
        left1: str = "Usage: "
        left2: str = self._prog_name()
        arglist: list[str] = [_option_usage(option) for option in self.options]
        arglist += [_positional_usage(positional) for positional in self.positionals]
        right: str = str.join(" ", arglist)

        # Determine width for left and right parts, define output template.
        # -1: trailing space (spacing between left and right parts), see template
        lwidth, rwidth = self._column_widths(len(left1) + len(left2), 1)
        outtmp: str = "%-" + str(lwidth) + "s %s"

        # Wrap text for left and right parts, split into separate lines
        wrapper = textwrap.TextWrapper(width=lwidth)
        wrapper.initial_indent = left1
        wrapper.subsequent_indent = len(left1) * " "
        left: list[str] = wrapper.wrap(left2)
        right_wrapped: list[str] = textwrap.TextWrapper(width=rwidth).wrap(right)

        # Return usage message as single string
        return str.join("\n", _join_columns(left, right_wrapped, outtmp))

    def _format_argument_left(self, argument: dict[str, Any]) -> str:
        """Format the left side (flags/name) of an argument."""
        if "flags" not in argument:  # Positional
            return str(argument["metavar"]) if ("metavar" in argument) else str(argument["name"])
        return _option_left(argument)

    def _format_argument_right(self, argument: dict[str, Any]) -> str:
        """Format the right side (help text) of an argument."""
        return self._help_text(argument) + self._choices_text(argument) + self._default_text(argument)

    @staticmethod
    def _help_text(argument: dict[str, Any]) -> str:
        """Return the help text of an argument or a placeholder."""
        if "help" in argument and _has_text(argument["help"]):
            return str(argument["help"])
        return "No help available"

    @staticmethod
    def _choices_text(argument: dict[str, Any]) -> str:
        """Return the choices suffix of an argument, if any."""
        if "choices" not in argument or len(argument["choices"]) == 0:
            return ""
        return " (choices: {})".format(str.join(", ", (_quote(item) for item in argument["choices"])))

    @staticmethod
    def _default_text(argument: dict[str, Any]) -> str:
        """Return the default suffix of an argument, if any."""
        if "default" not in argument or argument["default"] == argparse.SUPPRESS:
            return ""
        return f" (default: {_quote(argument['default'])})"

    def _prepare_arguments_for_display(self) -> tuple[int, int]:
        """Prepare all arguments with left/right formatting and return max lengths."""
        lmaxlen = 0
        rmaxlen = 0
        for argument in self.positionals + self.options:
            argument["left"] = self._format_argument_left(argument)
            argument["right"] = self._format_argument_right(argument)
            lmaxlen = max(lmaxlen, len(argument["left"]))
            rmaxlen = max(rmaxlen, len(argument["right"]))
        return lmaxlen, rmaxlen

    def _wrap_arguments(self, lwidth: int, rwidth: int) -> None:
        """Wrap argument text to fit within specified widths."""
        lwrapper = textwrap.TextWrapper(width=lwidth)
        rwrapper = textwrap.TextWrapper(width=rwidth)
        for argument in self.positionals + self.options:
            argument["left"] = lwrapper.wrap(argument["left"])
            argument["right"] = _wrap_lines(argument["right"], rwrapper)

    def _add_arguments_to_output(
        self, output: list[str], arguments: list[dict[str, Any]], title: str, outtmp: str
    ) -> None:
        """Add formatted arguments to output list."""
        if len(arguments) == 0:
            return
        output.append("")
        output.append(title)
        for argument in arguments:
            output.extend(_join_columns(argument["left"], argument["right"], outtmp))

    def format_help(self) -> str:
        output: list[str] = []
        dewrapper = textwrap.TextWrapper(width=self.width)

        # Add usage message
        output.append(self.format_usage())

        # Add description if present
        description = self._program_text("description")
        if description is not None:
            output.append("")
            output.append(dewrapper.fill(description))

        # Prepare arguments and calculate widths
        lmaxlen, _rmaxlen = self._prepare_arguments_for_display()
        lwidth, rwidth = self._column_widths(lmaxlen, 4)
        outtmp = "  %-" + str(lwidth) + "s  %s"

        # Wrap text for display
        self._wrap_arguments(lwidth, rwidth)

        # Add arguments to output
        self._add_arguments_to_output(output, self.positionals, "Positionals:", outtmp)
        self._add_arguments_to_output(output, self.options, "Options:", outtmp)

        # Add epilog if present
        epilog = self._program_text("epilog")
        if epilog is not None:
            output.append("")
            output.extend(_fill_lines(epilog, dewrapper))

        return str.join("\n", output)

    # Method redefined as format_usage() does not return a trailing newline like
    # the original does
    def print_usage(self, file: SupportsWrite[str] | None = None) -> None:
        if file is None:
            file = sys.stdout
        file.write(self.format_usage() + "\n")
        # file.flush()

    # Method redefined as format_help() does not return a trailing newline like
    # the original does
    def print_help(self, file: SupportsWrite[str] | None = None) -> None:
        if file is None:
            file = sys.stdout
        file.write(self.format_help() + "\n")
        # file.flush()

    def error(self, message: str) -> Never:
        sys.stderr.write(self.format_usage() + "\n")
        sys.stderr.write((f"Error: {message}") + "\n")
        sys.exit(2)


# -------------------------------------
#                                     -
#  Demo                               -
#                                     -
# -------------------------------------

# Demonstrate module usage and features if run directly
if __name__ == "__main__":
    # Create CustomArgumentParser
    parser = CustomArgumentParser(
        description="Description message displayed after usage and before positional arguments and options.\n"
        "Can be used to describe the application in a short summary. Optional, omitted if empty.",
        epilog="Epilog message displayed at the bottom after everything else. "
        "Can be used to provide additional information, e.g. license, contact details, copyright etc. Optional, "
        "omitted if empty.",
        argument_default=argparse.SUPPRESS,
        allow_abbrev=False,
        add_help=False,
    )

    # Add options
    parser.add_argument(
        "-c", "--config-file", action="store", dest="config_file", metavar="FILE", type=str, default="config.ini"
    )
    parser.add_argument(
        "-d",
        "--database-file",
        action="store",
        dest="database_file",
        metavar="file",
        type=str,
        help="SQLite3 database file to read/write",
        default="database.db",
    )
    parser.add_argument(
        "-l",
        "--log-file",
        action="store",
        dest="log_file",
        metavar="file",
        type=str,
        help="File to write log to",
        default="debug.log",
    )
    parser.add_argument(
        "-t", "--threads", action="store", dest="threads", type=int, help="Number of threads to spawn", default=3
    )
    parser.add_argument(
        "-p",
        "--port",
        action="store",
        dest="port",
        type=int,
        help="TCP port to listen on for access to the web interface",
        choices=[80, 8080, 8081],
        default=8080,
    )
    parser.add_argument(
        "--max-downloads",
        action="store",
        dest="max_downloads",
        metavar="value",
        type=int,
        help="Maximum number of concurrent downloads",
        default=5,
    )
    parser.add_argument(
        "--download-timeout",
        action="store",
        dest="download_timeout",
        metavar="value",
        type=int,
        help="Download timeout in seconds",
        default=120,
    )
    parser.add_argument(
        "--max-requests",
        action="store",
        dest="max_requests",
        metavar="value",
        type=int,
        help="Maximum number of concurrent requests",
        default=10,
    )
    parser.add_argument(
        "--request-timeout",
        action="store",
        dest="request_timeout",
        metavar="value",
        type=int,
        help="Request timeout in seconds",
        default=60,
    )
    parser.add_argument(
        "--output-facility",
        action="store",
        dest="output_facility",
        metavar="value",
        type=str.lower,
        choices=["stdout", "stderr"],
        help="Output facility to use for console output",
        default="stdout",
    )
    parser.add_argument(
        "--log-level",
        action="store",
        dest="log_level",
        metavar="VALUE",
        type=str.lower,
        choices=["debug", "info", "warning", "error", "critical"],
        help="Log level to use",
        default="info",
    )
    parser.add_argument(
        "--use-color",
        action="store",
        dest="use_color",
        metavar="value",
        type=bool,
        help="Colorize console output",
        default=True,
    )
    parser.add_argument("--log-template", action="store", dest="log_template", metavar="value", type=str)
    parser.add_argument(
        "-s",
        "--some-option",
        action="store",
        dest="some_option",
        metavar="VALUE",
        type=str,
        help="Some fancy option with miscellaneous choices",
        choices=[123, "foobar", False],
    )
    parser.add_argument("-h", "--help", action="help", help="Display this message")

    # Add positionals
    parser.add_argument("input_url", action="store", metavar="URL", type=str, help="URL to download from")
    parser.add_argument("output_file", action="store", metavar="DEST", type=str, help="File to save download as")

    # Parse command line
    args = parser.parse_args()
