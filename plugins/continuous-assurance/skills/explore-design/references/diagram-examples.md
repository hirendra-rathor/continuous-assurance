# Exploring the line counter

A command-line user asks, “I piped two lines to `lines -`. Why didn't I get
`2`?” In this illustrative starting design, the CLI treats every input argument
as a filename. With no file named `-`, the CLI reports a file-open error without
a count. The two piped lines remain unread. The shell supplies the argument and
standard input. The working directory also contains `two.txt` with two lines.

## Six-perspective overview

![The command-line user needs a line count. The current filename rule directs the shell's dash argument through the CLI and input router to a named file. The example's two-line named-file check expects 2. The piped case has no specified test.](../assets/expanded-summary.svg)

The user wants to know how many lines the text contains without altering it.
The current capability counts lines in a named file. Each argument selects a
filename, including the literal `-`. The named-file check
exercises that capability with `two.txt`. Its assertion says nothing about
counting text from a pipe.

## Collaboration

![The shell starts the CLI with a dash and two piped lines. The input router tries to open a file named dash. The open fails before the line counter runs. With two.txt the router opens the file, the counter returns 2, and the router closes its file.](../assets/collaboration.svg)

With `-`, the router tries to open the file named `-`. The missing file causes
the open to fail before the counter receives a stream. The two piped lines
remain unread. If that filename existed, the router would count its contents.
With `two.txt`, the same router opens the file, passes the stream to the
counter, and closes it after counting. The CLI reports `2`.

These are the premises of the worked example. In a repository exploration,
cite the argument handling, input selection, and test assertion at the revision
under discussion.
