# Proposal diagram examples

Let callers pass `-` to count lines in piped text while preserving the existing behavior for named files.
In both line-counter examples, the command-line user pipes two lines to `lines -`.
The working directory contains the two-line file `two.txt` and no file named `-`.

## Expanded summary

![The command-line user wants to count lines without altering the text and runs the CLI through the shell. Gray marks that intention and the named-file check. Blue marks the routing change that would let a dash select standard input. Green marks the borrowed stream and new checks that two piped lines count as 2 and the stream stays open.](../assets/expanded-summary.svg)

The intention is to learn how many lines a text contains without altering it.
The input router currently treats every argument as a file path. Interpreting
`-` as standard input lets the same counter read a pipeline. A two-line pipe
and a two-line named file should each produce a count of two. Both counts
could be correct even if the router closed the caller's stream.

The overview connects the command-line user to the shell that supplies the
stream and the CLI that consumes it. Today the router tries to open a file
named `-` and fails before counting. The input-selection rule constrains the
choice of source by reserving `-` for standard input. A caller could still
name the literal file as `./-`. The borrowing rule protects the caller's control of the
stream by requiring it to stay open after counting.

## Implementation collaboration

![The shell launches the CLI, which asks the input router for a stream. The router opens a named file or borrows stdin and passes the stream to the line counter. Gray marks existing context, blue marks changed routing, and green marks the new borrowed input.](../assets/collaboration.svg)

The same counter can read either stream. The router chooses the source and closes a file it opens. A focused test can supply a readable stream for `-`, call the router and confirm that the stream remains open afterward. The author would run both this check and the CLI checks to verify the proposal's separate promises.

## Stream ownership

After counting two lines from `-`, what should happen when the caller next
reads from the same stream?

| Who closes the supplied stream? | What does the caller observe after the count? |
| --- | --- |
| The router closes every input it counts. | The next read fails because the stream is closed. |
| The router borrows the stream and leaves it open. | The next read reports end of input. The caller can still close the stream itself. |

I recommend borrowing standard input because the caller supplied it and
controls its lifetime. The router still closes a named file it opens itself.

Use the [diagram guide](diagrams.md) for layout and rendering. Choose subjects from the system under review and give each relationship a meaning the reader can verify.
