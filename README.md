# Continuous Assurance

[![Validation on main](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml/badge.svg?branch=main&event=push)](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml?query=branch%3Amain+event%3Apush)

Continuous Assurance is a toolkit for teams that design, build, and deploy software with coding assistants. It lets you create and maintain a **Design Graph** that connects domain requirements to a system’s architecture, components, and tests. With the included skills, your coding assistant can propose a design in graph form and refine it with you before implementation.

To build a system model or explore a Design Graph, start with the [toolkit documentation](docs/README.md).

## Contents

1. **[Design Graph](#1-design-graph)**
2. **[Design Proposal and Explore Design skills](#2-design-proposal-and-explore-design-skills)**
3. **[See the skills in action](#3-see-the-skills-in-action)**
4. **[Install and update the skills](#4-install-and-update-the-skills)**
   - [4.1. Using your coding assistant](#41-using-your-coding-assistant)
   - [4.2. Using the command line](#42-using-the-command-line)
5. **[Using the skills](#5-using-the-skills)**
6. **[Try the skills on different codebases](#6-try-the-skills-on-different-codebases)**
7. **[Understand the design method](#7-understand-the-design-method)**

[Privacy and support](#privacy-and-support) · [License](#license)

## 1. Design Graph

The coding assistant uses the **Design Graph** skill to build and maintain a graph from your repository’s code, tests, and documentation.

The graph can be explored visually in **Design Explorer**. The assistant can query it through the MCP server included in the toolkit.

[Flask](https://github.com/pallets/flask) is an open-source Python framework for building applications that handle web requests. The design graph below shows the domain participants and what each needs from Flask. Both deterministic and agentic applications can efficiently query individual facets of the graph to help teams refine the system’s design.

[![Flask domain graph linking the application author and the web requester to the same HTTP response goal. Open the full-size screenshot.](assets/design-graph-domain.png)](assets/design-graph-domain.png?raw=true)

[Get started with Design Graph](docs/README.md) · [Build and maintain a graph](docs/modeling-skills.md) · [Explore a connection](apps/design-explorer/operations.md#inspect-a-connection)

<a name="design-proposal-and-explore-design-skills"></a>
<a name="1-design-proposal-and-explore-design-skills"></a>

## 2. Design Proposal and Explore Design skills

**Design Proposal** helps you decide how a system should change before implementation. Its overview is a design graph that connects the user’s goals to the rules, components, interfaces, and system state affected by the change. The assistant proposes tests and links them to the domain requirements and design elements they cover. Reviewers can then assess whether the tests are sufficient. Collaboration diagrams show how the components would work together.

**Explore Design** explains how a system works today. Ask what a caller sees when an operation fails or who depends on a particular rule. By default, the assistant draws a design graph for that behavior and shows how the components interact. It cites the evidence and identifies open questions.

Both skills can draw these diagrams directly from your repository. With the **Continuous Assurance MCP** plugin, they also consult an existing design graph when available and check it against the current code.

<a name="see-the-skills-in-action"></a>
<a name="2-see-the-skills-in-action"></a>

## 3. See the skills in action

See how **Explore Design** explains [why a line counter ignores piped input](plugins/continuous-assurance/skills/explore-design/references/diagram-examples.md), or follow the **Design Proposal** example below.

### Reading Shelf

A developer asked for a full-stack application where readers could save articles, keep notes, and track their reading progress. Claude Code used the **Design Proposal** skill to plan how to build it.

```text
I would like to develop a full-stack application called Reading Shelf. When I
come across an article I want to read later, I’d like to paste in the link,
give it a title, and save it. Then, when I have time to read, I can open my
library and click the title to get back to the original article.

I often forget why I saved something, so I’d like a place to leave myself a
note. One note per article is plenty, as long as I can edit it later. I’d also
like to keep track of what I’ve started reading. I think “To read”, “Reading”,
and “Read” would cover it. If I leave a note and mark an article “Reading”,
I’d expect to see that note and status again after I restart the app.

I’d like to use Flask to serve the page and a JSON API. Plain HTML, CSS, and
JavaScript are fine for the page, and I’d like to keep my library in a local
SQLite database.

Give me a design proposal.
```

#### Design overview

Claude Code’s design graph for Reading Shelf connects the reader’s goals to the proposed architecture and the tests that would verify the application’s behavior.

![Reading Shelf design overview connecting the reader’s goals to the proposed link rule, API, SQLite table, and tests.](assets/reading-shelf/milestone-1/overview.svg)

#### Component collaboration

For the detailed design, Claude Code showed how the library page calls the Flask API, which uses the library store to save articles to SQLite and read them back.

![Reading Shelf collaboration diagram showing how the browser, Flask API, and SQLite store save and retrieve the Focaccia note and reading status across a restart.](assets/reading-shelf/milestone-1/collaboration.svg)

<a name="install-and-update-the-skills"></a>
<a name="3-install-and-update-the-skills"></a>

## 4. Install and update the skills

These instructions install **Design Proposal** and **Explore Design** without the Design Graph toolkit. Choose one method per assistant. To build and query graphs with your assistant, follow the [Continuous Assurance MCP installation guide](docs/install-skills.md) instead.

<a name="using-your-coding-assistant"></a>
<a name="31-using-your-coding-assistant"></a>

### 4.1. Using your coding assistant

Paste this prompt into a local Codex or Claude Code session to install both skills for all your projects. You can paste it again to update them.

Your assistant needs access to GitHub and permission to write to your personal skills directory. You don’t need a separate command-line client.

```text
Install or update the Design Proposal and Explore Design skills from
https://github.com/hirendra-rathor/continuous-assurance

Use the latest version from the main branch. The skills are in
plugins/continuous-assurance/skills/design-proposal and
plugins/continuous-assurance/skills/explore-design.

First check whether the Continuous Assurance plugin already provides
these skills. If it does, leave it in place, do not install duplicate
copies, and tell me how to update the plugin.

Otherwise, install both as personal skills so I can use them across my projects.
Include all files and subdirectories belonging to each skill.

If either personal skill is already installed, check for local
customizations before updating it. If you find any or cannot tell
whether a change is mine, leave that skill untouched and ask me how
to proceed. Wait for my answer before changing it.

Verify the installation and tell me how to use the skills.
```

<a name="using-the-command-line"></a>
<a name="32-using-the-command-line"></a>

### 4.2. Using the command line

The **Continuous Assurance** plugin includes both skills. Run the command for your assistant in a terminal to install the plugin from this repository’s `main` branch. Run it again to update the plugin.

#### Claude Code

This command requires [Claude Code 2.1.292 or later](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell).

```sh
claude plugin install continuous-assurance --marketplace hirendra-rathor/continuous-assurance && claude plugin marketplace update continuous-assurance-plugins && claude plugin update continuous-assurance@continuous-assurance-plugins --scope user
```

#### Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance && codex plugin marketplace upgrade continuous-assurance-plugins && codex plugin add continuous-assurance@continuous-assurance-plugins
```

<a name="using-the-skills"></a>
<a name="33-using-the-skills"></a>
<a name="4-using-the-skills"></a>

## 5. Using the skills

Start a new session in your project. If you installed or updated the plugin in Claude Code, you can also run `/reload-plugins` in your current session.

Type `/` in Claude Code or `$` in Codex to search for a skill.

- If your assistant installed the skills for you, choose the short name shown in the table.
- If you used the command line or your assistant found an existing plugin installation, choose the name with the `continuous-assurance:` prefix, such as `continuous-assurance:design-proposal`.

| Skill | Claude Code | Codex | Example request for Reading Shelf |
| --- | --- | --- | --- |
| Design Proposal | `/design-proposal` | `$design-proposal` | Let readers tag articles and filter their library by tag. |
| Explore Design | `/explore-design` | `$explore-design` | What happens when I save the same link twice? |

<a name="try-the-skills-on-different-codebases"></a>
<a name="4-try-the-skills-on-different-codebases"></a>
<a name="5-try-the-skills-on-different-codebases"></a>

## 6. Try the skills on different codebases

Once you’ve [installed the skills](#4-install-and-update-the-skills), you can try them on any of these projects.

| Repository | Description | Walkthrough |
| --- | --- | --- |
| [Reading Shelf](https://github.com/hirendra-rathor/example-reading-shelf) | A **full-stack web application** where readers save article links, add notes, and organize articles into collections. | [Walkthrough](https://hirendra-rathor.github.io/examples/reading-shelf/) |
| [Movie Seats](https://github.com/hirendra-rathor/example-movie-seats) | A **booking service** whose JSON API lets clients hold a group of seats for a screening, then confirm or cancel the reservation. | [Walkthrough](https://hirendra-rathor.github.io/examples/movie-seats/) |
| [Retry Kit](https://github.com/hirendra-rathor/example-retry-kit) | A **Python library** that lets callers choose which exceptions trigger a retry, how many attempts to allow, and how long to wait between attempts. | [Walkthrough](https://hirendra-rathor.github.io/examples/retry-kit/) |

<a name="understand-the-design-method"></a>
<a name="5-understand-the-design-method"></a>
<a name="6-understand-the-design-method"></a>

## 7. Understand the design method

Design Graph and both skills use the same six perspectives. They give developers, architects, and reviewers a shared vocabulary for following a user’s requirement through the system to a test that checks it. To better understand the design methodology, read [Enforcing Design Methodology with Coding Assistants](https://hirendra-rathor.github.io/articles/enforcing-design-methodology-with-coding-assistants/).

![Six perspectives for planning and review, from the intentions and rules behind a capability to the components, interfaces, and state that support it and the tests that verify it.](assets/design-methodology.svg)

## Privacy and support

For help, [open a GitHub issue](https://github.com/hirendra-rathor/continuous-assurance/issues). The [privacy policy](plugins/continuous-assurance/PRIVACY.md) explains how your project files and support requests are handled.

## License

The Continuous Assurance toolkit is distributed under the [MIT License](LICENSE).
