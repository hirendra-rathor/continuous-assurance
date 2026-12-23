# Continuous Assurance

[![Validation on main](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml/badge.svg?branch=main&event=push)](https://github.com/hirendra-rathor/continuous-assurance/actions/workflows/validate-changes.yml?query=branch%3Amain+event%3Apush)

Continuous Assurance is a toolkit for teams that design, build, and deploy software with coding assistants. With every change, your team decides what people should be able to rely on and what evidence would give you confidence that the software behaves as intended. The two skills in this repository help you work through those questions with a coding assistant.

To build a system model or explore a Design Graph, start with the [toolkit documentation](docs/README.md).

## Contents

1. **[Design Proposal and Explore Design skills](#1-design-proposal-and-explore-design-skills)**
2. **[See the skills in action](#2-see-the-skills-in-action)**
3. **[Install and update the skills](#3-install-and-update-the-skills)**
   - [3.1. Using your coding assistant](#31-using-your-coding-assistant)
   - [3.2. Using the command line](#32-using-the-command-line)
4. **[Using the skills](#4-using-the-skills)**
5. **[Try the skills on different codebases](#5-try-the-skills-on-different-codebases)**
6. **[Understand the design method](#6-understand-the-design-method)**

[Privacy and support](#privacy-and-support) · [License](#license)

<a name="design-proposal-and-explore-design-skills"></a>

## 1. Design Proposal and Explore Design skills

**Design Proposal** helps you decide how a system should change before implementation. Its overview diagram starts with the outcome a user needs and shows which domain rules and capabilities the change affects. It connects those capabilities to the parts of the architecture responsible for them, shows how those responsibilities would change, and identifies a check that would distinguish the proposed behavior from what happens today. One or more collaboration diagrams follow a scenario through the components, showing what they exchange and which component makes each decision. You can question a tradeoff or revise the design before asking the assistant to implement it.

**Explore Design** helps you understand how a system works today. Ask what a caller sees when an operation fails or who depends on a particular rule. The assistant traces the behavior through the code, tests, and documentation. It cites the evidence for its answer and points out which questions remain open. By default, its answer includes a six-perspective overview followed by one or more diagrams showing how the parts collaborate.

<a name="see-the-skills-in-action"></a>

## 2. See the skills in action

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

Claude Code’s high-level design traces Reading Shelf’s domain requirements through the proposed architecture to the tests that would verify the application’s behavior.

![Reading Shelf design overview connecting the reader’s goals to the proposed link rule, API, SQLite table, and tests.](assets/reading-shelf/milestone-1/overview.svg)

#### Component collaboration

For the detailed design, Claude Code showed how the library page calls the Flask API, which uses the library store to save articles to SQLite and read them back.

![Reading Shelf collaboration diagram showing how the browser, Flask API, and SQLite store save and retrieve the Focaccia note and reading status across a restart.](assets/reading-shelf/milestone-1/collaboration.svg)

<a name="install-and-update-the-skills"></a>

## 3. Install and update the skills

There are two ways to install the skills. You can paste a prompt into your coding assistant or run a command in a terminal. Use only one method for each assistant so you don’t install the skills twice.

<a name="using-your-coding-assistant"></a>

### 3.1. Using your coding assistant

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

### 3.2. Using the command line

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

## 4. Using the skills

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

## 5. Try the skills on different codebases

Once you’ve [installed the skills](#3-install-and-update-the-skills), you can try them on any of these projects.

| Repository | Description | Walkthrough |
| --- | --- | --- |
| [Reading Shelf](https://github.com/hirendra-rathor/example-reading-shelf) | A **full-stack web application** where readers save article links, add notes, and organize articles into collections. | [Walkthrough](https://hirendra-rathor.github.io/examples/reading-shelf/) |
| [Movie Seats](https://github.com/hirendra-rathor/example-movie-seats) | A **booking service** whose JSON API lets clients hold a group of seats for a screening, then confirm or cancel the reservation. | [Walkthrough](https://hirendra-rathor.github.io/examples/movie-seats/) |
| [Retry Kit](https://github.com/hirendra-rathor/example-retry-kit) | A **Python library** that lets callers choose which exceptions trigger a retry, how many attempts to allow, and how long to wait between attempts. | [Walkthrough](https://hirendra-rathor.github.io/examples/retry-kit/) |

<a name="understand-the-design-method"></a>
<a name="5-understand-the-design-method"></a>

## 6. Understand the design method

Both skills use the six perspectives shown below. They give developers, architects, and reviewers a shared vocabulary for following a user’s requirement through the system to a test that checks it. To better understand the design methodology, read [Enforcing Design Methodology with Coding Assistants](https://hirendra-rathor.github.io/articles/enforcing-design-methodology-with-coding-assistants/).

![Six perspectives for planning and review, from the intentions and rules behind a capability to the components, interfaces, and state that support it and the tests that verify it.](assets/design-methodology.svg)

## Privacy and support

For help, [open a GitHub issue](https://github.com/hirendra-rathor/continuous-assurance/issues). The [privacy policy](plugins/continuous-assurance/PRIVACY.md) explains how your project files and support requests are handled.

## License

The skills are distributed under the [MIT License](LICENSE).
